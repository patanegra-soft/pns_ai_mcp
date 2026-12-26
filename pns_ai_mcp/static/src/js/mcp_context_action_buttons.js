/** @odoo-module **/
/**
 * Tools cog-menu item for the Contexts list (Odoo 17+).
 * Opens the Python/XML contexts tools wizard.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { addTools } from "@pns_base/js/pns_tools";

addTools("mcp_context_tools", { model: "ai.context", action: "pns_ai_mcp.action_mcp_context_tools_wizard" });
