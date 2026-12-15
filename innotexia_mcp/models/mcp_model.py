from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .mcp_server import READ_ONLY_MODELS


class InnotexiaMcpModel(models.Model):
    """Write access over MCP, opened model by model by an administrator."""

    _name = "innotexia.mcp.model"
    _description = "MCP write access"
    _order = "model"
    _rec_name = "model_id"

    model_id = fields.Many2one("ir.model", string="Model", required=True, ondelete="cascade",
                               domain=[("transient", "=", False)])
    model = fields.Char(related="model_id.model", store=True, string="Technical name")
    can_create = fields.Boolean("Create", help="The assistant may create records of this model.")
    can_write = fields.Boolean("Update", help="The assistant may change records of this model.")
    can_post = fields.Boolean("Chatter", help="The assistant may post notes or messages on these records.")
    can_delete = fields.Boolean("Delete", help="The assistant may delete records. Also needs "
                                               "'Allow deletion' in Settings > MCP Server.")
    note = fields.Char(help="Why this access is open (for the next administrator).")

    _sql_constraints = [("model_unique", "unique(model_id)", "This model already has a line.")]

    @api.constrains("model_id")
    def _check_model(self):
        server = self.env["innotexia.mcp.server"]
        for line in self:
            name = line.model_id.model
            if server._mcp_is_hidden(name) or name in READ_ONLY_MODELS:
                raise ValidationError(_("%s can never be changed over MCP.", name))
