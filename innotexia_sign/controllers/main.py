import json
import logging

from werkzeug.exceptions import NotFound

from odoo import _, fields, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

from ..models import pdf_stamp
from ..models.compat import from_field

_logger = logging.getLogger(__name__)

MAX_UPLOAD = 25 * 1024 * 1024


def _json(data, status=200):
    return request.make_response(json.dumps(data), headers=[("Content-Type", "application/json")], status=status)


def _pdf_response(data, name):
    return request.make_response(data, headers=[
        ("Content-Type", "application/pdf"),
        ("Content-Disposition", 'inline; filename="%s"' % (name or "document.pdf").replace('"', "")),
        ("X-Content-Type-Options", "nosniff"),
        ("Cache-Control", "no-store"),
    ])


def _client_ip():
    return request.httprequest.remote_addr


def _user_agent():
    return request.httprequest.headers.get("User-Agent", "")


def _set_lang(partner):
    installed = {code for code, _name in request.env["res.lang"].sudo().get_installed()}
    asked = request.params.get("lang")
    lang = asked if asked in installed else (partner.lang if partner.lang in installed else None)
    if lang:
        request.update_context(lang=lang)
    return request.env.context.get("lang") or "en_US"


def _langs():
    langs = request.env["res.lang"].sudo().search([("active", "=", True)])
    return [{"code": lang.code, "name": lang.name.split(" (")[0].split(" / ")[-1], "rtl": lang.direction == "rtl"}
            for lang in langs]


