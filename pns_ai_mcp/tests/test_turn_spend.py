# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The rows of a turn add up to what the turn cost, in the real database."""
from odoo.tests import tagged, TransactionCase

from ..utils.compat import read_sums
from ..utils.turn_spend import TOTAL_MARK, free_step


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestTurnSpend(TransactionCase):

    def _row(self, step, endpoint, cost=0.0, tokens=0, **vals):
        return self.env['ai.log'].sudo().create(dict({
            'user_id': self.env.uid, 'turn': 'TSPEND01', 'turn_step': step,
            'endpoint': endpoint, 'access_mode': 'read', 'primitive': 'llm',
            'origin': 'internal', 'cost_usd': cost, 'total_tokens': tokens,
            'prompt_tokens': tokens,
        }, **vals))

    def _sum(self):
        sums = read_sums(
            self.env['ai.log'].sudo(), [('turn', '=', 'TSPEND01')],
            ['cost_usd', 'total_tokens'],
        )
        return round(sums['cost_usd'], 6), sums['total_tokens']

    def _flush(self):
        flush = getattr(self.env, 'flush_all', None)
        flush() if flush else self.env['base'].flush()

    def _forget(self):
        forget = getattr(self.env, 'invalidate_all', None)
        forget() if forget else self.env.cache.invalidate()

    def test_the_close_does_not_add_the_rounds_again(self):
        self._row(1, 'domain_index', 0.5, 5)
        self._row(2, 'llm_response', 1.0, 10)
        self._row(3, 'llm_response', 2.0, 20)
        vals = self.env['ai.log']._turn_close_vals('TSPEND01', {
            'prompt_tokens': 34, 'completion_tokens': 0,
            'total_tokens': 34, 'cost_usd': 3.25,
        }, 'Turn completed', 'known')
        self.assertAlmostEqual(vals['cost_usd'], 0.25, 6)
        self.assertEqual(vals['total_tokens'], 4)
        self.assertTrue(vals['result_summary'].startswith('Turn completed' + TOTAL_MARK))
        self._row(4, 'orchestration_summary', **vals)
        self.assertEqual(self._sum(), (3.75, 39))

    def test_the_close_shows_the_total_and_keeps_its_own(self):
        from ..utils.usage_display import format_cost_label
        step = self._row(1, 'llm_response', 1.0, 10, cost_state='known')
        self._row(2, 'llm_response', 2.0, 20, cost_state='known')
        close = self._row(3, 'orchestration_summary')
        self._flush()
        self._forget()
        label = format_cost_label(self.env, 3.0)['label']
        self.assertEqual(close.cost_display, 'Σ ' + label)
        self.assertEqual(close.cost_usd, 0)
        self.assertEqual((close.shown_cost_usd, close.shown_total_tokens), (3.0, 30))
        self.assertEqual(step.cost_display, format_cost_label(self.env, 1.0)['label'])
        self.assertEqual((step.shown_cost_usd, step.shown_total_tokens), (1.0, 10))

    def test_the_sum_counts_a_turn_once_whatever_the_filter(self):
        self._row(1, 'llm_response', 1.0, 10)
        self._row(2, 'llm_response', 2.0, 20)
        self._row(3, 'orchestration_summary', 0.25, 4)
        self._row(1, 'llm_response', 5.0, 50, turn='TSPEND02')
        self._row(0, 'llm_response', 7.0, 70, turn=False)
        self._flush()
        ours = [('id', 'in', self.env['ai.log'].sudo().search(
            [], order='id desc', limit=5).ids)]

        def spent(*more):
            got = self.env['ai.log'].sudo().get_user_usage_summary(ours + list(more))
            return round(got['cost_usd'], 6), got['total_tokens']

        self.assertEqual(spent(), (15.25, 154))
        self.assertEqual(spent(('endpoint', '=', 'orchestration_summary')), (3.25, 34))
        self.assertEqual(spent(('endpoint', '=', 'llm_response')), (15.0, 150))
        self.assertEqual(spent(('turn', '=', 'TSPEND01'), ('turn_step', '=', 1)), (1.0, 10))

    def test_rows_of_before_are_put_right_once(self):
        self._row(1, 'llm_response', 1.0, 10)
        self._row(2, 'llm_response', 2.0, 20)
        close = self._row(
            3, 'orchestration_summary', 3.25, 34, cost_state='known',
            result_summary='Turn completed',
        )
        self.assertEqual(self._sum(), (6.25, 64))
        for _again in range(2):
            self._flush()
            self.env['ai.log']._align_turn_close_spend()
            self._forget()
            self.assertEqual(self._sum(), (3.25, 34))
            self.assertAlmostEqual(close.cost_usd, 0.25, 6)
            self.assertEqual(
                close.result_summary,
                'Turn completed' + TOTAL_MARK + '34 tokens · 3.2500 USD',
            )

    def test_a_client_connecting_is_in_no_turn(self):
        hello = self._row(1, 'tools/list', primitive='system', origin='mcp_client')
        found = self._row(1, 'domain_index', primitive='system', origin='mcp_client')
        asked = self._row(2, 'relaxaicode', primitive='tool', origin='mcp_client')
        self._flush()
        self.env['ai.log']._align_connection_rows()
        self._forget()
        self.assertFalse(hello.turn)
        self.assertEqual(hello.flow, 'protocol')
        self.assertNotEqual(asked.flow, 'protocol')
        self.assertEqual(asked.turn, 'TSPEND01')
        self.assertEqual(found.turn, 'TSPEND01')
        self.assertEqual(found.flow, 'domain_index')

    def test_a_step_already_written_is_not_repeated(self):
        self._row(1, 'relaxaicode')
        self._row(2, 'relaxaicode')
        self._flush()
        self.assertEqual(free_step(self.env.cr, 'TSPEND01', 2), 3)
        self.assertEqual(free_step(self.env.cr, 'TSPEND01', 3), 3)
