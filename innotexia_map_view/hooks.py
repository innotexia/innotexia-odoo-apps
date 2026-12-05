"""Install/uninstall hooks: map view on Contacts + initial geolocation status."""

VIEW_MODE = "osm_map"
ACTIONS = ["contacts.action_contacts"]


def _actions(env):
    for xmlid in ACTIONS:
        action = env.ref(xmlid, raise_if_not_found=False)
        if action:
            yield action


def _split(view_mode):
    return [m.strip() for m in (view_mode or "").split(",") if m.strip()]


def post_init_hook(env):
    for action in _actions(env):
        modes = _split(action.view_mode)
        if VIEW_MODE not in modes:
            action.view_mode = ",".join(modes + [VIEW_MODE])

    Partner = env["res.partner"].with_context(active_test=False)
    located = Partner.search(["|", ("partner_latitude", "!=", 0), ("partner_longitude", "!=", 0)])
    for partner in located:
        partner.write({"inx_geo_state": "done", "inx_geo_hash": partner._inx_address_hash()})
    Partner.search([
        ("partner_latitude", "=", 0), ("partner_longitude", "=", 0),
        "|", ("city", "!=", False), ("zip", "!=", False),
    ]).write({"inx_geo_state": "todo"})


def uninstall_hook(env):
    for action in _actions(env):
        modes = _split(action.view_mode)
        if VIEW_MODE in modes:
            action.view_mode = ",".join(m for m in modes if m != VIEW_MODE)
