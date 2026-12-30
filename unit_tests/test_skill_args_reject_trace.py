# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A command turned away says why: in the log for us, on screen for the person."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from _load_addon import addon_file, load_module
from test_skill_param_failover import _Prov, _Skill, _run

sh = load_module('skill_help', 'utils', 'skill_help.py')

_MONTH = {
    'code': 'payroll', 'name': 'Payroll', 'args_policy': 'default',
    'arg_hint': '? help | <month> | 2026-07',
    'param_schema': json.dumps(
        {'mes': {'type': 'string', 'label': 'Month', 'desc': 'YYYY-MM'}},
    ),
}


@pytest.fixture(autouse=True)
def _odoo(monkeypatch):
    stub = ModuleType('odoo')
    stub._ = lambda text: text
    monkeypatch.setitem(sys.modules, 'odoo', stub)


def _reject(provs, monkeypatch, args='del mes pasado', schema=None):
    monkeypatch.setattr(_Skill, 'param_schema', schema or _MONTH['param_schema'])
    out, calls, host = _run(None, provs, args=args)
    assert out['_skill_args_reject'] is True
    return out['_skill_args_trace'], calls, host


def test_rejected_without_calling_the_parser(monkeypatch):
    trace, calls, host = _reject([], monkeypatch)
    assert calls == []
    assert trace['parser_called'] is False and trace['why_not'] == 'no_provider'
    assert trace['leftover'] == 'del mes pasado'
    assert 'Parser not called: no_provider' in sh.skill_reject_summary('payroll', trace)
    said = host._skill_reject_reason(_MONTH, 'del mes pasado', trace)
    assert 'del mes pasado' in said and '`/payroll 2026-07`' in said


def test_rejected_after_the_parser_copied_the_words(monkeypatch):
    trace, calls, host = _reject(
        [_Prov(1, 'Small', '{"mes": "mes pasado"}', needs=('parser',))], monkeypatch,
    )
    assert calls == ['Small'] and trace['tried'] == ['Small']
    assert trace['parser_called'] is True and 'why_not' not in trace
    assert trace['provider'] == 'Small'
    assert trace['ai_raw'] == '{"mes": "mes pasado"}'
    assert trace['refused'] == [{'param': 'mes', 'value': 'mes pasado'}]
    assert "refused mes='mes pasado'" in sh.skill_reject_summary('payroll', trace)
    said = host._skill_reject_reason(_MONTH, 'del mes pasado', trace)
    assert 'Month' in said and 'del mes pasado' in said


def test_rejected_because_no_reply_was_usable(monkeypatch):
    trace, _calls, host = _reject(
        [_Prov(1, 'Small', 'sorry', needs=('parser',))], monkeypatch,
    )
    assert trace['parser_called'] is True and trace['provider'] == ''
    assert trace['tried'] == ['Small (unreadable: sorry)']
    assert 'No AI could read' in host._skill_reject_reason(_MONTH, 'x', trace)


def test_junk_is_turned_away_and_not_guessed(monkeypatch):
    trace, _calls, host = _reject(
        [_Prov(1, 'Small', '{"_reject": true}', needs=('parser',))], monkeypatch,
        args='asdf qwer',
    )
    assert trace['refused'] == [] and trace['provider'] == 'Small'
    assert 'I did not understand “asdf qwer”' in host._skill_reject_reason(
        _MONTH, 'asdf qwer', trace,
    )


def test_a_count_that_is_not_a_number_is_named(monkeypatch):
    schema = json.dumps({'top': {'type': 'integer', 'desc': 'How many.'}})
    trace, _calls, _host = _reject(
        [_Prov(1, 'Small', '{"top": "many"}', needs=('parser',))], monkeypatch,
        args='muchos', schema=schema,
    )
    assert trace['refused'] == [{'param': 'top', 'value': 'many'}]


def test_the_example_can_be_typed_as_it_is():
    assert sh.valid_example(_MONTH) == '/payroll 2026-07'
    assert sh.valid_example({'code': 'a', 'arg_hint': '[x]', 'args_policy': 'ask'}) == ''
    assert sh.valid_example({'code': 'a', 'args_policy': 'none'}) == '/a'
    assert sh.valid_example({'code': 'a', 'arg_hint': 'months=6 · year=2025'}) == '/a months=6'
    assert sh.valid_example(
        {'code': 'a', 'arg_hint': 'customer name, VAT or email', 'args_policy': 'ask'},
    ) == ''


def test_the_card_speaks_the_language_of_the_person():
    source = addon_file('utils', 'engine_skills.py').read_text(encoding='utf-8')
    assert source.count('lang=self._resolve_user_locale(),') == 2
    card = addon_file('utils', 'skill_help.py').read_text(encoding='utf-8')
    assert "context = {'lang': lang or 'en_US'}" in card
    # Odoo reads the Python catalogue only from entries marked as such.
    for stack in sorted((Path(__file__).resolve().parents[1] / 'stacks').glob('owl*')):
        rows = (stack / 'pns_ai_mcp' / 'i18n' / 'es.po').read_text(encoding='utf-8').split('\n\n')
        for text in (
            'Those arguments do not match this command.', 'Parameters', 'Examples',
            'Owner', 'Common', 'Default', 'Required',
        ):
            mine = [r for r in rows if '\nmsgid "%s"\n' % text in r]
            # Odoo 14 and 15 have no such mark.
            flag = '' if stack.name == 'owl1' else '#. odoo-python'
            assert any(flag in r and 'utils/skill_help.py' in r for r in mine), (
                stack.name, text)


def test_the_log_row_carries_the_trace():
    source = addon_file('utils', 'engine_slash.py').read_text(encoding='utf-8')
    row = source.split("_trace = norm_params.get('_skill_args_trace')", 1)[1]
    row = row.split('_emit_slash_help', 1)[0]
    assert "tool_name='skill_args_reject'" in row
    assert '_trace, skill=slash, arguments=args' in row
