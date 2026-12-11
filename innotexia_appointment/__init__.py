from . import controllers
from . import models


def uninstall_hook(env):
    """Odoo 20 removes the module records type by type: delete the appointments
    first, otherwise their types and resources cannot be removed."""
    env["innotexia.appointment"].sudo().with_context(active_test=False, appointment_no_mail=True).search([]).unlink()
