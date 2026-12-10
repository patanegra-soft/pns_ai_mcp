# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A table restyled from the previous rows keeps the models those rows came from.

Code that only reshapes previous_result names no model, so the record rule
check would see nothing. The query that read Odoo stays the session's query,
and the rows handed back carry ``__read_from__`` with its models.
"""
from __future__ import annotations

from _load_addon import engine_source, load_module, relaxaicode_source

code_models = load_module('code_models', 'utils', 'code_models.py')
echo = load_module('response_anti_echo', 'utils', 'response_anti_echo.py')

_QUERY = "rows = env['secretary.ticket'].search([])\nresult = {'data': rows.read(['name'])}"
_RESTYLE = "result = {'data': sorted(previous_result['data'], key=lambda r: r['name'])}"


def _is_a_query(code):
    return bool(code_models.models_named(code)) or not echo.code_references_reuse_names(code)


def test_a_restyle_is_not_a_query():
    assert _is_a_query(_QUERY)
    assert not _is_a_query(_RESTYLE)
    assert _is_a_query("result = {'data': [r for r in previous_result['data']]}\n"
                       "x = env['res.partner'].search_count([])")


def test_the_engine_keeps_the_query_that_read_odoo():
    src = engine_source()
    assert 'models_named(_qc) or not code_references_reuse_names(_qc)' in src
    assert 'turn.turn_query_code = prior_query_code' in src
    assert "prior['__read_from__'] = read" in src
    assert 'self._stamp_read_from(turn, tool_args.get(\'previous_result\'))' in src


def test_the_rule_check_adds_the_models_of_the_reused_rows():
    src = relaxaicode_source()
    assert "models |= set(_reused_models(safe_context, code))" in src
    assert "prior.get('__read_from__')" in src
