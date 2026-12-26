/**
 * Tools button (drawn by pns_base) for the URL whitelist list (Odoo 14-15).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.whitelist_tree', function (require) {
    "use strict";

    var tools = require('pns_base.tools');
    var _t = require('web.core')._t;

    tools.add('pns_ai_mcp.whitelist_tree', {
        model: 'ai.url.whitelist',
        action: 'pns_ai_mcp.action_whitelist_tools_wizard',
        title: function () { return _t("Whitelist Tools"); },
    });
});
