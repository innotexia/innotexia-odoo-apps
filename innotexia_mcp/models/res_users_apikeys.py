from odoo import fields, models


class ResUsersApikeysDescription(models.TransientModel):
    _inherit = "res.users.apikeys.description"

    scope = fields.Selection(selection_add=[("innotexia_mcp", "MCP server")],
                             ondelete={"innotexia_mcp": "set default"})
