/** @odoo-module **/
/**
 * Operations cogMenu item for Whitelist list view (Odoo 17+).
 * Opens the tools wizard with Import/Export operations.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { addTools } from "@pns_base/js/pns_tools";

addTools("whitelist_tools", { model: "ai.url.whitelist", action: "pns_ai_mcp.action_whitelist_tools_wizard" });
