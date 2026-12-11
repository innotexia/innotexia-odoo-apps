"""Server side of the Mobile Barcode screen.

Every business rule lives here so it can be unit tested; the OWL client only
renders what these methods return and sends the scanned codes back.
"""
from odoo import _, api, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare, float_is_zero

KINDS = ("incoming", "outgoing", "internal")
OPEN_STATES = ("confirmed", "waiting", "assigned")


class BarcodeMobile(models.AbstractModel):
    _name = "innotexia.barcode.mobile"
    _description = "Mobile Barcode"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @api.model
    def _check_access(self):
        if not self.env.user.has_group("stock.group_stock_user"):
            raise AccessError(_("You need the Inventory / User access right to use Mobile Barcode."))

    @api.model
    def _company_domain(self):
        return [("company_id", "in", self.env.companies.ids + [False])]

    @api.model
    def _tracking(self, product):
        """Tracking of a product as "none" / "lot" / "serial" (20.0 uses False for none)."""
        return product.tracking or "none"

    @api.model
    def _find_packaging(self, code):
        """Packaging barcode -> {"product", "qty"}: product.packaging up to 18.0, product.uom after."""
        domain = [("barcode", "=", code), ("product_id", "!=", False)] + self._company_domain()
        if "product.packaging" in self.env:
            packaging = self.env["product.packaging"].search(domain, limit=1)
            if packaging:
                return {"product": packaging.product_id, "qty": packaging.qty or 1.0}
        elif "product.uom" in self.env:
            link = self.env["product.uom"].search(domain, limit=1)
            if link:
                qty = link.uom_id._compute_quantity(1.0, link.product_id.uom_id, round=False)
                return {"product": link.product_id, "qty": qty or 1.0}
        return None

    @api.model
    def _move_vals(self, product, vals):
        """stock.move values; the ``name`` field only exists up to 18.0."""
        if "name" in self.env["stock.move"]._fields:
            vals = dict(vals, name=product.display_name)
        return vals

    @api.model
    def _create_packaging(self, product, name, qty, barcode):
        """Create a packaging of ``qty`` units with its own barcode (demo data and tests)."""
        if "product.packaging" in self.env:
            return self.env["product.packaging"].create(
                {"name": name, "product_id": product.id, "qty": qty, "barcode": barcode})
        uom = self.env["uom.uom"].create(
            {"name": name, "relative_factor": qty, "relative_uom_id": product.uom_id.id})
        return self.env["product.uom"].create({"product_id": product.id, "uom_id": uom.id, "barcode": barcode})

    @api.model
    def _resolve(self, code):
        """Find what a scanned code points to.

        Returns a dict with ``type`` in product / lot / location / picking / unknown.
        Products come with the quantity to add (packaging barcodes count for the
        packaging quantity).
        """
        code = (code or "").strip()
        if not code:
            return {"type": "unknown", "code": code}
        Product = self.env["product.product"]
        product = Product.search([("barcode", "=", code)] + self._company_domain(), limit=1)
        if product:
            return {"type": "product", "product": product, "qty": 1.0, "code": code}
        packaging = self._find_packaging(code)
        if packaging:
            return dict(packaging, type="product", code=code)
        lot = self.env["stock.lot"].search([("name", "=", code)] + self._company_domain(), limit=2)
        if len(lot) == 1:
            return {"type": "lot", "lot": lot, "product": lot.product_id, "qty": 1.0, "code": code}
        location = self.env["stock.location"].search(
            [("barcode", "=", code), ("usage", "in", ("internal", "transit"))] + self._company_domain(), limit=1
        )
        if location:
            return {"type": "location", "location": location, "code": code}
        picking = self.env["stock.picking"].search([("name", "=", code)], limit=1)
        if picking:
            return {"type": "picking", "picking": picking, "code": code}
        product = Product.search([("default_code", "=", code)] + self._company_domain(), limit=1)
        if product:
            return {"type": "product", "product": product, "qty": 1.0, "code": code}
        if len(lot) > 1:
            return {"type": "lots", "lots": lot, "code": code}
        return {"type": "unknown", "code": code}

    @api.model
    def _product_data(self, product):
        return {
            "id": product.id,
            "name": product.display_name,
            "default_code": product.default_code or "",
            "barcode": product.barcode or "",
            "tracking": self._tracking(product),
            "uom": product.uom_id.name,
        }

    @api.model
    def _msg(self, level, text):
        return {"level": level, "text": text}

    # ------------------------------------------------------------------
    # Home and lists
    # ------------------------------------------------------------------
    @api.model
    def get_home(self):
        self._check_access()
        Picking = self.env["stock.picking"]
        counts = {}
        for kind in KINDS:
            counts[kind] = Picking.search_count(
                [("picking_type_code", "=", kind), ("state", "in", OPEN_STATES)]
            )
        warehouse = self._default_warehouse()
        return {
            "counts": counts,
            "user": self.env.user.name,
            "company": self.env.company.name,
            "location": warehouse.lot_stock_id.display_name if warehouse else "",
        }

    @api.model
    def get_pickings(self, kind, search=""):
        self._check_access()
        if kind not in KINDS:
            raise UserError(_("Unknown operation type."))
        domain = [("picking_type_code", "=", kind), ("state", "in", OPEN_STATES)]
        if search:
            domain += ["|", "|", ("name", "ilike", search), ("partner_id", "ilike", search),
                       ("origin", "ilike", search)]
        pickings = self.env["stock.picking"].search(domain, order="scheduled_date, id", limit=80)
        return [self._picking_summary(p) for p in pickings]

    @api.model
    def _picking_summary(self, picking):
        moves = picking.move_ids.filtered(lambda m: m.state not in ("done", "cancel"))
        scanned = sum(picking.barcode_scan_ids.mapped("quantity"))
        demand = sum(moves.mapped("product_uom_qty"))
        return {
            "id": picking.id,
            "name": picking.name,
            "partner": picking.partner_id.display_name or "",
            "origin": picking.origin or "",
            "scheduled_date": picking.scheduled_date and picking.scheduled_date.isoformat(),
            "state": picking.state,
            "state_label": dict(picking._fields["state"]._description_selection(self.env)).get(picking.state),
            "line_count": len(moves),
            "scanned": scanned,
            "demand": demand,
        }

    # ------------------------------------------------------------------
    # Transfers
    # ------------------------------------------------------------------
    @api.model
    def _get_picking(self, picking_id):
        picking = self.env["stock.picking"].browse(int(picking_id)).exists()
        if not picking:
            raise UserError(_("This transfer no longer exists."))
        picking.check_access_rights("write")
        picking.check_access_rule("write")
        return picking

    @api.model
    def get_picking(self, picking_id):
        self._check_access()
        return self._picking_data(self._get_picking(picking_id))

    @api.model
    def _picking_data(self, picking, message=None, need_lot=None):
        lines = []
        for move in picking.move_ids.filtered(lambda m: m.state != "cancel"):
            scans = picking.barcode_scan_ids.filtered(lambda s: s.move_id == move)
            scanned = sum(scans.mapped("quantity"))
            lines.append({
                "move_id": move.id,
                "product": self._product_data(move.product_id),
                "demand": move.product_uom_qty,
                "scanned": scanned,
                "uom": move.product_uom.name,
                "done": move.state == "done",
                "complete": float_compare(scanned, move.product_uom_qty,
                                          precision_rounding=move.product_uom.rounding) >= 0,
                "scans": [{
                    "id": s.id,
                    "lot": s.lot_id.name or s.lot_name or "",
                    "quantity": s.quantity,
                } for s in scans if s.lot_id or s.lot_name],
            })
        lines.sort(key=lambda l: (l["done"], l["complete"], l["product"]["name"]))
        data = self._picking_summary(picking)
        data.update({
            "kind": picking.picking_type_code,
            "type_name": picking.picking_type_id.display_name,
            "location": picking.location_id.display_name,
            "location_dest": picking.location_dest_id.display_name,
            "can_validate": picking.state in OPEN_STATES,
            "lines": lines,
            "message": message,
            "need_lot": need_lot and self._product_data(need_lot),
        })
        return data

    @api.model
    def scan_picking(self, picking_id, code, pending_product_id=False):
        """Process one scanned code inside a transfer."""
        self._check_access()
        picking = self._get_picking(picking_id)
        if picking.state not in OPEN_STATES:
            raise UserError(_("Transfer %s is not ready to be processed.", picking.name))
        found = self._resolve(code)
        pending = pending_product_id and self.env["product.product"].browse(int(pending_product_id)).exists()
        ptype = picking.picking_type_id

        if found["type"] == "picking":
            return {"open_picking": found["picking"].id}
        if found["type"] == "location":
            return self._picking_data(picking, self._msg(
                "info", _("Location %s scanned.", found["location"].display_name)))

        product, lot, lot_name, qty = False, False, False, 1.0
        if found["type"] in ("product", "lot"):
            product, qty = found["product"], found["qty"]
            lot = found.get("lot", False)
        if found["type"] == "lots" and pending:
            lot = found["lots"].filtered(lambda l: l.product_id == pending)[:1]
            product = pending if lot else False
        if not product and pending:
            # A code that is not a product while a lot is awaited = a new lot name.
            product = pending
            if not lot:
                lot = self.env["stock.lot"].search(
                    [("name", "=", found["code"]), ("product_id", "=", pending.id)] + self._company_domain(), limit=1)
            if not lot:
                if not (ptype.use_create_lots and ptype.code == "incoming"):
                    raise UserError(_("Lot/serial number %(lot)s does not exist for %(product)s.",
                                      lot=found["code"], product=pending.display_name))
                lot_name = found["code"]
        if not product:
            raise UserError(_("Unknown barcode: %s", found["code"]))

        if self._tracking(product) != "none" and not lot and not lot_name:
            return self._picking_data(picking, self._msg("lot", ""), need_lot=product)
        if product.tracking == "serial":
            qty = 1.0

        move = picking.move_ids.filtered(
            lambda m: m.product_id == product and m.state not in ("done", "cancel"))[:1]
        if not move:
            if not picking.company_id.barcode_mobile_allow_extra:
                raise UserError(_("%(product)s is not planned in %(picking)s.",
                                  product=product.display_name, picking=picking.name))
            move = self.env["stock.move"].create(self._move_vals(product, {
                "product_id": product.id,
                "product_uom": product.uom_id.id,
                "product_uom_qty": qty,
                "picking_id": picking.id,
                "location_id": picking.location_id.id,
                "location_dest_id": picking.location_dest_id.id,
                "company_id": picking.company_id.id,
                "picking_type_id": ptype.id,
            }))
            move._action_confirm()
        qty_move = product.uom_id._compute_quantity(qty, move.product_uom)

        Scan = self.env["innotexia.barcode.scan"]
        domain = [("picking_id", "=", picking.id), ("move_id", "=", move.id)]
        if lot:
            domain.append(("lot_id", "=", lot.id))
        elif lot_name:
            domain.append(("lot_name", "=", lot_name))
        else:
            domain += [("lot_id", "=", False), ("lot_name", "=", False)]
        scan = Scan.search(domain, limit=1)
        if product.tracking == "serial":
            serial = lot.name if lot else lot_name
            if scan or Scan.search_count([("picking_id", "=", picking.id),
                                          "|", ("lot_id.name", "=", serial), ("lot_name", "=", serial)]):
                raise UserError(_("Serial number %s is already scanned.", serial))
        if scan:
            scan.quantity += qty_move
        else:
            scan = Scan.create({
                "picking_id": picking.id,
                "move_id": move.id,
                "lot_id": lot.id if lot else False,
                "lot_name": lot_name or False,
                "quantity": qty_move,
            })
        total = sum(Scan.search([("move_id", "=", move.id)]).mapped("quantity"))
        level = "success"
        text = _("%(product)s: %(done)s / %(demand)s %(uom)s",
                 product=product.display_name, done=_fmt(total), demand=_fmt(move.product_uom_qty),
                 uom=move.product_uom.name)
        if lot or lot_name:
            text = "%s (%s)" % (text, lot.name if lot else lot_name)
        compare = float_compare(total, move.product_uom_qty, precision_rounding=move.product_uom.rounding)
        if compare > 0:
            level = "warning"
            text = _("%s: more than planned!", text)
        # Several lots/serials in a row: keep waiting for the next one until the line is complete.
        keep = product if (lot or lot_name) and compare < 0 else None
        return self._picking_data(picking, self._msg(level, text), need_lot=keep)

    @api.model
    def set_move_qty(self, picking_id, move_id, quantity):
        """Set the scanned quantity of an untracked line (from the +/- buttons)."""
        self._check_access()
        picking = self._get_picking(picking_id)
        move = picking.move_ids.filtered(lambda m: m.id == int(move_id))
        if not move:
            raise UserError(_("This line no longer exists."))
        if self._tracking(move.product_id) != "none":
            raise UserError(_("Scan the lot/serial numbers of %s.", move.product_id.display_name))
        quantity = max(float(quantity), 0.0)
        scans = picking.barcode_scan_ids.filtered(lambda s: s.move_id == move)
        if float_is_zero(quantity, precision_rounding=move.product_uom.rounding):
            scans.unlink()
        elif scans:
            scans[1:].unlink()
            scans[0].quantity = quantity
        else:
            self.env["innotexia.barcode.scan"].create(
                {"picking_id": picking.id, "move_id": move.id, "quantity": quantity})
        return self._picking_data(picking)

    @api.model
    def set_scan_qty(self, picking_id, scan_id, quantity):
        """Change or remove one lot/serial line."""
        self._check_access()
        picking = self._get_picking(picking_id)
        scan = picking.barcode_scan_ids.filtered(lambda s: s.id == int(scan_id))
        if not scan:
            raise UserError(_("This line no longer exists."))
        quantity = max(float(quantity), 0.0)
        if scan.product_id.tracking == "serial":
            quantity = min(quantity, 1.0)
        if float_is_zero(quantity, precision_digits=6):
            scan.unlink()
        else:
            scan.quantity = quantity
        return self._picking_data(picking)

    @api.model
    def fill_picking(self, picking_id):
        """Mark every untracked line as fully scanned."""
        self._check_access()
        picking = self._get_picking(picking_id)
        for move in picking.move_ids.filtered(
                lambda m: m.state not in ("done", "cancel") and self._tracking(m.product_id) == "none"):
            self.set_move_qty(picking.id, move.id, move.product_uom_qty)
        return self._picking_data(picking)

    @api.model
    def reset_picking(self, picking_id):
        self._check_access()
        picking = self._get_picking(picking_id)
        picking.barcode_scan_ids.unlink()
        return self._picking_data(picking)

    @api.model
    def validate_picking(self, picking_id, backorder=True):
        """Copy the scanned quantities onto the moves, then validate.

        ``backorder``: create a backorder for what was not scanned (True) or not (False).
        Returns ``{"done": True, ...}`` or ``{"action": <wizard>}`` when Odoo needs
        more input (e.g. a conflict or a confirmation wizard).
        """
        self._check_access()
        picking = self._get_picking(picking_id)
        if picking.state not in OPEN_STATES:
            raise UserError(_("Transfer %s is not ready to be processed.", picking.name))
        if not picking.barcode_scan_ids:
            raise UserError(_("Nothing has been scanned yet."))
        self._apply_scans(picking)
        ctx = {"skip_backorder": True, "picking_ids_not_to_backorder": [] if backorder else picking.ids}
        res = picking.with_context(**ctx).button_validate()
        if picking.state == "done":
            picking.barcode_scan_ids.unlink()
            return {
                "done": True,
                "message": self._msg("success", _("%s validated.", picking.name)),
                "backorders": picking.backorder_ids.mapped("name"),
            }
        if isinstance(res, dict):
            return {"action": res}
        return {"done": False, "picking": self._picking_data(picking)}

    @api.model
    def _apply_scans(self, picking):
        MoveLine = self.env["stock.move.line"]
        for move in picking.move_ids.filtered(lambda m: m.state not in ("done", "cancel")):
            scans = picking.barcode_scan_ids.filtered(lambda s: s.move_id == move)
            total = sum(scans.mapped("quantity"))
            if self._tracking(move.product_id) == "none":
                move.quantity = total
                move.picked = bool(total)
                continue
            free_lines = move.move_line_ids
            for scan in scans:
                match = free_lines.filtered(
                    lambda ml: (scan.lot_id and ml.lot_id == scan.lot_id)
                    or (scan.lot_name and ml.lot_name == scan.lot_name))[:1]
                if not match:
                    match = free_lines.filtered(lambda ml: not ml.lot_id and not ml.lot_name)[:1]
                vals = {"quantity": scan.quantity, "picked": True}
                if scan.lot_id:
                    vals["lot_id"] = scan.lot_id.id
                else:
                    vals["lot_name"] = scan.lot_name
                if match:
                    match.write(vals)
                    free_lines -= match
                else:
                    vals.update({
                        "move_id": move.id,
                        "picking_id": picking.id,
                        "product_id": move.product_id.id,
                        "product_uom_id": move.product_uom.id,
                        "location_id": move.location_id.id,
                        "location_dest_id": move.location_dest_id.id,
                        "company_id": move.company_id.id,
                    })
                    MoveLine.create(vals)
            free_lines.unlink()
            move.picked = bool(total)

    # ------------------------------------------------------------------
    # Inventory
    # ------------------------------------------------------------------
    @api.model
    def _default_warehouse(self):
        return self.env["stock.warehouse"].search([("company_id", "=", self.env.company.id)], limit=1)

    @api.model
    def _get_location(self, location_id):
        if location_id:
            location = self.env["stock.location"].browse(int(location_id)).exists()
        else:
            location = self._default_warehouse().lot_stock_id
        if not location or location.usage not in ("internal", "transit"):
            raise UserError(_("Choose an internal location to count."))
        return location

    @api.model
    def get_inventory(self, location_id=False, message=None, need_lot=None):
        self._check_access()
        location = self._get_location(location_id)
        quants = self.env["stock.quant"].search(
            [("location_id", "=", location.id), ("inventory_quantity_set", "=", True)],
            order="write_date desc, id desc")
        return {
            "location": {"id": location.id, "name": location.display_name},
            "lines": [{
                "quant_id": q.id,
                "product": self._product_data(q.product_id),
                "lot": q.lot_id.name or "",
                "quantity": q.quantity,
                "counted": q.inventory_quantity,
                "uom": q.product_uom_id.name,
                "diff": q.inventory_diff_quantity,
            } for q in quants],
            "message": message,
            "need_lot": need_lot and self._product_data(need_lot),
        }

    @api.model
    def scan_inventory(self, location_id, code, pending_product_id=False):
        self._check_access()
        location = self._get_location(location_id)
        found = self._resolve(code)
        pending = pending_product_id and self.env["product.product"].browse(int(pending_product_id)).exists()
        if found["type"] == "location":
            loc = found["location"]
            return self.get_inventory(loc.id, self._msg("info", _("Counting in %s.", loc.display_name)))
        product, lot, qty = False, False, 1.0
        if found["type"] in ("product", "lot"):
            product, qty, lot = found["product"], found["qty"], found.get("lot", False)
        if found["type"] == "lots" and pending:
            lot = found["lots"].filtered(lambda l: l.product_id == pending)[:1]
            product = pending if lot else False
        if not product and pending:
            product = pending
            lot = self.env["stock.lot"].search(
                [("name", "=", found["code"]), ("product_id", "=", pending.id)] + self._company_domain(), limit=1)
            if not lot:
                lot = self.env["stock.lot"].create({
                    "name": found["code"], "product_id": pending.id, "company_id": location.company_id.id or self.env.company.id})
        if not product:
            raise UserError(_("Unknown barcode: %s", found["code"]))
        if product.type != "product":
            raise UserError(_("%s is not tracked in stock.", product.display_name))
        if self._tracking(product) != "none" and not lot:
            return self.get_inventory(location.id, self._msg("lot", ""), need_lot=product)
        if product.tracking == "serial":
            qty = 1.0
        Quant = self.env["stock.quant"].with_context(inventory_mode=True)
        quant = Quant.search([("product_id", "=", product.id), ("location_id", "=", location.id),
                              ("lot_id", "=", lot.id if lot else False), ("package_id", "=", False),
                              ("owner_id", "=", False)], limit=1)
        if quant:
            current = quant.inventory_quantity if quant.inventory_quantity_set else 0.0
            if product.tracking == "serial" and current >= 1:
                raise UserError(_("Serial number %s is already counted.", lot.name))
            quant.write({"inventory_quantity": current + qty, "inventory_quantity_set": True})
        else:
            quant = Quant.create({"product_id": product.id, "location_id": location.id,
                                  "lot_id": lot.id if lot else False, "inventory_quantity": qty})
            quant.inventory_quantity_set = True
        text = _("%(product)s: %(qty)s %(uom)s counted",
                 product=product.display_name, qty=_fmt(quant.inventory_quantity), uom=product.uom_id.name)
        if lot:
            text = "%s (%s)" % (text, lot.name)
        # Counting lots/serials one after another: the next unknown code is the next lot.
        return self.get_inventory(location.id, self._msg("success", text), need_lot=product if lot else None)

    @api.model
    def set_count(self, location_id, quant_id, quantity):
        self._check_access()
        location = self._get_location(location_id)
        quant = self.env["stock.quant"].with_context(inventory_mode=True).browse(int(quant_id)).exists()
        if not quant or quant.location_id != location:
            raise UserError(_("This line no longer exists."))
        quantity = float(quantity)
        if quantity < 0:
            quant.action_clear_inventory_quantity()
        else:
            if quant.product_id.tracking == "serial":
                quantity = min(quantity, 1.0)
            quant.write({"inventory_quantity": quantity, "inventory_quantity_set": True})
        return self.get_inventory(location.id)

    @api.model
    def apply_inventory(self, location_id):
        self._check_access()
        location = self._get_location(location_id)
        quants = self.env["stock.quant"].with_context(inventory_mode=True).search(
            [("location_id", "=", location.id), ("inventory_quantity_set", "=", True)])
        if not quants:
            raise UserError(_("Nothing has been counted yet."))
        count = len(quants)
        res = quants.with_context(inventory_name=_("Mobile count")).action_apply_inventory()
        if isinstance(res, dict):
            return {"action": res}
        return self.get_inventory(location.id, self._msg(
            "success", _("Inventory applied (%s lines).", count)))

    # ------------------------------------------------------------------
    # Product lookup
    # ------------------------------------------------------------------
    @api.model
    def lookup(self, code):
        self._check_access()
        found = self._resolve(code)
        if found["type"] == "picking":
            return {"open_picking": found["picking"].id}
        if found["type"] == "location":
            loc = found["location"]
            quants = self.env["stock.quant"].search(
                [("location_id", "child_of", loc.id), ("quantity", "!=", 0)], limit=100)
            return {"location": {
                "id": loc.id, "name": loc.display_name,
                "quants": [self._quant_data(q) for q in quants],
            }}
        if found["type"] not in ("product", "lot"):
            raise UserError(_("Unknown barcode: %s", found["code"]))
        product, lot = found["product"], found.get("lot")
        domain = [("product_id", "=", product.id), ("location_id.usage", "=", "internal")]
        if lot:
            domain.append(("lot_id", "=", lot.id))
        quants = self.env["stock.quant"].search(domain, limit=50)
        data = self._product_data(product)
        data.update({
            "lot": lot.name if lot else "",
            "price": product.lst_price,
            "currency": product.currency_id.symbol or "",
            "qty_available": product.qty_available,
            "free_qty": product.free_qty,
            "incoming_qty": product.incoming_qty,
            "outgoing_qty": product.outgoing_qty,
            "is_storable": product.type == "product",
            "image": "/web/image/product.product/%s/image_256" % product.id,
            "quants": [self._quant_data(q) for q in quants if q.quantity],
        })
        return {"product": data}

    @api.model
    def _quant_data(self, quant):
        return {
            "location": quant.location_id.display_name,
            "product": quant.product_id.display_name,
            "lot": quant.lot_id.name or "",
            "quantity": quant.quantity,
            "reserved": quant.reserved_quantity,
            "uom": quant.product_uom_id.name,
        }


def _fmt(value):
    """Short number: 3 instead of 3.0, 2.5 kept."""
    return ("%f" % value).rstrip("0").rstrip(".") if value % 1 else "%d" % value
