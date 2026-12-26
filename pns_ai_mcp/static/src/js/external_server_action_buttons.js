/** @odoo-module **/
/**
 * Operations cogMenu item for External Servers list view (Odoo 17+).
 * Opens the tools wizard with Import/Export operations.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { addTools } from "@pns_base/js/pns_tools";

addTools("ext_server_tools", { model: "ai.api.server", action: "pns_ai_mcp.action_external_server_tools_wizard" });
