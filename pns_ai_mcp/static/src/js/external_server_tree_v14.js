/**
 * Tools button (drawn by pns_base) for the External Servers list (Odoo 14-15).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.external_server_tree', function (require) {
    "use strict";

    var tools = require('pns_base.tools');
    var _t = require('web.core')._t;

    tools.add('pns_ai_mcp.external_server_tree', {
        model: 'ai.api.server',
        action: 'pns_ai_mcp.action_external_server_tools_wizard',
        title: function () { return _t("External Server Tools"); },
    });
});
