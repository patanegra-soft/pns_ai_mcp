/**
 * A record link inside an HTML field (a.o_ai_record_link, href /web#id=…&model=…)
 * opens as an action, so the breadcrumb keeps the page it came from.
 * Ctrl, Shift or the wheel still open it in a new tab through the href.
 *
 * SPDX-License-Identifier: Apache-2.0
 * Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
 */
odoo.define('pns_ai_mcp.record_link', function (require) {
    "use strict";

    var FormRenderer = require('web.FormRenderer');

    function recordOf(link) {
        var hash = (link.getAttribute('href') || '').split('#')[1] || '';
        var id = 0;
        var model = '';
        hash.split('&').forEach(function (pair) {
            var bits = pair.split('=');
            if (bits[0] === 'id') {
                id = parseInt(decodeURIComponent(bits[1] || ''), 10);
            } else if (bits[0] === 'model') {
                model = decodeURIComponent(bits[1] || '');
            }
        });
        return id && model ? {id: id, model: model} : null;
    }

    FormRenderer.include({
        events: _.extend({}, FormRenderer.prototype.events, {
            'click a.o_ai_record_link': '_onAiRecordLink',
        }),

        _onAiRecordLink: function (ev) {
            if (ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) {
                return;
            }
            var record = recordOf(ev.currentTarget);
            if (!record) {
                return;
            }
            ev.preventDefault();
            ev.stopPropagation();
            this.trigger_up('do_action', {
                action: {
                    type: 'ir.actions.act_window',
                    res_model: record.model,
                    res_id: record.id,
                    views: [[false, 'form']],
                    target: 'current',
                },
            });
        },
    });
});
