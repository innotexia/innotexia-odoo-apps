from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

FIELD_TYPES = [
    ("signature", "Signature"),
    ("initials", "Initials"),
    ("name", "Name"),
    ("date", "Date"),
    ("text", "Text"),
    ("checkbox", "Checkbox"),
]
DEFAULT_SIZE = {
    # relative width, height of a new field on an A4 page
    "signature": (0.28, 0.07),
    "initials": (0.10, 0.05),
    "name": (0.28, 0.03),
    "date": (0.16, 0.03),
    "text": (0.28, 0.03),
    "checkbox": (0.03, 0.022),
}


class InnotexiaSignField(models.Model):
    _name = "innotexia.sign.field"
    _description = "Field to Fill on a Document"
    _order = "page, y, x, id"

    template_id = fields.Many2one("innotexia.sign.template", ondelete="cascade", index=True)
    request_id = fields.Many2one("innotexia.sign.request", ondelete="cascade", index=True)
    field_type = fields.Selection(FIELD_TYPES, string="Type", required=True, default="signature")
    role_id = fields.Many2one("innotexia.sign.role", string="Role", ondelete="set null",
                              help="Who fills the field. Empty: the first signer.")
    label = fields.Char(help="Shown to the signer, for example 'Accepted for the company'.")
    required = fields.Boolean(default=True)
    page = fields.Integer(required=True, default=1)
    x = fields.Float(digits=(6, 5), required=True, help="Left edge, as a fraction of the page width.")
    y = fields.Float(digits=(6, 5), required=True, help="Top edge, as a fraction of the page height.")
    width = fields.Float(digits=(6, 5), required=True, default=0.28)
    height = fields.Float(digits=(6, 5), required=True, default=0.07)

    @api.constrains("x", "y", "width", "height", "page")
    def _check_position(self):
        for field in self:
            if field.page < 1 or field.width <= 0 or field.height <= 0:
                raise ValidationError(_("A field must have a page and a size."))
            if field.x < 0 or field.y < 0 or field.x + field.width > 1.0001 or field.y + field.height > 1.0001:
                raise ValidationError(_("A field must stay inside its page."))

    def _editor_data(self):
        return [{
            "id": f.id, "type": f.field_type, "role_id": f.role_id.id or False, "label": f.label or "",
            "required": f.required, "page": f.page, "x": f.x, "y": f.y, "w": f.width, "h": f.height,
        } for f in self]

    def _copy_values(self):
        return [{
            "field_type": f.field_type, "role_id": f.role_id.id, "label": f.label, "required": f.required,
            "page": f.page, "x": f.x, "y": f.y, "width": f.width, "height": f.height,
        } for f in self]
