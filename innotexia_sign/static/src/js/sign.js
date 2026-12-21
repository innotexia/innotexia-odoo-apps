/** @odoo-module ignore **/
/* E-Signature for Community (Innotexia) - signing page and field editor.
 * Plain script on purpose: it does not depend on the Owl version, so the same file runs on Odoo 17 to 20.
 * PDF pages are drawn with the pdf.js build that Odoo ships in web/static/lib/pdfjs. */
(function () {
    "use strict";

    const PDFJS_URL = "/web/static/lib/pdfjs/build/pdf.js";
    const WORKER_URL = "/web/static/lib/pdfjs/build/pdf.worker.js";
    const SIZES = {
        signature: [0.28, 0.07], initials: [0.1, 0.05], name: [0.28, 0.03],
        date: [0.16, 0.03], text: [0.28, 0.03], checkbox: [0.03, 0.022],
    };
    const ICONS = {
        signature: "fa-pencil", initials: "fa-font", name: "fa-user", date: "fa-calendar",
        text: "fa-i-cursor", checkbox: "fa-check-square-o",
    };
    const ARABIC = /[֐-ࣿיִ-ﻼ]/;

    // ------------------------------------------------------------------ helpers
    let labels = null;
    function L(key, arg) {
        if (!labels) {
            labels = {};
            document.querySelectorAll("#isg_labels [data-k]").forEach((el) => {
                labels[el.dataset.k] = el.textContent;
            });
        }
        const text = labels[key] || key;
        return arg === undefined ? text : text.replace("%s", arg);
    }

    function h(tag, attrs, children) {
        const el = document.createElement(tag);
        Object.entries(attrs || {}).forEach(([k, v]) => {
            if (v === undefined || v === null || v === false) {
                return;
            }
            if (k === "class") {
                el.className = v;
            } else if (k === "text") {
                el.textContent = v;
            } else if (k.startsWith("on")) {
                el.addEventListener(k.slice(2), v);
            } else {
                el.setAttribute(k, v === true ? "" : v);
            }
        });
        (children || []).forEach((c) => c && el.appendChild(typeof c === "string" ? document.createTextNode(c) : c));
        return el;
    }

    let pdfjsPromise = null;
    // Odoo 18+ ships pdf.js as an ES module, Odoo 17 as a UMD script: try both.
    function loadPdfJs() {
        const ready = () => window.pdfjsLib || window["pdfjs-dist/build/pdf"];
        const classic = () => new Promise((resolve, reject) => {
            const script = document.createElement("script");
            script.src = PDFJS_URL;
            script.onload = () => (ready() ? resolve(ready()) : reject(new Error("pdf.js")));
            script.onerror = reject;
            document.head.appendChild(script);
        });
        if (!pdfjsPromise) {
            pdfjsPromise = (async () => {
                if (ready()) {
                    return ready();
                }
                try {
                    const mod = await import(PDFJS_URL);
                    if (mod && mod.getDocument) {
                        return mod;
                    }
                } catch {
                    // not an ES module: load it as a classic script below
                }
                return ready() || classic();
            })().then((lib) => {
                lib.GlobalWorkerOptions.workerSrc = WORKER_URL;
                return lib;
            });
        }
        return pdfjsPromise;
    }

    async function renderPdf(url, container) {
        container.innerHTML = "";
        const loading = h("div", { class: "text-center text-muted py-5", text: L("loading") });
        container.appendChild(loading);
        let pdf;
        try {
            const lib = await loadPdfJs();
            const response = await fetch(url, { credentials: "same-origin" });
            if (!response.ok) {
                throw new Error(String(response.status));
            }
            pdf = await lib.getDocument({ data: new Uint8Array(await response.arrayBuffer()) }).promise;
        } catch (error) {
            loading.className = "alert alert-danger m-3";
            loading.textContent = L("error");
            throw error;
        }
        loading.remove();
        const pages = [];
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        for (let n = 1; n <= pdf.numPages; n++) {
            const page = await pdf.getPage(n);
            const base = page.getViewport({ scale: 1 });
            const target = Math.min(container.clientWidth - 8, 880) || 800;
            const viewport = page.getViewport({ scale: (target / base.width) * ratio });
            const canvas = h("canvas", { class: "o_isg_canvas" });
            canvas.width = Math.floor(viewport.width);
            canvas.height = Math.floor(viewport.height);
            const wrap = h("div", { class: "o_isg_page", dir: "ltr", "data-page": n }, [canvas]);
            wrap.style.aspectRatio = base.width + " / " + base.height;
            container.appendChild(h("div", { class: "o_isg_page_label small text-muted", text: L("page") + " " + n }));
            container.appendChild(wrap);
            await page.render({ canvas, canvasContext: canvas.getContext("2d"), viewport }).promise;
            pages.push(wrap);
        }
        return pages;
    }

    function place(el, f) {
        el.style.left = f.x * 100 + "%";
        el.style.top = f.y * 100 + "%";
        el.style.width = f.w * 100 + "%";
        el.style.height = f.h * 100 + "%";
    }

    async function post(url, data, csrf) {
        const form = new FormData();
        form.append("csrf_token", csrf);
        Object.entries(data).forEach(([k, v]) => form.append(k, v));
        const response = await fetch(url, { method: "POST", body: form, credentials: "same-origin" });
        let json = {};
        try {
            json = await response.json();
        } catch {
            json = { error: L("error") };
        }
        if (!response.ok || json.error) {
            throw new Error(json.error || L("error"));
        }
        return json;
    }

    function modal(title, body, buttons) {
        const close = () => overlay.remove();
        const footer = h("div", { class: "o_isg_modal_footer d-flex gap-2 justify-content-end mt-3" });
        buttons.forEach((b) => footer.appendChild(h("button", {
            type: "button", class: "btn " + (b.primary ? "btn-primary" : b.danger ? "btn-danger" : "btn-light"),
            text: b.label, onclick: () => b.action(close),
        })));
        const box = h("div", { class: "o_isg_modal", role: "dialog", "aria-modal": "true" }, [
            h("div", { class: "d-flex align-items-center mb-2" }, [
                h("div", { class: "fw-bold flex-grow-1", text: title }),
                h("button", { type: "button", class: "btn-close", "aria-label": L("cancel"), onclick: close }),
            ]),
            body, footer,
        ]);
        const overlay = h("div", { class: "o_isg_overlay", onclick: (ev) => ev.target === overlay && close() }, [box]);
        document.body.appendChild(overlay);
        return close;
    }

    function textToPng(text, wPx, hPx, opts) {
        const scale = 3;
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(10, Math.round(wPx * scale));
        canvas.height = Math.max(10, Math.round(hPx * scale));
        const ctx = canvas.getContext("2d");
        const rtl = ARABIC.test(text);
        const family = (opts && opts.cursive) ? "'Segoe Script','Brush Script MT','Snell Roundhand',cursive" :
            "'Noto Sans','Noto Naskh Arabic','Segoe UI',Arial,sans-serif";
        let size = canvas.height * 0.72;
        ctx.font = size + "px " + family;
        while (size > 6 && ctx.measureText(text).width > canvas.width * 0.97) {
            size -= 1;
            ctx.font = size + "px " + family;
        }
        ctx.fillStyle = "#111827";
        ctx.textBaseline = "middle";
        ctx.direction = rtl ? "rtl" : "ltr";
        ctx.textAlign = rtl ? "right" : "left";
        ctx.fillText(text, rtl ? canvas.width - 2 : 2, canvas.height / 2);
        return canvas.toDataURL("image/png");
    }

    // ------------------------------------------------------------------ signature pad
    function signaturePad(defaultName, initials) {
        let mode = "draw";
        const canvas = h("canvas", { class: "o_isg_pad" });
        canvas.width = 900;
        canvas.height = 300;
        const ctx = canvas.getContext("2d");
        let strokes = [];
        let drawing = false;
        const typed = h("input", { type: "text", class: "form-control mt-2 d-none", placeholder: L("your_name") });
        typed.value = initials ? defaultName.split(/\s+/).map((w) => w[0] || "").join("").toUpperCase() : defaultName;
        const file = h("input", { type: "file", accept: "image/png,image/jpeg", class: "form-control mt-2 d-none" });
        let uploaded = null;

        function redraw() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            ctx.strokeStyle = "#111827";
            ctx.lineWidth = 5;
            ctx.lineCap = "round";
            ctx.lineJoin = "round";
            if (mode === "draw") {
                strokes.forEach((s) => {
                    ctx.beginPath();
                    s.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
                    if (s.length === 1) {
                        ctx.lineTo(s[0][0] + 0.1, s[0][1] + 0.1);
                    }
                    ctx.stroke();
                });
            } else if (mode === "type" && typed.value.trim()) {
                const img = new Image();
                img.onload = () => ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
                img.src = textToPng(typed.value.trim(), canvas.width / 3, canvas.height / 3, { cursive: true });
            } else if (mode === "upload" && uploaded) {
                const r = Math.min(canvas.width / uploaded.width, canvas.height / uploaded.height);
                const w = uploaded.width * r;
                const hh = uploaded.height * r;
                ctx.drawImage(uploaded, (canvas.width - w) / 2, (canvas.height - hh) / 2, w, hh);
            }
        }
        function point(ev) {
            const rect = canvas.getBoundingClientRect();
            return [(ev.clientX - rect.left) * (canvas.width / rect.width), (ev.clientY - rect.top) * (canvas.height / rect.height)];
        }
        canvas.addEventListener("pointerdown", (ev) => {
            if (mode !== "draw") {
                return;
            }
            drawing = true;
            try {
                canvas.setPointerCapture(ev.pointerId);
            } catch {
                // synthetic or already released pointer: drawing still works
            }
            strokes.push([point(ev)]);
            redraw();
        });
        canvas.addEventListener("pointermove", (ev) => {
            if (drawing) {
                strokes[strokes.length - 1].push(point(ev));
                redraw();
            }
        });
        const stop = () => (drawing = false);
        canvas.addEventListener("pointerup", stop);
        canvas.addEventListener("pointercancel", stop);
        typed.addEventListener("input", redraw);
        file.addEventListener("change", () => {
            const f = file.files[0];
            if (!f || f.size > 3 * 1024 * 1024) {
                return;
            }
            const img = new Image();
            img.onload = () => {
                uploaded = img;
                redraw();
            };
            img.src = URL.createObjectURL(f);
        });

        const tabs = h("div", { class: "btn-group w-100 mb-2", role: "group" });
        const hint = h("div", { class: "o_isg_pad_hint small text-muted", text: L("draw_here") });
        ["draw", "type", "upload"].forEach((m) => {
            tabs.appendChild(h("button", {
                type: "button", class: "btn btn-sm " + (m === mode ? "btn-dark" : "btn-outline-dark"), "data-m": m, text: L(m),
                onclick: (ev) => {
                    mode = m;
                    tabs.querySelectorAll("button").forEach((b) => (b.className = "btn btn-sm " + (b.dataset.m === m ? "btn-dark" : "btn-outline-dark")));
                    typed.classList.toggle("d-none", m !== "type");
                    file.classList.toggle("d-none", m !== "upload");
                    hint.classList.toggle("d-none", m !== "draw");
                    redraw();
                },
            }));
        });
        const clear = h("button", { type: "button", class: "btn btn-link btn-sm px-0", text: L("clear"), onclick: () => {
            strokes = [];
            uploaded = null;
            typed.value = "";
            redraw();
        } });
        const body = h("div", {}, [tabs, h("div", { class: "o_isg_pad_wrap" }, [canvas, hint]), typed, file, clear]);

        function isEmpty() {
            if (mode === "draw") {
                return !strokes.length;
            }
            return mode === "type" ? !typed.value.trim() : !uploaded;
        }
        function exportPng() {
            // crop to the drawn area so that the signature fills its box
            const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
            let minX = canvas.width;
            let minY = canvas.height;
            let maxX = 0;
            let maxY = 0;
            for (let y = 0; y < canvas.height; y += 2) {
                for (let x = 0; x < canvas.width; x += 2) {
                    if (data[(y * canvas.width + x) * 4 + 3] > 10) {
                        minX = Math.min(minX, x);
                        minY = Math.min(minY, y);
                        maxX = Math.max(maxX, x);
                        maxY = Math.max(maxY, y);
                    }
                }
            }
            if (maxX <= minX || maxY <= minY) {
                return null;
            }
            const pad = 8;
            const out = document.createElement("canvas");
            out.width = Math.min(canvas.width, maxX - minX + 2 * pad);
            out.height = Math.min(canvas.height, maxY - minY + 2 * pad);
            out.getContext("2d").drawImage(canvas, Math.max(0, minX - pad), Math.max(0, minY - pad), out.width, out.height, 0, 0, out.width, out.height);
            return out.toDataURL("image/png");
        }
        setTimeout(redraw);
        return { body, isEmpty, exportPng };
    }

    // ------------------------------------------------------------------ signing page
    async function signApp(root) {
        const p = JSON.parse(root.dataset.payload);
        const csrf = root.dataset.csrf;
        const pagesEl = root.querySelector(".o_isg_pages");
        const progress = root.querySelector(".o_isg_progress");
        const finishBtn = root.querySelector(".o_isg_finish_btn");
        const values = {};
        const els = {};
        let adopted = { signature: null, initials: null };
        const pages = await renderPdf(p.pdf_url, pagesEl);
        const today = new Date(p.date + "T12:00:00");
        const dateText = new Intl.DateTimeFormat(document.documentElement.lang || undefined).format(today);

        p.others.forEach((f) => {
            const page = pages[f.page - 1];
            if (page) {
                const el = h("div", { class: "o_isg_field o_isg_other" });
                place(el, f);
                page.appendChild(el);
            }
        });

        function filled(f) {
            const v = values[f.id];
            return !!(v && (v.image || (v.value && v.value.trim())));
        }
        function refresh() {
            const left = p.fields.filter((f) => f.required && !filled(f)).length;
            progress.textContent = left ? L("left", left) : L("all_done");
            finishBtn.disabled = !!left;
            p.fields.forEach((f) => els[f.id] && els[f.id].classList.toggle("o_isg_filled", filled(f)));
        }
        function show(f) {
            const el = els[f.id];
            const v = values[f.id] || {};
            el.querySelectorAll(".o_isg_value").forEach((n) => n.remove());
            if (f.type === "signature" || f.type === "initials") {
                if (v.image) {
                    el.appendChild(h("img", { class: "o_isg_value", src: v.image, alt: L(f.type) }));
                }
            } else if (f.type === "checkbox") {
                if (v.value) {
                    el.appendChild(h("span", { class: "o_isg_value fa fa-check" }));
                }
            } else if (f.type === "date") {
                el.appendChild(h("span", { class: "o_isg_value o_isg_text", text: v.value || "" }));
            }
            refresh();
        }
        function openPad(f) {
            const pad = signaturePad(p.name, f.type === "initials");
            modal(L(f.type === "initials" ? "initials" : "signature"), pad.body, [
                { label: L("cancel"), action: (close) => close() },
                { label: L("adopt"), primary: true, action: (close) => {
                    const png = pad.isEmpty() ? null : pad.exportPng();
                    if (!png) {
                        return;
                    }
                    adopted[f.type] = png;
                    p.fields.filter((o) => o.type === f.type && (o.id === f.id || !filled(o))).forEach((o) => {
                        values[o.id] = { value: "", image: png };
                        show(o);
                    });
                    close();
                } },
            ]);
        }

        p.fields.forEach((f) => {
            const page = pages[f.page - 1];
            if (!page) {
                return;
            }
            const el = h("div", { class: "o_isg_field o_isg_mine o_isg_" + f.type, tabindex: "0", title: f.label || L(f.type) });
            place(el, f);
            el.appendChild(h("span", { class: "o_isg_tag", text: (f.label || L(f.type)) + (f.required ? "" : " (" + L("optional") + ")") }));
            if (f.type === "name" || f.type === "text") {
                const input = h("input", { type: "text", class: "o_isg_input", "aria-label": f.label || L(f.type), placeholder: L("type_here") });
                if (f.type === "name") {
                    input.value = p.name;
                    values[f.id] = { value: p.name };
                }
                input.addEventListener("input", () => {
                    values[f.id] = { value: input.value };
                    refresh();
                });
                el.appendChild(input);
            } else {
                const act = () => {
                    if (f.type === "signature" || f.type === "initials") {
                        if (adopted[f.type] && !filled(f)) {
                            values[f.id] = { value: "", image: adopted[f.type] };
                            show(f);
                        } else {
                            openPad(f);
                        }
                    } else if (f.type === "checkbox") {
                        values[f.id] = { value: filled(f) ? "" : "1" };
                        show(f);
                    } else if (f.type === "date") {
                        values[f.id] = { value: dateText };
                        show(f);
                    }
                };
                el.addEventListener("click", act);
                el.addEventListener("keydown", (ev) => (ev.key === "Enter" || ev.key === " ") && (ev.preventDefault(), act()));
            }
            if (f.type === "date") {
                values[f.id] = { value: dateText };
            }
            els[f.id] = el;
            page.appendChild(el);
            if (f.type === "date") {
                show(f);
            }
        });
        refresh();

        root.querySelector(".o_isg_next_btn").addEventListener("click", () => {
            const next = p.fields.find((f) => f.required && !filled(f)) || p.fields.find((f) => !filled(f)) || p.fields[0];
            if (next && els[next.id]) {
                els[next.id].scrollIntoView({ behavior: "smooth", block: "center" });
                els[next.id].classList.add("o_isg_flash");
                setTimeout(() => els[next.id].classList.remove("o_isg_flash"), 1200);
                const input = els[next.id].querySelector("input");
                (input || els[next.id]).focus({ preventScroll: true });
            }
        });

        function payload() {
            const out = {};
            p.fields.forEach((f) => {
                const v = values[f.id];
                if (!v) {
                    return;
                }
                let image = v.image || null;
                const text = (v.value || "").trim();
                if (!image && text && (f.type === "name" || f.type === "text" || f.type === "date")) {
                    const box = els[f.id].getBoundingClientRect();
                    image = textToPng(text, box.width, box.height);
                }
                out[f.id] = { value: text, image };
            });
            return JSON.stringify(out);
        }
        async function submit(otp) {
            finishBtn.disabled = true;
            try {
                await post(p.submit_url, { payload: payload(), otp: otp || "" }, csrf);
                window.location.reload();
            } catch (error) {
                finishBtn.disabled = false;
                window.alert(error.message);
            }
        }
        finishBtn.addEventListener("click", () => {
            if (p.fields.some((f) => f.required && !filled(f))) {
                window.alert(L("required"));
                return;
            }
            if (!p.otp) {
                submit();
                return;
            }
            const info = h("div", { class: "small text-muted mb-2" });
            const code = h("input", { type: "text", inputmode: "numeric", autocomplete: "one-time-code", maxlength: "6", class: "form-control form-control-lg text-center", placeholder: L("otp_label") });
            const send = h("button", { type: "button", class: "btn btn-outline-primary w-100 mb-2", text: L("otp_send"), onclick: async () => {
                try {
                    const res = await post(p.otp_url, {}, csrf);
                    info.textContent = L("otp_sent", res.email);
                } catch (error) {
                    info.textContent = error.message;
                }
            } });
            modal(L("otp_title"), h("div", {}, [send, info, code]), [
                { label: L("cancel"), action: (close) => close() },
                { label: L("finish"), primary: true, action: (close) => {
                    close();
                    submit(code.value);
                } },
            ]);
        });
        root.querySelector(".o_isg_refuse_btn").addEventListener("click", () => {
            const reason = h("textarea", { class: "form-control", rows: "3", placeholder: L("refuse_reason") });
            modal(L("refuse"), reason, [
                { label: L("cancel"), action: (close) => close() },
                { label: L("refuse_confirm"), danger: true, action: async (close) => {
                    try {
                        await post(p.refuse_url, { reason: reason.value }, csrf);
                        window.location.reload();
                    } catch (error) {
                        window.alert(error.message);
                    }
                    close();
                } },
            ]);
        });
    }

    // ------------------------------------------------------------------ field editor
    async function editorApp(root) {
        const p = JSON.parse(root.dataset.payload);
        const csrf = root.dataset.csrf;
        const pagesEl = root.querySelector(".o_isg_pages");
        const palette = root.querySelector(".o_isg_palette");
        const props = root.querySelector(".o_isg_props");
        const list = root.querySelector(".o_isg_list");
        const saveBtn = root.querySelector(".o_isg_save_btn");
        const roles = p.roles;
        let fields = p.fields.map((f) => Object.assign({ key: "f" + f.id }, f));
        let seq = 0;
        let armed = null;
        let selected = null;
        let dirty = false;
        let role = roles.length ? roles[0].id : false;
        const els = {};
        const pages = await renderPdf(p.pdf_url, pagesEl);

        const color = (f) => (roles.find((r) => r.id === f.role_id) || {}).color || "#714B67";
        const roleName = (id) => (roles.find((r) => r.id === id) || {}).name || L("first_signer");
        function markDirty() {
            dirty = true;
            saveBtn.textContent = L("save") + " •";
        }

        Object.keys(SIZES).forEach((type) => {
            palette.appendChild(h("button", { type: "button", class: "btn btn-outline-secondary text-start", "data-type": type, onclick: () => {
                armed = armed === type ? null : type;
                palette.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.type === armed));
                pagesEl.classList.toggle("o_isg_armed", !!armed);
            } }, [h("i", { class: "fa fa-fw me-2 " + ICONS[type] }), L(type === "signature" ? "signature" : type)]));
        });
        if (!p.single && roles.length) {
            const sel = h("select", { class: "form-select form-select-sm mt-1", onchange: (ev) => (role = parseInt(ev.target.value, 10) || false) },
                roles.map((r) => h("option", { value: r.id, text: r.name })));
            palette.appendChild(h("label", { class: "small text-muted mt-2", text: L("role") }));
            palette.appendChild(sel);
        }

        function renderList() {
            list.innerHTML = "";
            if (!fields.length) {
                list.appendChild(h("div", { class: "text-muted", text: L("no_field") }));
            }
            fields.slice().sort((a, b) => a.page - b.page || a.y - b.y).forEach((f) => {
                list.appendChild(h("div", { class: "o_isg_list_item" + (selected === f ? " active" : ""), onclick: () => select(f, true) }, [
                    h("i", { class: "fa fa-fw me-1 " + ICONS[f.type], style: "color:" + color(f) }),
                    (f.label || L(f.type)) + " · " + L("page") + " " + f.page + (p.single ? "" : " · " + roleName(f.role_id)),
                ]));
            });
        }
        function renderProps() {
            props.innerHTML = "";
            if (!selected) {
                return;
            }
            const f = selected;
            const children = [h("div", { class: "fw-bold small mb-1", text: L(f.type) })];
            if (!p.single && roles.length) {
                children.push(h("label", { class: "small text-muted", text: L("role") }));
                const sel = h("select", { class: "form-select form-select-sm mb-2", onchange: (ev) => {
                    f.role_id = parseInt(ev.target.value, 10) || false;
                    draw(f);
                    renderList();
                    markDirty();
                } }, roles.map((r) => h("option", { value: r.id, text: r.name, selected: r.id === f.role_id })));
                children.push(sel);
            }
            const label = h("input", { type: "text", class: "form-control form-control-sm mb-2", value: f.label || "", placeholder: L("label"), oninput: (ev) => {
                f.label = ev.target.value;
                renderList();
                markDirty();
            } });
            const req = h("input", { type: "checkbox", class: "form-check-input", id: "isg_req", checked: f.required, onchange: (ev) => {
                f.required = ev.target.checked;
                markDirty();
            } });
            children.push(label, h("div", { class: "form-check mb-2" }, [req, h("label", { class: "form-check-label small", for: "isg_req", text: L("mandatory") })]));
            children.push(h("button", { type: "button", class: "btn btn-sm btn-outline-danger", text: L("delete"), onclick: () => remove(f) }));
            props.appendChild(h("div", { class: "border rounded p-2 bg-light" }, children));
        }
        function select(f, scroll) {
            selected = f;
            Object.values(els).forEach((el) => el.classList.remove("o_isg_selected"));
            if (f && els[f.key]) {
                els[f.key].classList.add("o_isg_selected");
                if (scroll) {
                    els[f.key].scrollIntoView({ behavior: "smooth", block: "center" });
                }
            }
            renderProps();
            renderList();
        }
        function remove(f) {
            fields = fields.filter((o) => o !== f);
            els[f.key].remove();
            delete els[f.key];
            select(null);
            markDirty();
        }
        function draw(f) {
            let el = els[f.key];
            if (!el) {
                el = h("div", { class: "o_isg_field o_isg_edit o_isg_" + f.type, tabindex: "0" });
                el.appendChild(h("span", { class: "o_isg_tag" }));
                el.appendChild(h("span", { class: "o_isg_handle" }));
                els[f.key] = el;
                pages[f.page - 1].appendChild(el);
                bindDrag(f, el);
            }
            place(el, f);
            el.style.setProperty("--isg-color", color(f));
            el.querySelector(".o_isg_tag").textContent = (f.label || L(f.type)) + (p.single ? "" : " · " + roleName(f.role_id));
        }
        function bindDrag(f, el) {
            el.addEventListener("pointerdown", (ev) => {
                ev.stopPropagation();
                select(f);
                const page = el.parentElement.getBoundingClientRect();
                const resize = ev.target.classList.contains("o_isg_handle");
                const start = { x: ev.clientX, y: ev.clientY, fx: f.x, fy: f.y, fw: f.w, fh: f.h };
                el.setPointerCapture(ev.pointerId);
                const move = (e) => {
                    const dx = (e.clientX - start.x) / page.width;
                    const dy = (e.clientY - start.y) / page.height;
                    if (resize) {
                        f.w = Math.min(1 - f.x, Math.max(0.01, start.fw + dx));
                        f.h = Math.min(1 - f.y, Math.max(0.008, start.fh + dy));
                    } else {
                        f.x = Math.min(1 - f.w, Math.max(0, start.fx + dx));
                        f.y = Math.min(1 - f.h, Math.max(0, start.fy + dy));
                    }
                    place(el, f);
                    markDirty();
                };
                const up = () => {
                    el.removeEventListener("pointermove", move);
                    el.removeEventListener("pointerup", up);
                    renderList();
                };
                el.addEventListener("pointermove", move);
                el.addEventListener("pointerup", up);
            });
            el.addEventListener("keydown", (ev) => {
                if (ev.key === "Delete" || ev.key === "Backspace") {
                    remove(f);
                }
            });
        }
        pages.forEach((page, index) => {
            page.addEventListener("click", (ev) => {
                if (!armed || ev.target.closest(".o_isg_field")) {
                    return;
                }
                const rect = page.getBoundingClientRect();
                const [w, hh] = SIZES[armed];
                const f = {
                    key: "n" + ++seq, type: armed, role_id: p.single ? false : role, label: "", required: armed !== "checkbox",
                    page: index + 1, w, h: hh,
                    x: Math.min(1 - w, Math.max(0, (ev.clientX - rect.left) / rect.width - w / 2)),
                    y: Math.min(1 - hh, Math.max(0, (ev.clientY - rect.top) / rect.height - hh / 2)),
                };
                fields.push(f);
                draw(f);
                select(f);
                markDirty();
            });
        });
        fields.forEach(draw);
        renderList();

        async function save() {
            const data = fields.map((f) => ({ type: f.type, role_id: f.role_id, label: f.label, required: f.required, page: f.page, x: f.x, y: f.y, w: f.w, h: f.h }));
            await post(p.save_url, { payload: JSON.stringify(data) }, csrf);
            dirty = false;
            saveBtn.textContent = L("saved");
        }
        saveBtn.addEventListener("click", async () => {
            try {
                await save();
            } catch (error) {
                window.alert(error.message);
            }
        });
        root.querySelector(".o_isg_back_btn").addEventListener("click", async (ev) => {
            ev.preventDefault();
            try {
                if (dirty) {
                    await save();
                }
                window.location.href = p.back_url;
            } catch (error) {
                window.alert(error.message);
            }
        });
        window.addEventListener("beforeunload", (ev) => {
            if (dirty) {
                ev.preventDefault();
                ev.returnValue = L("unsaved");
            }
        });
    }

    function start() {
        const sign = document.getElementById("isg_sign_app");
        if (sign) {
            signApp(sign).catch((error) => console.error("E-Signature", error));
        }
        const editor = document.getElementById("isg_editor_app");
        if (editor) {
            editorApp(editor).catch((error) => console.error("E-Signature editor", error));
        }
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();
