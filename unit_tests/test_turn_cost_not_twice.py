# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A turn leaves its rounds and its total in the log. Nobody adds up both."""
from __future__ import annotations

import ast
import re

from _load_addon import addon_file, engine_source

_LOG = addon_file('models', 'ai_log.py').read_text(encoding='utf-8')
_PROVIDER = addon_file('models', 'ai_provider.py').read_text(encoding='utf-8')

# One turn of two rounds, as the engine writes it.
TURN = [
    {'endpoint': 'llm_orchestration', 'provider': 7, 'cost_usd': 0.0},
    {'endpoint': 'llm_response', 'provider': 7, 'cost_usd': 1.0},
    {'endpoint': 'llm_orchestration', 'provider': 7, 'cost_usd': 0.0},
    {'endpoint': 'llm_response', 'provider': 7, 'cost_usd': 2.0},
    {'endpoint': 'orchestration_summary', 'provider': None, 'cost_usd': 3.0},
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


def test_the_list_banner_counts_the_total_only():
    found = re.search(r'_USAGE_SUMMARY_EXCLUDE_ENDPOINTS = (\(.*?\n    \))', _LOG, re.S)
    excluded = ast.literal_eval(found.group(1))
    assert sum(r['cost_usd'] for r in TURN if r['endpoint'] not in excluded) == 3.0
    assert '_USAGE_SUMMARY_EXCLUDE_ENDPOINTS' in _body(_LOG, 'get_user_usage_summary')


def test_the_list_does_not_add_the_column_up():
    for stack in ('owl1', 'owl2', 'owl3'):
        path = addon_file('__init__.py').parents[2] / stack / 'pns_ai_mcp' / 'views' / 'ai_log_views.xml'
        view = path.read_text(encoding='utf-8')
        for column in re.findall(r'<field name="(?:cost_usd|prompt_tokens|completion_tokens)"[^>]*>', view):
            assert 'sum=' not in column
        assert '<pivot' not in view and '<graph' not in view
