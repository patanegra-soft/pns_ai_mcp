/**
 * Tools button for the Accreditations list (Odoo 14).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.ai_grant_tree', function (require) {
    "use strict";

    var ListController = require('web.ListController');
    var core = require('web.core');
    var _t = core._t;

    ListController.include({
        renderButtons: function () {
            this._super.apply(this, arguments);

            if (this.modelName !== 'ai.grant') {
                return;
            }

            if (!this.$buttons || typeof this.$buttons !== 'object' || !this.$buttons.length) {
                return;
            }

            var self = this;

            var $toolsBtn = $('<button>', {
                type: 'button',
                class: 'btn btn-secondary o_mcp_btn_sm',
                html: "<i class='fa fa-cog'></i> " + _t("Tools"),
                title: _t("Accreditation Tools"),
                style: 'margin-left: 4px;',
                click: function () {
                    self.do_action('pns_ai_mcp.action_grant_tools_wizard');
                },
            });

            self.$buttons.append($toolsBtn);

            var $buttons = self.$buttons;
            self._rpc({model: 'ai.grant', method: 'open_mode_state', args: []}).then(function (on) {
                var look = on
                    ? 'background: #fbe3e1; color: #a12622; border: 1px solid #f2b8b3;'
                    : 'background: #eceff1; color: #5f6b73; border: 1px solid #d5dade;';
                $buttons.append($('<button>', {
                    type: 'button',
                    class: 'btn btn-sm o_ai_grant_open_mode',
                    html: "<i class='fa " + (on ? 'fa-unlock' : 'fa-lock') + "'></i> "
                        + _.escape(on ? _t("Promiscuous mode: on") : _t("Promiscuous mode: off")),
                    title: _t("Accreditation Tools"),
                    style: 'margin-left: 8px; border-radius: 12px; ' + look,
                    click: function () {
                        self.do_action('pns_ai_mcp.action_grant_tools_wizard');
                    },
                }));
            });
        },
    });
});
