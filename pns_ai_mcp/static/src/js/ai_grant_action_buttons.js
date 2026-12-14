/** @odoo-module **/
/**
 * Accreditations list (Odoo 17+): the Tools cogMenu item, and the
 * promiscuous mode chip (on or off) in the control panel.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { registry } from "@web/core/registry";
import { Component, onMounted, xml } from "@odoo/owl";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { _t } from "@web/core/l10n/translation";
import { pnsPatch } from "@pns_base/js/pns_patch";
import { ListController } from "@web/views/list/list_controller";

const MODEL = "ai.grant";

function paintOpenMode(controller, on) {
    const root = (controller.rootRef && controller.rootRef.el) || controller.el;
    const panel = root && (root.querySelector(".o_control_panel") || root);
    if (!panel || panel.querySelector(".o_ai_grant_open_mode")) {
        return;
    }
    const host = panel.querySelector(".o_control_panel_main_buttons, .o_cp_buttons") || panel;
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "btn btn-sm o_ai_grant_open_mode ms-2 align-self-center";
    chip.title = _t("Accreditation Tools");
    chip.style.cssText = "border-radius: 12px; " + (on
        ? "background: #fbe3e1; color: #a12622; border: 1px solid #f2b8b3;"
        : "background: #eceff1; color: #5f6b73; border: 1px solid #d5dade;");
    const icon = document.createElement("i");
    icon.className = on ? "fa fa-unlock me-1" : "fa fa-lock me-1";
    chip.appendChild(icon);
    chip.appendChild(document.createTextNode(on ? _t("Promiscuous mode: on") : _t("Promiscuous mode: off")));
    chip.addEventListener("click", () => {
        controller.env.services.action.doAction("pns_ai_mcp.action_grant_tools_wizard");
    });
    host.appendChild(chip);
}

pnsPatch(ListController.prototype, "pns_ai_mcp.ai_grant_open_mode", {
    setup() {
        super.setup();
        if (this.props.resModel !== MODEL) {
            return;
        }
        onMounted(async () => {
            const on = await this.env.services.orm.call(MODEL, "open_mode_state", []);
            paintOpenMode(this, on);
        });
    },
});

class GrantToolsCogItem extends Component {
    static template = xml`<DropdownItem onSelected.bind="openWizard"><i class="fa fa-cog me-2"></i> <t t-esc="toolsLabel"/></DropdownItem>`;
    static components = { DropdownItem };
    static props = {};

    get toolsLabel() {
        return _t("Tools");
    }

    openWizard() {
        this.env.services.action.doAction("pns_ai_mcp.action_grant_tools_wizard");
    }
}

registry.category("cogMenu").add("grant_tools", {
    Component: GrantToolsCogItem,
    groupNumber: 20,
    isDisplayed: (env) => env.config.viewType === "list" && env.searchModel?.resModel === MODEL,
});
