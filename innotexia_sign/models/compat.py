"""Small helpers that behave the same on Odoo 17 to 20.

Odoo 20 binary fields hold raw bytes (BinaryValue) and refuse bytes on write; a base64 string is
accepted by every version. Odoo 20 also replaced ir.config_parameter get_param/set_param."""
import base64


def to_field(raw):
    """Value to write in a Binary field from raw bytes."""
    return base64.b64encode(raw).decode() if raw else False


def from_field(value):
    """Raw bytes of a Binary field value (base64 up to 19, BinaryValue in 20)."""
    if not value:
        return b""
    if hasattr(value, "content"):
        return value.content
    if isinstance(value, str):
        value = value.encode()
    return base64.b64decode(value)


def get_param(env, key, default=""):
    icp = env["ir.config_parameter"].sudo()
    if hasattr(icp, "get_str"):
        return icp.get_str(key, default)
    return icp.get_param(key, default)


def set_param(env, key, value):
    icp = env["ir.config_parameter"].sudo()
    if hasattr(icp, "set_str"):
        icp.set_str(key, value)
    else:
        icp.set_param(key, value)
