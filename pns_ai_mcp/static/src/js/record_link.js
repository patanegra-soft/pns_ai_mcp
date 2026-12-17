/** @odoo-module **/
/**
 * A record link inside an HTML field (a.o_ai_record_link, href /web#id=…&model=…)
 * opens as an action, so the breadcrumb keeps the page it came from.
 * Ctrl, Shift or the wheel still open it in a new tab through the href.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { registry } from "@web/core/registry";

function recordOf(link) {
    const params = new URLSearchParams((link.getAttribute("href") || "").split("#")[1] || "");
    const id = parseInt(params.get("id"), 10);
    const model = params.get("model");
    return id && model ? { id, model } : null;
}

registry.category("services").add("ai_record_link", {
    dependencies: ["action"],
    start(env, { action }) {
        document.addEventListener("click", (ev) => {
            const link = ev.target.closest && ev.target.closest("a.o_ai_record_link");
            if (!link || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) {
                return;
            }
            const record = recordOf(link);
            if (!record) {
                return;
            }
            ev.preventDefault();
            ev.stopPropagation();
            action.doAction({
                type: "ir.actions.act_window",
                res_model: record.model,
                res_id: record.id,
                views: [[false, "form"]],
                target: "current",
            });
        }, true);
    },
});
