# -*- coding: utf-8 -*-
"""MCP clients ask before every call of a tool that does not say it is read-only."""

import ast
import os

ROOT = os.path.join(os.path.dirname(__file__), '..', 'common', 'controllers')


def _tool_annotations(filename):
    tree = ast.parse(open(os.path.join(ROOT, filename), encoding='utf-8').read())
    out = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        for deco in node.decorator_list:
            if not (isinstance(deco, ast.Call) and getattr(deco.func, 'id', '') == 'mcp_tool'):
                continue
            kw = {k.arg: k.value for k in deco.keywords}
            name = ast.literal_eval(kw['name'])
            out[name] = ast.literal_eval(kw['annotations']) if 'annotations' in kw else None
    return out


def test_reading_tools_say_they_only_read():
    assert _tool_annotations('tools_relaxaicode.py')['relaxaicode']['readOnlyHint'] is True
    plan = _tool_annotations('safe_plan.py')
    assert plan['safe_plan_status']['readOnlyHint'] is True


def test_the_plan_tool_does_not_claim_to_only_read():
    plan = _tool_annotations('safe_plan.py')['safe_plan_request']
    assert plan['readOnlyHint'] is False
    assert plan['destructiveHint'] is False


def test_relaxaicode_refuses_writing_code_before_it_runs():
    src = open(os.path.join(ROOT, 'tools_relaxaicode.py'), encoding='utf-8').read()
    assert 'if requires_write:' in src
    assert 'return _read_only_response()' in src


_PACK = os.path.join(
    os.path.dirname(__file__), '..', 'common', 'ai', 'contexts', 'domain',
    'self_mcp', 'self_mcp.xml',
)


def _protocol():
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'common', 'utils'))
    import mcp_protocol
    return mcp_protocol


def test_the_welcome_lives_in_the_identity_pack():
    proto = _protocol()
    welcome = proto.welcome_of_pack(open(_PACK, encoding='utf-8').read())
    assert 'relaxaicode' in welcome
    assert 'prompts/get' not in welcome
    assert not hasattr(proto, 'MCP_SERVER_INSTRUCTIONS')
    src = open(os.path.join(ROOT, 'main.py'), encoding='utf-8').read()
    assert 'relaxaicode (it only' not in src
    assert 'discover_result(self._mcp_instructions())' in src
    assert 'prompts/get(name="system_prompt")' not in src


def test_the_welcome_is_the_odoo_series_then_the_pack():
    proto = _protocol()
    text = proto.server_instructions('14.0', 'Read with relaxaicode.')
    assert text == 'Odoo 14.0. Read with relaxaicode.'
    assert proto.discover_result(text)['instructions'] == text


def test_no_welcome_is_invented():
    proto = _protocol()
    assert proto.welcome_of_pack('<context><domain_knowledge/></context>') == ''
    assert proto.server_instructions('14.0', '') == 'Odoo 14.0.'
    assert proto.server_instructions(None, '') is None
    assert 'instructions' not in proto.discover_result(None)


def test_tools_list_publishes_the_annotations():
    src = open(os.path.join(ROOT, 'main.py'), encoding='utf-8').read()
    assert "entry['annotations'] = dict(tool_data['annotations'])" in src
