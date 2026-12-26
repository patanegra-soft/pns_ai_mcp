/**
 * Tools button (drawn by pns_base) for the Contexts list (Odoo 14-15).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.mcp_context_tree', function (require) {
    "use strict";

    var tools = require('pns_base.tools');
    var _t = require('web.core')._t;

    tools.add('pns_ai_mcp.mcp_context_tree', {
        model: 'ai.context',
        action: 'pns_ai_mcp.action_mcp_context_tools_wizard',
        title: function () { return _t("Context Tools"); },
    });
});