class InnotexiaSignController(http.Controller):

    # ------------------------------------------------------------------ signing page
    def _signer(self, signer_id, token):
        signer = request.env["innotexia.sign.signer"]._from_token(signer_id, token)
        if not signer:
            raise NotFound()
        return signer

    def _sign_payload(self, signer):
        req = signer.request_id
        mine = req._fields_for_signer(signer)
        return {
            "pdf_url": "/sign/%s/%s/pdf" % (signer.id, signer.access_token),
            "submit_url": "/sign/%s/%s/submit" % (signer.id, signer.access_token),
            "refuse_url": "/sign/%s/%s/refuse" % (signer.id, signer.access_token),
            "otp_url": "/sign/%s/%s/otp" % (signer.id, signer.access_token),
            "otp": req.otp_required,
            "name": signer.partner_id.name or "",
            "date": fields.Date.context_today(signer).isoformat(),
            "fields": mine._editor_data(),
            "others": (req.field_ids - mine)._editor_data(),
        }

    @http.route("/sign/<int:signer_id>/<string:token>", type="http", auth="public", website=False, sitemap=False)
    def sign_page(self, signer_id, token, **kw):
        signer = self._signer(signer_id, token)
        lang = _set_lang(signer.partner_id)
        req = signer.request_id
        values = {
            "signer": signer,
            "req": req,
            "company": req.company_id,
            "langs": _langs(),
            "lang": lang,
            "page_url": "/sign/%s/%s" % (signer.id, signer.access_token),
            "payload": json.dumps(self._sign_payload(signer)) if req.state == "sent" and signer.state == "to_sign" else "",
        }
        return request.render("innotexia_sign.sign_page", values)

    @http.route("/sign/<int:signer_id>/<string:token>/pdf", type="http", auth="public", sitemap=False)
    def sign_pdf(self, signer_id, token, **kw):
        signer = self._signer(signer_id, token)
        req = signer.request_id
        return _pdf_response(from_field(req.pdf), req.pdf_name)

    @http.route("/sign/<int:signer_id>/<string:token>/signed", type="http", auth="public", sitemap=False)
    def sign_signed_pdf(self, signer_id, token, **kw):
        signer = self._signer(signer_id, token)
        req = signer.request_id
        if req.state != "signed" or not req.signed_pdf:
            raise NotFound()
        return _pdf_response(from_field(req.signed_pdf), req.signed_pdf_name)

    @http.route("/sign/<int:signer_id>/<string:token>/submit", type="http", auth="public", methods=["POST"],
                sitemap=False)
    def sign_submit(self, signer_id, token, payload="{}", otp=None, **kw):
        signer = self._signer(signer_id, token)
        _set_lang(signer.partner_id)
        try:
            values = json.loads(payload or "{}")
            if not isinstance(values, dict):
                raise ValueError
        except ValueError:
            return _json({"error": _("The form could not be read.")}, 400)
        try:
            signer._submit(values, ip=_client_ip(), user_agent=_user_agent(), otp=otp)
        except (UserError, ValidationError) as error:
            return _json({"error": str(error.args[0] if error.args else error)}, 400)
        return _json({"ok": True})

    @http.route("/sign/<int:signer_id>/<string:token>/refuse", type="http", auth="public", methods=["POST"],
                sitemap=False)
    def sign_refuse(self, signer_id, token, reason="", **kw):
        signer = self._signer(signer_id, token)
        _set_lang(signer.partner_id)
        try:
            signer._refuse(reason, ip=_client_ip(), user_agent=_user_agent())
        except UserError as error:
            return _json({"error": str(error.args[0])}, 400)
        return _json({"ok": True})

    @http.route("/sign/<int:signer_id>/<string:token>/otp", type="http", auth="public", methods=["POST"],
                sitemap=False)
    def sign_otp(self, signer_id, token, **kw):
        signer = self._signer(signer_id, token)
        _set_lang(signer.partner_id)
        try:
            signer._check_can_act()
            signer._send_otp()
        except UserError as error:
            return _json({"error": str(error.args[0])}, 400)
        return _json({"ok": True, "email": _mask(signer.partner_id.email)})

    # ------------------------------------------------------------------ field editor (internal users)
    def _editable(self, kind, record_id):
        model = {"request": "innotexia.sign.request", "template": "innotexia.sign.template"}.get(kind)
        if not model:
            raise NotFound()
        record = request.env[model].browse(record_id).exists()
        if not record:
            raise NotFound()
        try:
            if hasattr(record, "check_access"):
                record.check_access("write")
            else:  # 17.0
                record.check_access_rights("write")
                record.check_access_rule("write")
        except AccessError as error:
            raise NotFound() from error
        return record

    @http.route("/sign/editor/<string:kind>/<int:record_id>", type="http", auth="user", sitemap=False)
    def editor(self, kind, record_id, **kw):
        record = self._editable(kind, record_id)
        if kind == "request" and record.state != "draft":
            return request.redirect(_backend_url(record))
        if kind == "request" and len(record.signer_ids) > 1:
            roles = record.signer_ids.role_id
        else:
            roles = request.env["innotexia.sign.role"].search([])
        payload = {
            "pdf_url": "/sign/editor/%s/%s/pdf" % (kind, record.id),
            "save_url": "/sign/editor/%s/%s/save" % (kind, record.id),
            "back_url": _backend_url(record),
            "fields": record.field_ids._editor_data(),
            "roles": [{"id": r.id, "name": r.name, "color": r.color or "#714B67"} for r in roles],
            "single": kind == "request" and len(record.signer_ids) <= 1,
        }
        return request.render("innotexia_sign.editor_page", {
            "record": record, "kind": kind, "payload": json.dumps(payload), "company": record.company_id})

    @http.route("/sign/editor/<string:kind>/<int:record_id>/pdf", type="http", auth="user", sitemap=False)
    def editor_pdf(self, kind, record_id, **kw):
        record = self._editable(kind, record_id)
        if not record.pdf:
            raise NotFound()
        return _pdf_response(from_field(record.pdf), record.pdf_name)

    @http.route("/sign/editor/<string:kind>/<int:record_id>/save", type="http", auth="user", methods=["POST"],
                sitemap=False)
    def editor_save(self, kind, record_id, payload="[]", **kw):
        record = self._editable(kind, record_id)
        if kind == "request" and record.state != "draft":
            return _json({"error": _("Fields can only be changed before sending.")}, 400)
        try:
            items = json.loads(payload or "[]")
            commands = [(5, 0, 0)]
            roles = request.env["innotexia.sign.role"].browse(
                [int(i["role_id"]) for i in items if i.get("role_id")]).exists()
            for item in items:
                role_id = int(item["role_id"]) if item.get("role_id") else False
                commands.append((0, 0, {
                    "field_type": item["type"],
                    "role_id": role_id if role_id in roles.ids else False,
                    "label": (item.get("label") or "")[:120],
                    "required": bool(item.get("required", True)),
                    "page": int(item["page"]),
                    "x": max(0.0, min(1.0, float(item["x"]))),
                    "y": max(0.0, min(1.0, float(item["y"]))),
                    "width": max(0.005, min(1.0, float(item["w"]))),
                    "height": max(0.005, min(1.0, float(item["h"]))),
                }))
        except (KeyError, TypeError, ValueError):
            return _json({"error": _("The fields could not be read.")}, 400)
        try:
            record.write({"field_ids": commands})
        except (UserError, ValidationError) as error:
            return _json({"error": str(error.args[0])}, 400)
        return _json({"ok": True, "count": len(items)})

    # ------------------------------------------------------------------ verification
    @http.route("/sign/verify", type="http", auth="public", methods=["GET", "POST"], sitemap=True)
    def verify(self, document=None, **kw):
        _set_lang(request.env.user.partner_id)
        result = None
        if request.httprequest.method == "POST":
            data = document.read(MAX_UPLOAD + 1) if document else b""
            if not data:
                result = {"status": "empty"}
            elif len(data) > MAX_UPLOAD:
                result = {"status": "too_big"}
            else:
                digest = pdf_stamp.sha256(data)
                Request = request.env["innotexia.sign.request"].sudo()
                signed = Request.search([("signed_hash", "=", digest), ("state", "=", "signed")], limit=1)
                original = not signed and Request.search([("original_hash", "=", digest)], limit=1)
                if signed:
                    result = {"status": "signed", "req": signed}
                elif original:
                    result = {"status": "original", "req": original}
                else:
                    result = {"status": "unknown"}
                result["hash"] = digest
        return request.render("innotexia_sign.verify_page", {"result": result})


def _mask(email):
    if not email or "@" not in email:
        return ""
    name, domain = email.split("@", 1)
    return "%s***@%s" % (name[:2], domain)


def _backend_url(record):
    return "/web#model=%s&id=%s&view_type=form" % (record._name, record.id)
