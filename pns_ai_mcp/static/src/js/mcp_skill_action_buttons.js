/** @odoo-module **/
/**
 * mcp_skill_action_buttons.js
 *
 * Registers Tools in the native cogMenu (gear) for the ai.skill
 * list view in Odoo 17+. Opens the python/XML tools wizard, mirroring the
 * Contexts tools UX (mcp_context_action_buttons.js).
 *
 * Legacy Odoo 14 version: mcp_skill_tree_v14.js (loaded via assets.xml).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
import { addTools } from "@pns_base/js/pns_tools";

addTools("mcp_skill_tools", { model: "ai.skill", action: "pns_ai_mcp.action_ai_skill_tools_wizard" });
