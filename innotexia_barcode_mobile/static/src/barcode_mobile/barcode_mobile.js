/** @odoo-module **/

import { Component, onWillStart, proxy, signal, useProps } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useBus, useService } from "@web/core/utils/hooks";
import { scanBarcode } from "@web/core/barcode/barcode_dialog";
import { isBarcodeScannerSupported } from "@web/core/barcode/barcode_video_scanner";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { feedback } from "./feedback";

const MODEL = "innotexia.barcode.mobile";
const SOUND_KEY = "innotexia_barcode_mobile.sound";

export class BarcodeMobile extends Component {
    static template = "innotexia_barcode_mobile.BarcodeMobile";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.dialog = useService("dialog");
        this.manualInput = signal.ref();
        this.cameraSupported = isBarcodeScannerSupported();
        this.state = proxy({
            screen: "home",
            home: null,
            kind: null,
            pickings: [],
            search: "",
            picking: null,
            inventory: null,
            lookup: null,
            message: null,
            needLot: null,
            busy: false,
            sound: this._readSound(),
        });
        const barcode = this.env.services.barcode;
        if (barcode && barcode.bus) {
            useBus(barcode.bus, "barcode_scanned", (ev) => this.onScan(ev.detail.barcode));
        }
        onWillStart(async () => {
            const params = (this.props.action && this.props.action.params) || {};
            if (params.picking_id) {
                await this.openPicking(params.picking_id);
            } else {
                await this.loadHome();
            }
        });
    }

    // ---------------------------------------------------------------- utils
    _readSound() {
        try {
            return window.localStorage.getItem(SOUND_KEY) !== "0";
        } catch {
            return true;
        }
    }

    toggleSound() {
        this.state.sound = !this.state.sound;
        try {
            window.localStorage.setItem(SOUND_KEY, this.state.sound ? "1" : "0");
        } catch {
            // private mode: keep the value for this session only
        }
    }

    async call(method, args) {
        this.state.busy = true;
        try {
            return await this.orm.call(MODEL, method, args);
        } finally {
            this.state.busy = false;
        }
    }

    setMessage(message) {
        if (message && message.level === "lot") {
            // A lot/serial number is awaited: the yellow bar says it, just beep.
            this.state.message = null;
            feedback("info", this.state.sound);
            return;
        }
        this.state.message = message || null;
        if (message) {
            feedback(message.level, this.state.sound);
        }
    }

    errorMessage(error) {
        const data = error && error.data;
        const text = (data && data.message) || (error && error.message) || _t("Unexpected error");
        this.setMessage({ level: "error", text });
    }

    formatQty(value) {
        const n = Number(value || 0);
        return Number.isInteger(n) ? String(n) : n.toFixed(2).replace(/0+$/, "").replace(/\.$/, "");
    }

    get title() {
        switch (this.state.screen) {
            case "list":
                return this.kindLabel(this.state.kind);
            case "picking":
                return this.state.picking ? this.state.picking.name : "";
            case "inventory":
                return _t("Inventory count");
            case "lookup":
                return _t("Product lookup");
            default:
                return _t("Mobile Barcode");
        }
    }

    kindLabel(kind) {
        return {
            incoming: _t("Receipts"),
            outgoing: _t("Deliveries"),
            internal: _t("Internal transfers"),
        }[kind];
    }

    get scanHint() {
        if (this.state.needLot) {
            return _t("Scan the lot/serial number of %s", this.state.needLot.name);
        }
        switch (this.state.screen) {
            case "list":
                return _t("Scan a transfer reference or pick one below");
            case "picking":
                return _t("Scan products, lots or packagings");
            case "inventory":
                return _t("Scan a location, then products");
            case "lookup":
                return _t("Scan a product, a lot or a location");
            default:
                return _t("Scan a transfer, a product or a location");
        }
    }

    // ---------------------------------------------------------- navigation
    async loadHome() {
        this.state.home = await this.call("get_home", []);
        this.state.screen = "home";
        this.state.needLot = null;
    }

    async goHome() {
        this.setMessage(null);
        await this.loadHome();
    }

    async goBack() {
        this.setMessage(null);
        this.state.needLot = null;
        if (this.state.screen === "picking" && this.state.kind) {
            await this.openList(this.state.kind);
        } else {
            await this.loadHome();
        }
    }

    async openList(kind) {
        this.state.kind = kind;
        this.state.pickings = await this.call("get_pickings", [kind, this.state.search || ""]);
        this.state.screen = "list";
    }

    async onSearch(ev) {
        this.state.search = ev.target.value;
        await this.openList(this.state.kind);
    }

    async openPicking(pickingId) {
        const data = await this.call("get_picking", [pickingId]);
        this.state.picking = data;
        this.state.kind = this.state.kind || data.kind;
        this.state.needLot = null;
        this.state.screen = "picking";
    }

    async openInventory(locationId = false) {
        this.applyInventory(await this.call("get_inventory", [locationId]));
        this.state.screen = "inventory";
    }

    openLookup() {
        this.state.lookup = null;
        this.state.screen = "lookup";
    }

    closeApp() {
        this.actionService.doAction("stock.stock_picking_type_action", { clearBreadcrumbs: true });
    }

    // ---------------------------------------------------------------- scan
    async scanWithCamera() {
        let code;
        try {
            code = await scanBarcode(this.env);
        } catch (error) {
            this.errorMessage(error);
            return;
        }
        if (code) {
            await this.onScan(code);
        }
    }

    async onManualKey(ev) {
        if (ev.key === "Enter") {
            const code = ev.target.value.trim();
            ev.target.value = "";
            if (code) {
                await this.onScan(code);
            }
        }
    }

    async onScan(code) {
        if (!code || this.state.busy) {
            return;
        }
        const input = this.manualInput();
        if (input) {
            input.value = "";
        }
        try {
            switch (this.state.screen) {
                case "picking":
                    return await this.scanInPicking(code);
                case "inventory":
                    return await this.scanInInventory(code);
                default:
                    return await this.scanLookup(code);
            }
        } catch (error) {
            this.errorMessage(error);
        }
    }

    async scanInPicking(code) {
        const res = await this.call("scan_picking", [
            this.state.picking.id,
            code,
            this.state.needLot ? this.state.needLot.id : false,
        ]);
        if (res.open_picking) {
            await this.openPicking(res.open_picking);
            this.setMessage({ level: "info", text: _t("Transfer %s opened", this.state.picking.name) });
            return;
        }
        this.state.picking = res;
        this.state.needLot = res.need_lot || null;
        this.setMessage(res.message);
    }

    async scanLookup(code) {
        const res = await this.call("lookup", [code]);
        if (res.open_picking) {
            await this.openPicking(res.open_picking);
            return;
        }
        this.state.lookup = res;
        this.state.screen = "lookup";
        this.setMessage({ level: "success", text: (res.product || res.location).name });
    }

    // ------------------------------------------------------------- picking
    async changeQty(line, delta) {
        try {
            this.state.picking = await this.call("set_move_qty", [
                this.state.picking.id,
                line.move_id,
                Math.max((line.scanned || 0) + delta, 0),
            ]);
        } catch (error) {
            this.errorMessage(error);
        }
    }

    async setQty(line, ev) {
        try {
            this.state.picking = await this.call("set_move_qty", [
                this.state.picking.id,
                line.move_id,
                parseFloat(ev.target.value) || 0,
            ]);
        } catch (error) {
            this.errorMessage(error);
        }
    }

    async removeScan(scan) {
        try {
            this.state.picking = await this.call("set_scan_qty", [this.state.picking.id, scan.id, 0]);
        } catch (error) {
            this.errorMessage(error);
        }
    }

    async fillAll() {
        try {
            this.state.picking = await this.call("fill_picking", [this.state.picking.id]);
            this.setMessage({ level: "success", text: _t("All untracked lines set to the planned quantity") });
        } catch (error) {
            this.errorMessage(error);
        }
    }

    cancelLot() {
        this.state.needLot = null;
        this.setMessage(null);
    }

    get pickingIncomplete() {
        const picking = this.state.picking;
        return picking && picking.lines.some((l) => !l.done && !l.complete);
    }

    validate() {
        const picking = this.state.picking;
        if (this.pickingIncomplete) {
            this.dialog.add(ConfirmationDialog, {
                title: _t("Some quantities are missing"),
                body: _t("Create a backorder for the remaining quantities?"),
                confirmLabel: _t("Create backorder"),
                confirm: () => this._validate(true),
                cancelLabel: _t("No backorder"),
                cancel: () => this._validate(false),
            });
        } else {
            this._validate(true);
        }
        return picking;
    }

    async _validate(backorder) {
        try {
            const res = await this.call("validate_picking", [this.state.picking.id, backorder]);
            if (res.action) {
                await this.actionService.doAction(res.action, {
                    onClose: () => this.openPicking(this.state.picking.id).catch(() => this.goBack()),
                });
                return;
            }
            if (res.done) {
                const kind = this.state.picking.kind;
                let text = res.message.text;
                if (res.backorders && res.backorders.length) {
                    text += " " + _t("Backorder: %s", res.backorders.join(", "));
                }
                await this.openList(kind);
                this.setMessage({ level: "success", text });
            } else if (res.picking) {
                this.state.picking = res.picking;
            }
        } catch (error) {
            this.errorMessage(error);
        }
    }

    // ----------------------------------------------------------- inventory
    applyInventory(data) {
        this.state.inventory = data;
        this.state.needLot = data.need_lot || null;
        if (data.message) {
            this.setMessage(data.message);
        }
    }

    async scanInInventory(code) {
        this.applyInventory(await this.call("scan_inventory", [
            this.state.inventory.location.id,
            code,
            this.state.needLot ? this.state.needLot.id : false,
        ]));
    }

    async changeCount(line, delta) {
        try {
            this.applyInventory(await this.call("set_count", [
                this.state.inventory.location.id,
                line.quant_id,
                Math.max((line.counted || 0) + delta, 0),
            ]));
        } catch (error) {
            this.errorMessage(error);
        }
    }

    async setCount(line, ev) {
        try {
            this.applyInventory(await this.call("set_count", [
                this.state.inventory.location.id,
                line.quant_id,
                parseFloat(ev.target.value) || 0,
            ]));
        } catch (error) {
            this.errorMessage(error);
        }
    }

    async removeCount(line) {
        try {
            this.applyInventory(await this.call("set_count", [
                this.state.inventory.location.id,
                line.quant_id,
                -1,
            ]));
        } catch (error) {
            this.errorMessage(error);
        }
    }

    confirmApplyInventory() {
        this.dialog.add(ConfirmationDialog, {
            title: _t("Apply inventory"),
            body: _t("Update the stock of %s with the counted quantities?", this.state.inventory.location.name),
            confirmLabel: _t("Apply"),
            confirm: () => this._applyInventory(),
            cancel: () => {},
        });
    }

    async _applyInventory() {
        try {
            const res = await this.call("apply_inventory", [this.state.inventory.location.id]);
            if (res.action) {
                await this.actionService.doAction(res.action, {
                    onClose: () => this.openInventory(this.state.inventory.location.id),
                });
                return;
            }
            this.applyInventory(res);
        } catch (error) {
            this.errorMessage(error);
        }
    }
}

registry.category("actions").add("innotexia_barcode_mobile.main", BarcodeMobile);
