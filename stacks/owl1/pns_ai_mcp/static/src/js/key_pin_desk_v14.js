/**
 * Key list for the temporary PIN (Odoo 14-15): the paste box. The list goes
 * to Odoo; nothing stays in the browser. The chip on AI Users is in
 * mcp_user_tree_v14.js.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.key_pin_desk', function (require) {
    "use strict";

    var core = require('web.core');
    var rpc = require('web.rpc');
    var session = require('web.session');
    var _t = core._t;

    var MODEL = 'ai.mcp.user';

    function call(method, args) {
        return rpc.query({model: MODEL, method: method, args: args || []});
    }

    function tellList() {
        core.bus.trigger('pns_key_pin_changed');
    }

    function ensureStyle() {
        if (document.getElementById('pns-key-pin-style')) {
            return;
        }
        var style = document.createElement('style');
        style.id = 'pns-key-pin-style';
        style.textContent = [
            '#pns-key-pin-layer{position:fixed;top:0;right:0;bottom:0;left:0;background:rgba(0,0,0,.35);',
            'z-index:2000;display:flex;align-items:center;justify-content:center}',
            '#pns-key-pin-card{background:#fff;color:#1f1f1f;width:640px;max-width:92vw;',
            'padding:16px;border-radius:8px;box-shadow:0 8px 28px rgba(0,0,0,.2)}',
            '#pns-key-pin-card textarea{width:100%;min-height:220px;font-family:monospace}',
            '#pns-key-pin-card .o_key_pin_row{display:flex;justify-content:flex-end;margin-top:12px}',
            '#pns-key-pin-card .o_key_pin_row .btn{margin-left:8px}',
        ].join('');
        document.head.appendChild(style);
    }

    function openLayer() {
        ensureStyle();
        var old = document.getElementById('pns-key-pin-layer');
        if (old) {
            old.remove();
        }
        var layer = document.createElement('div');
        layer.id = 'pns-key-pin-layer';
        layer.innerHTML = [
            '<div id="pns-key-pin-card" role="dialog">',
            '<h3></h3><p></p><textarea></textarea><p class="o_key_pin_said text-muted"></p>',
            '<div class="o_key_pin_row"><button type="button" class="btn btn-secondary" data-act="clear"></button>',
            '<button type="button" class="btn btn-secondary" data-act="close"></button>',
            '<button type="button" class="btn btn-primary" data-act="keep"></button></div>',
            '</div>',
        ].join('');
        var area = layer.querySelector('textarea');
        var said = layer.querySelector('.o_key_pin_said');
        layer.querySelector('h3').textContent = _t('Key list');
        layer.querySelector('p').textContent = _t(
            'One row per person: email, API key, name. The name is ignored. Each person whose key is right gets a PIN on AI Users; a PIN already sent stays while the key is the same. The list lasts the days set in Settings.'
        );
        area.placeholder = 'juan@example.com, the-api-key, Juan';
        layer.querySelector('[data-act=clear]').textContent = _t('Clear all PINs');
        layer.querySelector('[data-act=close]').textContent = _t('Close');
        layer.querySelector('[data-act=keep]').textContent = _t('Use this list');
        function shut() {
            layer.remove();
        }
        layer.querySelector('[data-act=close]').addEventListener('click', shut);
        layer.addEventListener('click', function (ev) {
            if (ev.target === layer) {
                shut();
            }
        });
        layer.querySelector('[data-act=clear]').addEventListener('click', function () {
            call('clear_key_list').then(function () {
                shut();
                tellList();
            });
        });
        layer.querySelector('[data-act=keep]').addEventListener('click', function () {
            call('load_key_list', [area.value]).then(function (got) {
                tellList();
                call('key_list_text').then(function (list) {
                    area.value = list;
                });
                var text = _t('People with a PIN: %s').replace('%s', got.made);
                if (got.left_out && got.left_out.length) {
                    text += '. ' + _t('Left out (no such user, or the key is not theirs):') + ' '
                        + got.left_out.join(', ');
                }
                said.textContent = text;
            });
        });
        document.body.appendChild(layer);
        area.focus();
        call('key_list_text').then(function (text) {
            if (!area.value) {
                area.value = text;
            }
        });
    }

    function copyStyle() {
        if (document.getElementById('pns-key-pin-copy-style')) {
            return;
        }
        var style = document.createElement('style');
        style.id = 'pns-key-pin-copy-style';
        style.textContent = [
            'td.o_mcp_copy_cell:not(:empty){cursor:copy}',
            'td.o_mcp_copy_cell:not(:empty)::before{font-family:FontAwesome;content:"\\f0c5";',
            'margin-inline-end:6px;opacity:.6}',
            'td.o_mcp_copy_cell.o_mcp_copied::before{content:"\\f00c";opacity:1}',
        ].join('');
        document.head.appendChild(style);
    }

    function copyCell(cell) {
        var text = (cell.textContent || '').trim();
        if (!text) {
            return false;
        }
        var done = function () {
            cell.classList.add('o_mcp_copied');
            cell.addEventListener('mouseleave', function () {
                cell.classList.remove('o_mcp_copied');
            }, {once: true});
        };
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(text).then(done);
        } else {
            var box = document.createElement('textarea');
            box.value = text;
            document.body.appendChild(box);
            box.select();
            document.execCommand('copy');
            box.remove();
            done();
        }
        return true;
    }

    var enabled = !!session.pns_is_ai_admin;
    if (enabled) {
        copyStyle();
        document.addEventListener('click', function (ev) {
            var node = ev.target;
            while (node && node !== document) {
                if (node.classList && node.classList.contains('o_mcp_key_pin_open')) {
                    openLayer();
                    return;
                }
                if (node.classList && node.classList.contains('o_mcp_copy_cell')) {
                    if (copyCell(node)) {
                        ev.stopPropagation();
                        ev.preventDefault();
                    }
                    return;
                }
                node = node.parentNode;
            }
        }, true);
    }

    return {openLayer: openLayer, call: call, enabled: enabled};
});
