/**
 * Tools button (drawn by pns_base) for the Provider roles list (Odoo 14-15).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.ai_provider_role_tree', function (require) {
    "use strict";

    var tools = require('pns_base.tools');
    var _t = require('web.core')._t;

    tools.add('pns_ai_mcp.ai_provider_role_tree', {
        model: 'ai.provider.role',
        action: 'pns_ai_mcp.action_provider_role_tools_wizard',
        title: function () { return _t("Provider Roles Tools"); },
    });
});
