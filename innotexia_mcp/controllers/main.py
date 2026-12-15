"""/mcp endpoint: MCP "Streamable HTTP" transport (JSON responses, stateless)."""
import json
import logging
from urllib.parse import urlsplit

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


def _json(data, status=200, headers=None):
    return request.make_response(json.dumps(data, ensure_ascii=False),
                                 headers=[("Content-Type", "application/json")] + (headers or []), status=status)


def _rpc_error(code, message, status, headers=None):
    return _json({"jsonrpc": "2.0", "id": None, "error": {"code": code, "message": message}}, status, headers)


class InnotexiaMcpController(http.Controller):

    @http.route("/mcp", type="http", auth="none", methods=["GET", "POST", "DELETE"], csrf=False, save_session=False,
                readonly=False)
    def mcp(self, **kwargs):
        httpreq = request.httprequest
        if httpreq.method == "GET":
            return request.make_response("", headers=[("Allow", "POST, DELETE")], status=405)
        if not request.db:
            return _rpc_error(-32000, "No database selected: set dbfilter so that this address serves one database.", 400)
        env = request.env(su=True)
        server = env["innotexia.mcp.server"]
        if not server._mcp_param_bool("enabled"):
            return _rpc_error(-32000, "The MCP server is disabled (Settings > MCP Server).", 503)

        origin = httpreq.headers.get("Origin")
        if origin and not self._origin_allowed(server, origin):
            return _rpc_error(-32000, "Origin not allowed.", 403)

        version = httpreq.headers.get("MCP-Protocol-Version")
        if version and version not in server._mcp_protocol_versions():
            return _rpc_error(-32000, "Unsupported MCP-Protocol-Version: %s" % version, 400)

        uid = self._authenticate(env, httpreq.headers.get("Authorization", ""))
        if not uid:
            return _rpc_error(-32001, "Missing or invalid API key. Send 'Authorization: Bearer <Odoo API key>'.", 401,
                              [("WWW-Authenticate", 'Bearer realm="Odoo MCP", error="invalid_token"')])
        user = env["res.users"].browse(uid)
        if not user.active or not user.with_user(user).has_group("innotexia_mcp.group_mcp_user"):
            return _rpc_error(-32003, "This Odoo user is not allowed to use MCP (group 'MCP Server / User').", 403)

        if httpreq.method == "DELETE":  # stateless server: nothing to close
            return request.make_response("", status=204)

        try:
            message = json.loads(httpreq.get_data(as_text=True) or "null")
        except ValueError:
            return _rpc_error(-32700, "Parse error", 400)
        if isinstance(message, list):
            return _rpc_error(-32600, "Batch requests are not supported.", 400)

        client = ""
        if isinstance(message, dict) and message.get("method") == "initialize":
            info = (message.get("params") or {}).get("clientInfo") or {}
            client = " ".join(filter(None, [info.get("name"), info.get("version")]))
        client = client or (httpreq.headers.get("User-Agent") or "")[:120]

        request.update_env(user=uid)
        request.update_env(context=dict(request.env.context, **request.env["res.users"].context_get(),
                                        mcp_client=client))
        response = request.env["innotexia.mcp.server"]._mcp_handle(message, client=client)
        if response is None:
            return request.make_response("", status=202)
        return _json(response)

    @staticmethod
    def _authenticate(env, header):
        parts = header.split(None, 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            return None
        try:
            keys = env["res.users.apikeys"]
            for scope in ("innotexia_mcp", "rpc"):
                uid = keys._check_credentials(scope=scope, key=parts[1].strip())
                if uid:
                    return uid
            return None
        except Exception:  # malformed key
            _logger.info("MCP: invalid API key format")
            return None

    @staticmethod
    def _origin_allowed(server, origin):
        allowed = {o.strip().rstrip("/") for o in server._mcp_param("allowed_origins", "").split(",") if o.strip()}
        base = server._mcp_param_base_url()
        if base:
            parts = urlsplit(base)
            allowed.add("%s://%s" % (parts.scheme, parts.netloc))
        return origin.rstrip("/") in allowed
