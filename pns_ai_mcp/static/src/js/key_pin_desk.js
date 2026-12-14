/** @odoo-module **/
/**
 * Key list for the temporary PIN: the paste box, and the chip on AI Users
 * with the days its PINs have left. The list goes to Odoo; nothing stays
 * in the browser.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { pnsPatch } from "@pns_base/js/pns_patch";
import { ListController } from "@web/views/list/list_controller";
import { onMounted, onWillUnmount } from "@odoo/owl";
import { session } from "@web/session";

const MODEL = "ai.mcp.user";
let services = null;

function tellList() {
    window.dispatchEvent(new CustomEvent("pns_key_pin_changed"));
}

function ensureStyle() {
    if (document.getElementById("pns-key-pin-style")) {
        return;
    }
    const style = document.createElement("style");
    style.id = "pns-key-pin-style";
    style.textContent = [
        "#pns-key-pin-layer{position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:2000;",
        "display:flex;align-items:center;justify-content:center}",
        "#pns-key-pin-card{background:#fff;color:#1f1f1f;width:min(640px,92vw);",
        "padding:16px;border-radius:8px;box-shadow:0 8px 28px rgba(0,0,0,.2)}",
        "#pns-key-pin-card textarea{width:100%;min-height:220px;font-family:monospace}",
        "#pns-key-pin-card .row{display:flex;gap:8px;justify-content:flex-end;margin-top:12px}",
    ].join("");
    document.head.appendChild(style);
}

function call(method, args) {
    return services.orm.call(MODEL, method, args || []);
}

function openLayer() {
    ensureStyle();
    const old = document.getElementById("pns-key-pin-layer");
    if (old) {
        old.remove();
    }
    const layer = document.createElement("div");
    layer.id = "pns-key-pin-layer";
    layer.innerHTML = [
        '<div id="pns-key-pin-card" role="dialog">',
        "<h3></h3><p></p><textarea></textarea>",
        '<div class="row"><button type="button" class="btn btn-secondary" data-act="clear"></button>',
        '<button type="button" class="btn btn-secondary" data-act="close"></button>',
        '<button type="button" class="btn btn-primary" data-act="keep"></button></div>',
        "</div>",
    ].join("");
    const area = layer.querySelector("textarea");
    layer.querySelector("h3").textContent = _t("Key list");
    layer.querySelector("p").textContent = _t(
        "One row per person: email, API key, name. The name is ignored. Each person whose key is right gets a PIN on AI Users; a PIN already sent stays while the key is the same. The list lasts the days set in Settings."
    );
    area.placeholder = "juan@example.com, the-api-key, Juan";
    layer.querySelector("[data-act=clear]").textContent = _t("Clear all PINs");
    layer.querySelector("[data-act=close]").textContent = _t("Close");
    layer.querySelector("[data-act=keep]").textContent = _t("Use this list");
    const shut = () => layer.remove();
    layer.querySelector("[data-act=close]").addEventListener("click", shut);
    layer.addEventListener("click", (ev) => {
        if (ev.target === layer) {
            shut();
        }
    });
    layer.querySelector("[data-act=clear]").addEventListener("click", async () => {
        await call("clear_key_list");
        shut();
        tellList();
    });
    layer.querySelector("[data-act=keep]").addEventListener("click", async () => {
        const got = await call("load_key_list", [area.value]);
        shut();
        tellList();
        let text = _t("People with a PIN: %s").replace("%s", got.made);
        if (got.left_out && got.left_out.length) {
            text += ". " + _t("Left out (no such user, or the key is not theirs):") + " "
                + got.left_out.join(", ");
        }
        services.notification.add(text, { type: got.made ? "success" : "warning" });
    });
    document.body.appendChild(layer);
    area.focus();
    call("key_list_text").then((text) => {
        if (!area.value) {
            area.value = text;
        }
    });
}

function copyStyle() {
    if (document.getElementById("pns-key-pin-copy-style")) {
        return;
    }
    const style = document.createElement("style");
    style.id = "pns-key-pin-copy-style";
    style.textContent = [
        "td.o_mcp_copy_cell:not(:empty){cursor:copy}",
        'td.o_mcp_copy_cell:not(:empty)::before{font-family:FontAwesome;content:"\\f0c5";',
        "margin-inline-end:6px;opacity:.6}",
        'td.o_mcp_copy_cell.o_mcp_copied::before{content:"\\f00c";opacity:1}',
    ].join("");
    document.head.appendChild(style);
}

async function copyCell(cell) {
    const text = (cell.textContent || "").trim();
    if (!text) {
        return false;
    }
    await navigator.clipboard.writeText(text);
    cell.classList.add("o_mcp_copied");
    cell.addEventListener("mouseleave", () => cell.classList.remove("o_mcp_copied"), { once: true });
    return true;
}

function paintChip(controller, state) {
    const root = (controller.rootRef && controller.rootRef.el) || controller.el;
    const panel = root && (root.querySelector(".o_control_panel") || root);
    if (!panel) {
        return;
    }
    const old = panel.querySelector(".o_mcp_key_pin_chip");
    if (old) {
        old.remove();
    }
    const host = panel.querySelector(".o_control_panel_main_buttons, .o_cp_buttons") || panel;
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "btn btn-sm o_mcp_key_pin_chip o_mcp_key_pin_open ms-2 align-self-center";
    chip.title = _t("Key list");
    chip.style.cssText = "border-radius: 12px; " + (state.live
        ? "background: #e3f0fb; color: #1d5f99; border: 1px solid #b6d4f0;"
        : "background: #eceff1; color: #5f6b73; border: 1px solid #d5dade;");
    const icon = document.createElement("i");
    icon.className = "fa fa-key me-1";
    chip.appendChild(icon);
    chip.appendChild(document.createTextNode(state.live
        ? _t("PINs: %s days left").replace("%s", state.days)
        : _t("PINs: none")));
    host.appendChild(chip);
}

async function refresh(controller, reload) {
    if (reload) {
        const root = controller.model && controller.model.root;
        if (root && typeof root.load === "function") {
            await root.load();
            if (typeof controller.render === "function") {
                controller.render(true);
            }
        }
    }
    paintChip(controller, await call("key_list_state"));
}

pnsPatch(ListController.prototype, "pns_ai_mcp.key_pin_desk", {
    setup() {
        super.setup();
        if (this.props.resModel !== MODEL || !session.pns_is_ai_admin) {
            return;
        }
        const onChanged = () => refresh(this, true);
        onMounted(() => {
            window.addEventListener("pns_key_pin_changed", onChanged);
            refresh(this, false);
        });
        onWillUnmount(() => window.removeEventListener("pns_key_pin_changed", onChanged));
    },
});

registry.category("services").add("pns_key_pin_desk", {
    dependencies: ["orm", "notification"],
    start(env, { orm, notification }) {
        if (!session.pns_is_ai_admin) {
            return;
        }
        services = { orm, notification };
        copyStyle();
        document.addEventListener("click", (ev) => {
            const node = ev.target.closest && ev.target.closest(".o_mcp_key_pin_open");
            if (node) {
                openLayer();
                return;
            }
            const cell = ev.target.closest && ev.target.closest("td.o_mcp_copy_cell");
            if (cell && (cell.textContent || "").trim()) {
                ev.stopPropagation();
                ev.preventDefault();
                copyCell(cell);
            }
        }, true);
    },
});
