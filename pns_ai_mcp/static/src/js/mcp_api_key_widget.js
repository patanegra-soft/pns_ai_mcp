/** @odoo-module **/
/**
 * mcp_api_key_widget.js  (Odoo 16+)
 * Custom field widget: shows API key value + clipboard copy button.
 * The copy itself is pns_base's PnsCopyField.
 * Legacy Odoo 14 version: mcp_api_key_widget_v14.js (loaded via assets.xml)
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */

import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { PnsCopyField } from "@pns_base/js/pns_copy_field";

export class MCPApiKeyField extends PnsCopyField {
    static template = "pns_ai_mcp.MCPApiKeyField";

    get emptyLabel() {
        return _t("No API Key");
    }

    get copiedMessage() {
        return _t("MCP API Key copied to clipboard");
    }

    get failedMessage() {
        return _t("Error copying the MCP API Key");
    }
}

registry.category("fields").add("mcp_api_key_display", {
    component: MCPApiKeyField,
    supportedTypes: ["char"],
});
