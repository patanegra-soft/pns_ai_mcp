# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A supervised step asked through MCP shows in ai.log as a red row."""
from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]


def _read(*parts):
    return _ROOT.joinpath(*parts).read_text(encoding='utf-8')


def test_mcp_door_logs_tools_that_are_not_read_only():
    main = _read('common', 'controllers', 'main.py')
    body = main.split('def _mcp_tools_call', 1)[1].split('\n    def ', 1)[0]
    assert "annotations.get('readOnlyHint') is False" in body
    assert "operation_type='write'" in body
    assert 'summarize_safe_plan_request(result_str)' in body


def test_safe_plan_request_says_it_is_not_read_only():
    safe_plan = _read('common', 'controllers', 'safe_plan.py')
    block = safe_plan.split("name='safe_plan_request'", 1)[1].split('def tool_', 1)[0]
    assert "'readOnlyHint': False" in block


def test_supervised_row_is_never_painted_as_mcp_client():
    for stack in ('owl1', 'owl2', 'owl3'):
        view = _read('stacks', stack, 'pns_ai_mcp', 'views', 'ai_log_views.xml')
        for attr in ('decoration-warning', 'decoration-it'):
            for value in re.findall(r'%s="([^"]*)"' % attr, view):
                if 'external' in value:
                    assert "access_mode != 'write'" in value, (stack, attr, value)


def test_mcp_door_logs_every_tool_that_does_not_log_itself():
    main = _read('common', 'controllers', 'main.py')
    body = main.split('def _mcp_tools_call', 1)[1].split('\n    def ', 1)[0]
    assert "not tool_metadata.get('logs_itself')" in body
    relax = _read('common', 'controllers', 'tools_relaxaicode.py')
    assert 'logs_itself=True' in relax
    for name in ('safe_plan.py', 'tools_context.py'):
        assert 'logs_itself' not in _read('common', 'controllers', name), name


def test_status_summary_names_the_request():
    import importlib.util
    import json
    spec = importlib.util.spec_from_file_location(
        'mcp_tool_payload', _ROOT / 'common' / 'utils' / 'mcp_tool_payload.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    wrapped = {'content': [{'type': 'text', 'text': json.dumps(
        {'status': 'executed', 'verification_id': 'CREA00000001'})}]}
    assert mod.summarize_tool_result(json.dumps(wrapped)) == 'Status: executed [CREA00000001]'
    failed = {'content': [{'type': 'text', 'text': json.dumps(
        {'success': False, 'error': 'not found'})}]}
    assert mod.summarize_tool_result(json.dumps(failed)) == 'Failed: not found'


def test_discovery_asked_by_an_mcp_client_paints_as_discovery():
    log = _read('common', 'models', 'ai_log.py')
    body = log.split('def _compute_flow', 1)[1].split('\n    def ', 1)[0]
    first = body.index("ep == 'domain_index'")
    assert first < body.index("else 'external'")
    assert "rec.flow = 'protocol' if is_protocol(prim, ep)" in body
    assert '_align_mcp_discovery_flow()' in log


def test_connecting_is_hidden_until_somebody_wants_it():
    for stack in ('owl1', 'owl2', 'owl3'):
        view = _read('stacks', stack, 'pns_ai_mcp', 'views', 'ai_log_views.xml')
        assert view.count("'search_default_without_protocol': 1") == 2, stack
        # One group: with both on, the list shows everything.
        group = view.split('name="without_protocol"', 1)[1].split('<separator/>', 1)[0]
        assert 'name="protocol"' in group, stack


def test_a_partial_read_never_claims_an_absence():
    prompt = _read('common', 'ai', 'contexts', 'core', 'system_prompt.xml')
    assert 'finding nothing there proves nothing' in prompt
    assert 'do not find it with this user' in prompt


def test_a_tool_has_one_name_whoever_calls_it():
    log = _read('common', 'models', 'ai_log.py')
    assert '_humanize_endpoint' not in log
    assert "'plan status'" not in log
    assert '_align_tool_flow_label()' in log


def test_one_word_for_a_supervised_operation_on_screen():
    """Settings, help texts and the Spanish catalogue say supervised operation."""
    old = re.compile(r'Safe Plan|safe[- ]plans?\b|plan seguro|Caja B|Box B', re.I)
    for stack in ('owl1', 'owl2', 'owl3'):
        po = _read('stacks', stack, 'pns_ai_mcp', 'i18n', 'es.po')
        assert not old.search(po), (stack, old.search(po).group(0))
        views = _ROOT / 'stacks' / stack / 'pns_ai_mcp' / 'views'
        for view in views.glob('*.xml'):
            text = re.sub(r'<!--.*?-->', '', view.read_text(encoding='utf-8'), flags=re.S)
            assert not old.search(text), (stack, view.name)


def test_supervised_operation_tools_join_the_question_turn():
    main = _read('common', 'controllers', 'main.py')
    body = main.split('def _mcp_tools_call', 1)[1].split('\n    def ', 1)[0]
    assert "join_turn(self, arguments.get('odoo_question_turn'), None)" in body
    assert 'result = with_turn(self, result)' in body
    safe_plan = _read('common', 'controllers', 'safe_plan.py')
    assert safe_plan.count("'odoo_question_turn': {") == 2
