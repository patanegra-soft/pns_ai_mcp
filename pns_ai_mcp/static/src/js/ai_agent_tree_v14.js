/**
 * Tools button (drawn by pns_base) for the AI Agents list (Odoo 14-15).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.ai_agent_tree', function (require) {
    "use strict";

    var tools = require('pns_base.tools');
    var _t = require('web.core')._t;

    tools.add('pns_ai_mcp.ai_agent_tree', {
        model: 'ai.agent',
        action: 'pns_ai_mcp.action_agent_tools_wizard',
        title: function () { return _t("Agent Tools"); },
    });
});
