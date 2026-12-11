from odoo import fields, models


class InnotexiaAppointmentResource(models.Model):
    _name = "innotexia.appointment.resource"
    _description = "Appointment Resource"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    kind = fields.Selection(
        [("person", "Person"), ("room", "Room"), ("equipment", "Equipment")],
        string="Kind", required=True, default="person",
    )
    user_id = fields.Many2one(
        "res.users", string="Linked user",
        help="The events in this user's calendar block the resource, and the user is invited to its appointments.",
    )
    description = fields.Char(translate=True, help="Shown to customers on the booking page, e.g. a speciality.")
    color = fields.Integer()
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    type_ids = fields.Many2many(
        "innotexia.appointment.type", "innotexia_appointment_type_resource_rel", "resource_id", "type_id",
        string="Appointment types",
    )
    appointment_ids = fields.One2many("innotexia.appointment", "resource_id", string="Appointments")
