/**
 * Tools button and the key list chip for AI Users (Odoo 14-15).
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.mcp_user_tree', function (require) {
    "use strict";

    var ListController = require('web.ListController');
    var core = require('web.core');
    var desk = require('pns_ai_mcp.key_pin_desk');
    var _t = core._t;

    function paintChip(controller) {
        if (!desk.enabled || !controller.$buttons || !controller.$buttons.length) {
            return;
        }
        desk.call('key_list_state').then(function (state) {
            controller.$buttons.find('.o_mcp_key_pin_chip').remove();
            var $chip = $('<button>', {
                type: 'button',
                class: 'btn o_mcp_btn_sm o_mcp_key_pin_chip o_mcp_key_pin_open',
                title: _t('Key list'),
                style: 'margin-left: 4px; border-radius: 12px; ' + (state.live
                    ? 'background: #e3f0fb; color: #1d5f99; border: 1px solid #b6d4f0;'
                    : 'background: #eceff1; color: #5f6b73; border: 1px solid #d5dade;'),
            });
            $chip.append($('<i>', {class: 'fa fa-key', style: 'margin-right: 4px;'}));
            $chip.append(document.createTextNode(state.live
                ? _t('PINs: %s days left').replace('%s', state.days)
                : _t('PINs: none')));
            controller.$buttons.append($chip);
        });
    }

    ListController.include({
        start: function () {
            if (this.modelName === 'ai.mcp.user') {
                core.bus.on('pns_key_pin_changed', this, this._pnsKeyListChanged);
            }
            return this._super.apply(this, arguments);
        },
        destroy: function () {
            core.bus.off('pns_key_pin_changed', this, this._pnsKeyListChanged);
            return this._super.apply(this, arguments);
        },
        _pnsKeyListChanged: function () {
            var self = this;
            this.reload().then(function () {
                paintChip(self);
            });
        },
        renderButtons: function () {
            this._super.apply(this, arguments);

            if (this.modelName !== 'ai.mcp.user') {
                return;
            }

            if (!this.$buttons || typeof this.$buttons !== 'object' || !this.$buttons.length) {
                return;
            }

            const self = this;

            if (!this.$buttons.find('.o_mcp_btn_tools').length) {
                const $toolsBtn = $('<button>', {
                    type: 'button',
                    class: 'btn btn-secondary o_mcp_btn_sm o_mcp_btn_tools',
                    html: "<i class='fa fa-cog'></i> " + _t("Tools"),
                    title: _t("User Tools"),
                    style: 'margin-left: 4px;',
                    click: function () {
                        self.do_action('pns_ai_mcp.action_user_tools_wizard');
                    },
                });
                self.$buttons.append($toolsBtn);
            }
            paintChip(self);
        },
    });

    return {};
});
