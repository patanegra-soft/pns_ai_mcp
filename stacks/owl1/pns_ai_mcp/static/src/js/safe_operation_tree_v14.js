/**
 * Approvals (safe_operation) list (Odoo 14-15): Tools (drawn by pns_base)
 * and the reload when a plan changes.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.safe_operation_tree', function (require) {
    "use strict";

    var ListController = require('web.ListController');
    var core = require('web.core');
    var tools = require('pns_base.tools');
    var _t = core._t;

    tools.add('pns_ai_mcp.safe_operation_tree', {
        model: 'ai.safe.operation',
        action: 'pns_ai_mcp.action_safe_operation_tools_wizard',
        title: function () { return _t("Authorization Tools"); },
    });

    var SafePlanHost = {
        _bindSafePlanBus: function () {
            var busService = this.env && this.env.services && this.env.services.bus_service;
            if (busService && typeof busService.on === 'function') {
                busService.on('notification', this, this._onSafePlanBus);
                if (busService.addChannel) {
                    busService.addChannel('partner');
                }
                if (busService.startPolling) {
                    busService.startPolling();
                }
                return;
            }
            try {
                this.call('bus_service', 'on', 'notification', this, this._onSafePlanBus);
                this.call('bus_service', 'addChannel', 'partner');
                this.call('bus_service', 'startPolling');
            } catch (e) { /* no bus in this client */ }
        },
        _reloadSafePlanView: function () {
            // Same client reload as the Confirm button (_notify_reload).
            if (this.do_action) {
                this.do_action({
                    type: 'ir.actions.client',
                    tag: 'reload',
                });
                return;
            }
            this.reload();
        },
        _onSafePlanBus: function (notifications) {
            if (this.modelName !== 'ai.safe.operation' || !notifications) {
                return;
            }
            var found = false;
            notifications.forEach(function (notif) {
                var payload = Array.isArray(notif) ? notif[1] : (notif && notif.payload);
                if (typeof payload === 'string') {
                    try {
                        var parsed = payload;
                        for (var i = 0; i < 3 && typeof parsed === 'string'; i++) {
                            parsed = JSON.parse(parsed);
                        }
                        payload = parsed;
                    } catch (e) { /* leftover bus wire format */ }
                }
                if (
                    (payload && payload.type === 'pns_safe_plan')
                    || (notif && notif.type === 'pns_safe_plan')
                ) {
                    found = true;
                }
            });
            if (found) {
                this._reloadSafePlanView();
            }
        },
    };

    ListController.include(Object.assign({}, SafePlanHost, {
        start: function () {
            var def = this._super.apply(this, arguments);
            if (this.modelName === 'ai.safe.operation') {
                this._bindSafePlanBus();
            }
            return def;
        },
    }));
});
