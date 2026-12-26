/** @odoo-module **/
/**
 * Operations cogMenu item for History (ai.log) list view (Odoo 17+).
 * Opens the tools wizard with Export/Clear operations.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { addTools } from "@pns_base/js/pns_tools";

addTools("mcp_log_tools", { model: "ai.log", action: "pns_ai_mcp.action_log_tools_wizard", label: "Tools" });
