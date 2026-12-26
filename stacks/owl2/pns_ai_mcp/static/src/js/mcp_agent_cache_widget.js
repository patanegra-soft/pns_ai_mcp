/** @odoo-module **/
/**
 * Read-only Text field for agent cache with clipboard copy button.
 * The copy itself is pns_base's PnsCopyField.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */

import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { PnsCopyField } from "@pns_base/js/pns_copy_field";

export class MCPAgentCacheField extends PnsCopyField {
    static template = "pns_ai_mcp.AgentCacheTextField";

    get copyTitle() {
        return _t("Copy to clipboard");
    }

    get copiedMessage() {
        return _t("Copied to clipboard");
    }

    get failedMessage() {
        return _t("Could not copy to clipboard");
    }
}

registry.category("fields").add("agent_cache_copy", {
    component: MCPAgentCacheField,
    supportedTypes: ["text"],
});
