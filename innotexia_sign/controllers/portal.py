from odoo import http
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal


class InnotexiaSignPortal(CustomerPortal):

    def _isg_signers(self):
        partner = request.env.user.partner_id
        return request.env["innotexia.sign.signer"].sudo().search([
            ("partner_id", "child_of", partner.commercial_partner_id.id),
            ("request_id.state", "in", ("sent", "signed")),
            ("state", "in", ("to_sign", "signed")),
        ], order="id desc")

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if "isg_count" in counters:
            values["isg_count"] = len(self._isg_signers().filtered(lambda s: s.state == "to_sign"))
        return values

    @http.route(["/my/signatures"], type="http", auth="user", website=True)
    def portal_my_signatures(self, **kw):
        values = self._prepare_portal_layout_values()
        values.update({"signers": self._isg_signers(), "page_name": "isg_signatures"})
        return request.render("innotexia_sign.portal_my_signatures", values)
