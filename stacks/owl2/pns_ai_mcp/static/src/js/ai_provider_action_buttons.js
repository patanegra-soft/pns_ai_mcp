/** @odoo-module **/
/**
 * Operations cogMenu item for AI Providers list view (Odoo 17+).
 * Opens the tools wizard with Import/Export operations.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { addTools } from "@pns_base/js/pns_tools";

addTools("ai_provider_tools", { model: "ai.provider", action: "pns_ai_mcp.action_provider_tools_wizard" });
