/** @odoo-module **/
/**
 * Operations cogMenu item for the Provider roles list view (Odoo 17+).
 * Opens the tools wizard with Import/Export operations.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
 */
import { addTools } from "@pns_base/js/pns_tools";

addTools("ai_provider_role_tools", { model: "ai.provider.role", action: "pns_ai_mcp.action_provider_role_tools_wizard" });
