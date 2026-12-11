# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""10,000 rows: what reaches the model stays under a fixed cap."""

from __future__ import annotations

import json
import sys
import unittest

from _load_addon import addon_file, load_module

sys.path.insert(0, str(addon_file('utils', 'result_page.py').parent))

hc = load_module('pns_ai_mcp_history_compact_volume', 'utils', 'history_compact.py')
tp = load_module('pns_ai_mcp_tool_payload_volume', 'utils', 'mcp_tool_payload.py')

ROWS = 10000
CAP = tp.LLM_ROWS_MAX_CHARS
HISTORY_CAP = 3 * (hc.USER_MAX_CHARS + hc.FAT_CHARS)


def _rows(n=ROWS):
    return [
        {
            'id': i,
            'name': 'ACME Ejemplo %05d S.L.' % i,
            'email': 'cliente%05d@example.com' % i,
            'city': 'Villaejemplo',
            'amount_total': round(i * 1.37, 2),
            'date': '2026-01-%02d' % (i % 28 + 1),
        }
        for i in range(1, n + 1)
    ]


def _wrapped(payload):
    return {'content': [{'type': 'text', 'text': json.dumps(payload)}]}


def _html_table(rows):
    head = ''.join('<th>%s</th>' % key for key in rows[0])
    body = ''.join(
        '<tr>%s</tr>' % ''.join('<td>%s</td>' % value for value in row.values())
        for row in rows
    )
    return (
        '<table class="o_ai_table"><caption>Invoices</caption>'
        '<thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (head, body)
    )


class TestToolPayloadVolume(unittest.TestCase):

    def setUp(self):
        self.rows = _rows()
        self.payload = {'success': True, 'data': self.rows}
        self.assertGreater(len(json.dumps(self.payload)), 20 * CAP)

    def _assert_capped(self, text):
        self.assertLessEqual(len(text), CAP)
        sent = json.loads(text)
        inner = tp.unwrap_tool_payload(sent)
        cut = inner['__rows_cut__']
        self.assertEqual(cut['total'], ROWS)
        self.assertLess(cut['sent'], ROWS)
        self.assertEqual(len(inner['data']), cut['sent'])
        self.assertEqual(inner['data'][0]['id'], 1)
        self.assertIn('previous_result', inner['rows_note'])

    def test_compose_agent_shown_table_is_a_stub(self):
        text = tp.tool_result_json_for_llm(_wrapped(self.payload), False, True)
        self.assertLess(len(text), CAP)
        self.assertNotIn('cliente09999@example.com', text)

    def test_inspect_result_is_cut_to_the_cap(self):
        text = tp.tool_result_json_for_llm(_wrapped(self.payload), False, False)
        self._assert_capped(text)

    def test_compose_model_is_cut_to_the_cap(self):
        text = tp.tool_result_json_for_llm(_wrapped(self.payload), True, True)
        self._assert_capped(text)

    def test_bare_payload_and_bare_list_are_cut(self):
        self._assert_capped(tp.tool_result_json_for_llm(self.payload, True, True))
        self._assert_capped(tp.tool_result_json_for_llm(self.rows, True, True))

    def test_grouped_sections_are_cut_together(self):
        payload = {
            'success': True,
            'groups': [
                {'title': 'A', 'data': self.rows[:5000]},
                {'title': 'B', 'data': self.rows[5000:]},
            ],
        }
        text = tp.tool_result_json_for_llm(_wrapped(payload), True, True)
        self.assertLessEqual(len(text), CAP)
        inner = tp.unwrap_tool_payload(json.loads(text))
        self.assertEqual(inner['__rows_cut__']['total'], ROWS)
        self.assertTrue(all(group['data'] for group in inner['groups']))

    def test_original_rows_stay_whole(self):
        wrapped = _wrapped(self.payload)
        tp.tool_result_json_for_llm(wrapped, True, True)
        self.assertEqual(len(tp.unwrap_tool_payload(wrapped)['data']), ROWS)
        self.assertEqual(len(self.payload['data']), ROWS)

    def test_small_result_is_untouched(self):
        payload = {'success': True, 'data': self.rows[:20]}
        self.assertIs(tp.fit_rows_for_llm(payload), payload)

    def test_error_without_rows_is_untouched(self):
        payload = {'success': False, 'error': 'x' * (CAP * 2)}
        self.assertIs(tp.fit_rows_for_llm(payload), payload)


class TestHistoryVolume(unittest.TestCase):

    def setUp(self):
        self.rows = _rows()
        self.table = _html_table(self.rows)
        self.assertGreater(len(self.table), 50 * HISTORY_CAP)

    def _chars(self, history):
        return sum(len(msg.get('content') or '') for msg in history)

    def test_history_replay_stubs_the_table(self):
        history = [
            {'role': 'system', 'content': 'x'},
            {'role': 'user', 'content': 'List the invoices'},
            {'role': 'assistant', 'content': self.table},
            {'role': 'tool', 'content': json.dumps(self.rows)},
            {'role': 'user', 'content': 'q' * (hc.USER_MAX_CHARS * 5)},
            {'role': 'assistant', 'content': 'Done.'},
        ]
        compacted = hc.compact_history_for_llm(history)
        self.assertLessEqual(self._chars(compacted), HISTORY_CAP)
        self.assertLessEqual(self._chars(hc.prompt_history(compacted)), HISTORY_CAP)
        self.assertTrue(hc.is_already_stub(compacted[1]['content']))
        self.assertNotIn('cliente09999@example.com', json.dumps(compacted))

    def test_turn_stub_with_payload(self):
        compacted = hc.append_turn_stub(
            [], 'List the invoices',
            payload={'success': True, 'data': self.rows},
            visible=self.table,
        )
        self.assertLessEqual(self._chars(compacted), HISTORY_CAP)
        self.assertTrue(hc.is_already_stub(compacted[-1]['content']))


if __name__ == '__main__':
    unittest.main()
