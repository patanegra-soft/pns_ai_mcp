# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Each call keeps its cost; the closing row says the total and does not add it."""
from __future__ import annotations

import re

from _load_addon import addon_file, engine_source, load_module

_SPEND = load_module('turn_spend', 'utils', 'turn_spend.py')

_LOG = addon_file('models', 'ai_log.py').read_text(encoding='utf-8')
_PROVIDER = addon_file('models', 'ai_provider.py').read_text(encoding='utf-8')

# One turn of two rounds, as the engine writes it.
TURN = [
    {'endpoint': 'llm_orchestration', 'provider': 7, 'cost_usd': 0.0},
    {'endpoint': 'llm_response', 'provider': 7, 'cost_usd': 1.0},
    {'endpoint': 'llm_orchestration', 'provider': 7, 'cost_usd': 0.0},
    {'endpoint': 'llm_response', 'provider': 7, 'cost_usd': 2.0},
    {'endpoint': 'orchestration_summary', 'provider': None, 'cost_usd': 0.0},
]


def _body(source, name):
    return source.split('def %s(' % name, 1)[1].split('\n    def ', 1)[0]


def test_cap_and_usage_wizard_count_the_rounds_only():
    month = _body(_PROVIDER, 'month_usage')
    assert "('provider_id', '=', self.id)" in month
    assert sum(r['cost_usd'] for r in TURN if r['provider'] == 7) == 3.0
    wizard = addon_file('wizard', 'ai_provider_usage_wizard.py').read_text(encoding='utf-8')
    assert 'provider.month_usage()' in wizard
    assert 'read_group' not in wizard and 'search(' not in wizard


def test_the_total_of_a_turn_with_rounds_names_no_provider():
    close = engine_source().split("# History: turn close (audit)", 1)[1]
    call = close.split('self._mcp_log(', 1)[1].split('\n        )\n', 1)[0]
    assert "tool_name='orchestration_summary'" in call
    assert 'provider' not in call


def test_the_list_banner_counts_a_closed_turn_once():
    body = _body(_LOG, 'get_user_usage_summary')
    assert 'read_sums(self, base' in body and "('turn', 'not in', closed)" in body
    assert sum(r['cost_usd'] for r in TURN) == 3.0


def test_the_close_keeps_only_what_no_round_has():
    total = {'prompt_tokens': 30, 'completion_tokens': 6, 'total_tokens': 36, 'cost_usd': 3.25}
    rounds = {'prompt_tokens': 20, 'completion_tokens': 5, 'total_tokens': 25, 'cost_usd': 3.0}
    own = _SPEND.own_spend(total, rounds)
    assert own == {'prompt_tokens': 10, 'completion_tokens': 1, 'total_tokens': 11, 'cost_usd': 0.25}
    # The turn also has a decision of its own, which is no round.
    spent = dict(rounds, cost_usd=3.5, total_tokens=27)
    whole = _SPEND.turn_total(own, spent)
    assert whole['cost_usd'] == 3.75 and whole['total_tokens'] == 38


def test_a_turn_of_rounds_only_leaves_the_close_at_zero():
    spent = {'prompt_tokens': 9, 'completion_tokens': 1, 'total_tokens': 10, 'cost_usd': 0.1 + 0.2}
    assert not any(_SPEND.own_spend(dict(spent, cost_usd=0.3), spent).values())
    assert not any(_SPEND.own_spend({'cost_usd': None}, spent).values())


def test_the_result_ends_with_the_total():
    text = _SPEND.with_total('Turn completed · 2 LLM round(s)', '10 tokens · 0.30 USD')
    assert text == 'Turn completed · 2 LLM round(s) · turn total 10 tokens · 0.30 USD'
    assert _SPEND.with_total('Turn completed', '') == 'Turn completed'


def test_the_subtotal_of_a_turn_is_every_row_of_it():
    def row(turn, usd, state, tokens=0):
        return {'turn': turn, 'cost_usd': usd, 'cost_state': state, 'total_tokens': tokens}
    subs = _SPEND.turn_subtotals([
        row('AAAAAA', 1.0, 'known', 10), row('AAAAAA', 0.0, False),
        row('AAAAAA', 0.25, 'known', 4), row('BBBBBB', 0.0, 'unknown', 3),
        row('BBBBBB', 2.0, 'known'), row('CCCCCC', 0.0, False),
    ])
    assert {t: (s['cost_usd'], s['cost_state'], s['total_tokens']) for t, s in subs.items()} == {
        'AAAAAA': (1.25, 'known', 14), 'BBBBBB': (2.0, 'unknown', 3), 'CCCCCC': (0.0, False, 0),
    }


def test_the_list_and_the_form_show_the_subtotal():
    for stack in ('owl1', 'owl2', 'owl3'):
        path = addon_file('__init__.py').parents[2] / stack / 'pns_ai_mcp' / 'views' / 'ai_log_views.xml'
        view = path.read_text(encoding='utf-8')
        for name in ('prompt_tokens', 'completion_tokens', 'cost_usd'):
            assert view.count('name="shown_%s"' % name) >= 1
            assert 'name="%s"' % name not in view


class _Cursor:
    def __init__(self, last, taken):
        self.row, self.queries = (last, taken), []

    def execute(self, query, params=None):
        self.queries.append(query)

    def fetchone(self):
        return self.row


def test_two_calls_at_once_do_not_share_a_step():
    cr = _Cursor(4, True)
    assert _SPEND.free_step(cr, 'AB12', 4) == 5
    assert 'pg_advisory_xact_lock' in cr.queries[0]
    assert _SPEND.free_step(_Cursor(3, False), 'AB12', 4) == 4


def test_the_list_does_not_add_the_column_up():
    for stack in ('owl1', 'owl2', 'owl3'):
        path = addon_file('__init__.py').parents[2] / stack / 'pns_ai_mcp' / 'views' / 'ai_log_views.xml'
        view = path.read_text(encoding='utf-8')
        for column in re.findall(r'<field name="(?:shown_)?(?:cost_usd|prompt_tokens|completion_tokens)"[^>]*>', view):
            assert 'sum=' not in column
        assert '<pivot' not in view and '<graph' not in view
