# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""What an authorization asks and what it did, for the eye of the person who approves.

Read from the stored JSON, never stored: the JSON stays the witness.
"""
import json

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.addons.pns_base.utils.compat import check_access

from ..utils import safe_operation_view as view


class SafeOperationView(models.Model):
    _inherit = 'ai.safe.operation'

    plan_html = fields.Html(
        string='Plan at a glance',
        compute='_compute_operation_view',
        sanitize=False,
        readonly=True,
    )
    outcome_html = fields.Html(
        string='Result at a glance',
        compute='_compute_operation_view',
        sanitize=False,
        readonly=True,
    )
    steps_witness = fields.Html(
        string='Request (JSON)',
        compute='_compute_operation_view',
        sanitize=False,
        readonly=True,
    )
    result_witness = fields.Html(
        string='Result (JSON)',
        compute='_compute_operation_view',
        sanitize=False,
        readonly=True,
    )
    steps_html = fields.Html(
        string='Step by step',
        compute='_compute_steps_html',
        sanitize=False,
        readonly=True,
    )
    plan_summary = fields.Char(
        string='Plan summary',
        compute='_compute_operation_view',
    )
    request_title = fields.Char(
        string='Request title',
        compute='_compute_request_title',
    )

    @api.depends('operation_data')
    def _compute_request_title(self):
        for rec in self:
            data = rec.get_operation_data()
            rec.request_title = (data.get('title') if isinstance(data, dict) else '') or ''

    def action_review(self):
        """Confirm opens the request first: what is asked is read before it is approved."""
        self.ensure_one()
        check_access(self, 'read')
        if self.status == 'pending' and self._can_resolve():
            # A high-danger request waits from here before Confirm runs.
            self.sudo().write({'review_opened_at': fields.Datetime.now()})
        view = self.env.ref('pns_ai_mcp.view_ai_safe_operation_review_form')
        return {
            'type': 'ir.actions.act_window',
            'name': _('Review and confirm'),
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(view.id, 'form')],
            'target': 'new',
            'context': {'dialog_size': 'large'},
        }

    @api.depends('changes_info', 'result_info', 'operation_data')
    def _compute_operation_view(self):
        words = {
            'operation': _('Operation'),
            'target': _('Target'),
            'records': _('Records'),
            'outcome': _('Outcome'),
            'applied': _('Applied'),
            'failed': _('Failed'),
            'trash': _('Moved to the trash'),
            'deleted': _('Deleted for good'),
            'running': _('Running…'),
            'pending': _('Still to fill in: %s'),
        }
        model_names = {}

        def model_label(model):
            if model not in model_names:
                model_names[model] = self._model_label(model)
            return model_names[model]

        for rec in self:
            rec.plan_html = Markup(view.plan_html(rec.changes_info))
            rec.plan_summary = view.plan_summary(rec.changes_info)
            steps, results = rec._steps_and_results()
            if steps and isinstance(results, list):
                # Each result already sits under its step in Step by step.
                rec.outcome_html = False
            else:
                rec.outcome_html = Markup(view.result_html(
                    rec.result_info, words, rec._step_label, model_label,
                    rec._record_refs,
                )) or False
            rec.steps_witness = Markup(view.witness_html(
                steps if steps is not None else rec.operation_data
            ))
            rec.result_witness = Markup(view.witness_html(rec.result_info))

    def _steps_and_results(self):
        """``(plan_steps, results)`` as stored; ``None`` where there is nothing to read."""
        self.ensure_one()
        data = self.get_operation_data()
        steps = data.get('plan_steps') if isinstance(data, dict) else None
        if not isinstance(steps, list):
            steps = None
        try:
            results = json.loads(self.result_info) if self.result_info else None
        except (TypeError, ValueError):
            results = None
        return steps, results

    @api.depends('operation_data', 'result_info')
    def _compute_steps_html(self):
        words = {
            'operation': _('Operation'),
            'target': _('Target'),
            'records': _('Records'),
            'values': _('Values'),
            'more': _('and %s more steps'),
            'applied': _('Applied'),
            'failed': _('Failed'),
            'trash': _('Moved to the trash'),
            'deleted': _('Deleted for good'),
            'pending': _('Still to fill in: %s'),
            'journal': _('Applied changes'),
        }
        for rec in self:
            steps, results = rec._steps_and_results()
            rows = rec._plan_step_rows(steps) if steps else []
            # The server keeps one result per step, in the order of the steps.
            if isinstance(results, list):
                runs = [row for row in rows if 'more' not in row]
                for row, result in zip(runs, results):
                    if isinstance(result, dict):
                        row['result'] = result
                        if result.get('op') == 'unlink':
                            row['journal'] = rec._journal_href(result)
            rec.steps_html = (
                Markup(view.steps_html(rows, words, rec._record_refs)) if rows else False
            )

    def _plan_step_rows(self, steps):
        """One row per step, in the words the confirmation card uses for a small group."""
        from ..controllers.safe_plan_describe import (
            _DETAIL_IDS_MAX, _names_for, _step_targets, _value_lines,
        )
        from ..controllers.safe_plan_validate import _OP_DANGER, _canonical_op
        env = self.env
        Journal = env['ai.change.journal'] if 'ai.change.journal' in env else None

        def linked(model, ids):
            names = {rid: _names_for(env, model, [rid]) for rid in ids}
            return [(text, href) for _rid, text, href in self._record_refs(model, ids, names, True)]

        rows = []
        for step in steps[:view.STEPS_MAX]:
            if not isinstance(step, dict):
                continue
            op = _canonical_op(step.get('op'))
            model = step.get('model') or ''
            row = {'op': op, 'action_code': step.get('action_code')}
            if op == 'unlink' and Journal is not None and model:
                row['quarantine'] = Journal.model_can_archive(model)
            records = []
            values = None
            if op == 'create':
                values = step.get('values')
            elif op == 'copy':
                source = step.get('id')
                if isinstance(source, int):
                    records = [
                        (_('from «%s»') % text, href) for text, href in linked(model, [source])
                    ]
                else:
                    records = [(_('from «%s»') % source, None)]
                values = step.get('overrides')
            elif op in ('write', 'unlink'):
                ids = step.get('ids')
                few = (
                    isinstance(ids, list) and ids and len(ids) <= _DETAIL_IDS_MAX
                    and all(isinstance(i, int) for i in ids)
                )
                if few:
                    records = linked(model, ids)
                else:
                    records = [(_step_targets(env, model, step), None)]
                if op == 'write':
                    values = step.get('values')
            elif op == 'field_required':
                records = [(step.get('field') or '', None)]
            elif op == 'api_call':
                values = step.get('arguments')
            elif op == 'action':
                values = step.get('args')
            if model:
                target = self._model_label(model)
            elif op == 'fetch_url':
                target = step.get('url') or ''
            elif op == 'api_call':
                target = '%s → %s' % (step.get('server') or '?', step.get('tool') or '?')
            else:
                target = step.get('action_code') or ''
            rows.append({
                'tone': _OP_DANGER.get(op, 'medium'),
                'operation': self._step_label(row),
                'target': target,
                'records': records,
                'values': _value_lines(env, model, values, whole=True),
            })
        rest = len(steps) - view.STEPS_MAX
        if rest > 0:
            rows.append({'more': rest})
        return rows

    def _journal_href(self, result):
        """The Applied changes row of a delete: the record as it was, and its restore."""
        if 'ai.change.journal' not in self.env:
            return None
        ids = ','.join(str(i) for i in result.get('ids') or [] if i is not None)
        try:
            row = self.env['ai.change.journal'].search([
                ('safe_operation_id', '=', self.id),
                ('op', '=', 'unlink'),
                ('model_name', '=', result.get('model') or False),
                ('record_ids_display', '=', ids or False),
            ], limit=1)
        except Exception:
            return None
        return '/web#id=%d&model=ai.change.journal&view_type=form' % row.id if row else None

    def _model_label(self, model):
        found = self.env['ir.model'].sudo().search([('model', '=', model)], limit=1)
        return found.name or model

    def _step_label(self, row):
        from ..controllers.safe_plan_validate import OP_LABEL, _canonical_op
        op = _canonical_op(row.get('op'))
        if op == 'unlink' and row.get('quarantine'):
            return _('Move to trash')
        if op == 'action':
            action = self.env['ai.trusted.action']._get(row.get('action_code'))
            if action:
                return _(action.label)
        if op in OP_LABEL:
            return _(OP_LABEL[op])
        return op or ''

    def _record_refs(self, model, ids, names, alive):
        """``[(id, text, href)]``: read as the person looking, a record they cannot read shows its id."""
        Model = self.env[model].with_context(active_test=False) if model in self.env else None
        out = []
        for rid in ids:
            text = names.get(rid) or ''
            href = None
            if Model is not None and alive:
                try:
                    found = Model.browse(rid).exists()
                    if found:
                        check_access(found, 'read')
                        text = text or found.display_name
                        href = '/web#id=%d&model=%s&view_type=form' % (rid, model)
                except Exception:
                    pass
            out.append((rid, text or '#%d' % rid, href))
        return out
