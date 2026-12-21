from odoo import _, api, fields, models
from odoo.exceptions import UserError


class InnotexiaSignRole(models.Model):
    _name = "innotexia.sign.role"
    _description = "Signer Role"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    color = fields.Char(default="#714B67", help="Colour of the fields of this role in the editor.")
    active = fields.Boolean(default=True)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_used(self):
        used = self.env["innotexia.sign.field"].sudo().search_count([("role_id", "in", self.ids)], limit=1) or \
            self.env["innotexia.sign.signer"].sudo().search_count([("role_id", "in", self.ids)], limit=1)
        if used:
            raise UserError(_("This role is used by templates or requests. Archive it instead."))
