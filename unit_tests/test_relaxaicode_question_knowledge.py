# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""relaxaicode ``question``: an outside call runs discovery, a host call does not."""
import importlib.util
import json
import sys
import types
from datetime import datetime, timedelta, timezone

import pytest

from _load_addon import addon_file, load_module, relaxaicode_source

_PKG = '_pns_rq_pkg'


@pytest.fixture
def knowledge(monkeypatch):
    """``relaxaicode_knowledge`` with ``tools_context`` stood in (no Odoo)."""
    pkg = types.ModuleType(_PKG)
    pkg.__path__ = []
    tools_context = types.ModuleType(_PKG + '.tools_context')
    tools_context._current_mcp_agent_code = (
        lambda controller, env=None: controller.agent_code
    )
    monkeypatch.setitem(sys.modules, _PKG, pkg)
    monkeypatch.setitem(sys.modules, _PKG + '.tools_context', tools_context)
    for parent in ('odoo', 'odoo.addons', 'odoo.addons.pns_ai_mcp', 'odoo.addons.pns_ai_mcp.utils'):
        if parent not in sys.modules:
            stub = types.ModuleType(parent)
            stub.__path__ = []
            monkeypatch.setitem(sys.modules, parent, stub)
    monkeypatch.setitem(
        sys.modules, 'odoo.addons.pns_ai_mcp.utils.user_time',
        load_module('user_time', 'utils', 'user_time.py'),
    )
    try:
        import psycopg2  # noqa: F401
    except ImportError:
        psycopg2 = types.ModuleType('psycopg2')
        psycopg2.Error = type('Error', (Exception,), {})
        monkeypatch.setitem(sys.modules, 'psycopg2', psycopg2)
    name = _PKG + '.relaxaicode_knowledge'
    spec = importlib.util.spec_from_file_location(
        name, addon_file('controllers', 'relaxaicode_knowledge.py'),
    )
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


class _Agent:
    def __init__(self, calls, tail, standing=''):
        self.calls = calls
        self.tail = tail
        self.standing = standing

    def __bool__(self):
        return True

    def with_env(self, env):
        self.calls.append(('env', env.context))
        return self

    def standing_knowledge(self, user_locale=None):
        self.calls.append(('standing', user_locale))
        return self.standing

    def domain_index_runtime_tail(self, user_message=None, user_locale=None):
        self.calls.append(('tail', user_message, user_locale))
        return self.tail


class _Agents:
    def __init__(self, agents):
        self.agents = agents
        self.domains = []

    def sudo(self):
        return self

    def search(self, domain, limit=None):
        self.domains.append(domain)
        code = domain[0][2]
        return self.agents.get(code) or _NoAgent()


class _NoAgent:
    def __bool__(self):
        return False


class _Env:
    def __init__(self, agents, context=None):
        self._agents = agents
        self.context = context or {}

    def __contains__(self, model):
        return model == 'ai.agent'

    def __getitem__(self, model):
        return self._agents

    def __call__(self, context=None):
        return _Env(self._agents, context)


class _Controller:
    def __init__(self, env, agent_code='mcp_agent', locale='es_ES'):
        self.env = env
        self.agent_code = agent_code
        self.locale = locale

    def _get_user_locale(self):
        return self.locale


def _outside(tail='PACK BODY', agent_code='mcp_agent', standing=''):
    calls = []
    agents = _Agents({'mcp_agent': _Agent(calls, tail, standing)})
    return _Controller(_Env(agents), agent_code=agent_code), calls, agents


class _FailingAgent(_Agent):
    def __init__(self, error):
        super().__init__([], '')
        self.error = error

    def domain_index_runtime_tail(self, user_message=None, user_locale=None):
        raise self.error


def _failing(error):
    agents = _Agents({'mcp_agent': _FailingAgent(error)})
    return _Controller(_Env(agents))


def test_a_database_error_in_discovery_goes_up(knowledge):
    """Hidden, it leaves the request on a dead transaction (InFailedSqlTransaction)."""
    error = knowledge.psycopg2.Error('could not serialize access')
    with pytest.raises(knowledge.psycopg2.Error):
        knowledge.knowledge_for_question(_failing(error), 'who owes us money?')


def test_any_other_discovery_failure_leaves_the_call_alone(knowledge):
    controller = _failing(ValueError('no provider'))
    assert knowledge.knowledge_for_question(controller, 'who owes us money?') == ''


def test_the_log_flushes_the_caller_outside_its_own_guard():
    """A database error in the caller's flush reaches Odoo, which can retry the request."""
    src = addon_file('models', 'ai_log.py').read_text(encoding='utf-8')
    body = src.split('def _create_log_entry')[1]
    flush, guarded = body.split('new_cr = self.env.registry.cursor()', 1)
    assert 'except psycopg2.Error:\n            raise' in flush
    assert flush.rstrip().endswith('try:')
    assert flush.count('\n        try:') == 2


class _LogRow:
    def __init__(self, step=0):
        self.turn_step = step

    def __bool__(self):
        return True


class _NoRow:
    turn_step = 0

    def __bool__(self):
        return False


class _Log:
    """``ai.log`` stand-in: domain_index rows as (turn, uid, question, step)."""

    def __init__(self, rows):
        self.rows = rows

    def sudo(self):
        return self

    def search(self, domain, order=None, limit=None):
        want = dict((field, value) for field, _op, value in domain)
        hits = [
            r for r in self.rows
            if r['turn'] == want['turn']
            and ('user_id' not in want or r['uid'] == want['user_id'])
            and ('user_prompt' not in want or r['question'] == want['user_prompt'])
        ]
        if not hits:
            return _NoRow()
        return _LogRow(max(r['step'] for r in hits))


class _LogEnv:
    def __init__(self, rows, uid=7, context=None):
        self._log = _Log(rows)
        self.uid = uid
        self.context = context or {}

    def __contains__(self, model):
        return model == 'ai.log'

    def __getitem__(self, model):
        return self._log


class _Req:
    def __init__(self, turn=None):
        self.mcp_turn = turn
        self.mcp_turn_step_counter = {}


_OPEN = [{'turn': 'K7Q2', 'uid': 7, 'question': 'who owes us money?', 'step': 3}]


def test_a_later_call_joins_the_turn_of_the_same_question(knowledge):
    req = _Req('NEW1')
    controller = _Controller(_LogEnv(_OPEN))
    assert knowledge.join_turn(controller, ' k7q2 ', 'who owes us money?', req=req)
    assert req.mcp_turn == 'K7Q2'
    assert req.mcp_turn_step_counter == {'K7Q2': 3}


@pytest.mark.parametrize('turn, question, uid', [
    ('K7Q2', 'list the overdue invoices', 7),  # another request
    ('K7Q2', 'who owes us money?', 8),  # someone else's turn
    ('ZZZZ', 'who owes us money?', 7),  # never opened
    ('K7-Q2', 'who owes us money?', 7),  # not a turn code
    ('', 'who owes us money?', 7),
    ('K7Q2', '', 7),
])
def test_a_turn_is_joined_only_by_its_own_user_and_question(knowledge, turn, question, uid):
    req = _Req('NEW1')
    controller = _Controller(_LogEnv(_OPEN, uid=uid))
    assert not knowledge.join_turn(controller, turn, question, req=req)
    assert req.mcp_turn == 'NEW1'


def test_a_tool_without_a_question_joins_its_users_turn(knowledge):
    """safe_plan_request / safe_plan_status send the turn back, not a question."""
    req = _Req('NEW1')
    assert knowledge.join_turn(_Controller(_LogEnv(_OPEN)), 'K7Q2', None, req=req)
    assert req.mcp_turn == 'K7Q2'
    other = _Req('NEW1')
    assert not knowledge.join_turn(_Controller(_LogEnv(_OPEN, uid=8)), 'K7Q2', None, req=other)
    assert other.mcp_turn == 'NEW1'


def test_a_host_turn_is_never_joined_from_the_arguments(knowledge):
    env = _LogEnv(_OPEN, context={knowledge.HOST_DISCOVERY_CTX: True})
    req = _Req('HOST')
    assert not knowledge.join_turn(_Controller(env), 'K7Q2', 'who owes us money?', req=req)


class _Recent:
    """``ai.log`` where one question was opened ``ago`` and its last row is ``idle`` old."""

    def __init__(self, uid=7, question='who owes us money?', idle=5):
        self.uid, self.question, self.idle = uid, question, idle

    def sudo(self):
        return self

    def search(self, domain, order=None, limit=None):
        want = {field: value for field, _op, value in domain}
        if 'user_prompt' in want and (
            want['user_prompt'] != self.question or want['user_id'] != self.uid
        ):
            return _NoRow()
        row = _LogRow(3)
        row.turn = 'K7Q2'
        row.timestamp = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=self.idle)
        return row


@pytest.mark.parametrize('log, uid, question, resumed', [
    (_Recent(), 7, 'who owes us money?', True),
    (_Recent(), 7, 'list the overdue invoices', False),
    (_Recent(), 8, 'who owes us money?', False),  # someone else asked it
    (_Recent(idle=600), 7, 'who owes us money?', False),  # asked again later
    (_Recent(), 7, '', False),
])
def test_the_same_question_without_its_code_goes_on_in_its_turn(
    knowledge, log, uid, question, resumed,
):
    env = _LogEnv([], uid=uid)
    env._log = log
    req = _Req('NEW1')
    assert knowledge.resume_turn(_Controller(env), question, req=req) is resumed
    assert req.mcp_turn == ('K7Q2' if resumed else 'NEW1')
    if resumed:
        assert req.mcp_turn_step_counter == {'K7Q2': 3}


def test_a_client_that_connects_opens_no_turn():
    src = addon_file('controllers', 'main.py').read_text(encoding='utf-8')
    body = src.split('def _log_mcp_operation(', 1)[1].split('\n    def ', 1)[0]
    assert 'if not is_protocol(request_type, tool_name):' in body


def test_the_outside_client_is_told_its_turn(knowledge):
    response = {'content': [{'type': 'text', 'text': '{"rows": []}'}]}
    out = knowledge.with_turn(_Controller(_LogEnv([])), response, req=_Req('K7Q2'))
    assert out['content'][0]['text'] == '{"rows": []}'
    assert out['content'][-1]['text'] == knowledge.ODOO_QUESTION_TURN_NOTE % 'K7Q2'
    host = _LogEnv([], context={knowledge.HOST_DISCOVERY_CTX: True})
    kept = {'content': [{'type': 'text', 'text': 'x'}]}
    assert knowledge.with_turn(_Controller(host), kept, req=_Req('K7Q2')) == {
        'content': [{'type': 'text', 'text': 'x'}],
    }


def test_relaxaicode_joins_before_discovery_and_offers_its_turn():
    src = relaxaicode_source()
    body = src.split('def tool_relaxaicode', 1)[1].split('\ndef ', 1)[0]
    assert "controller, arguments.get('odoo_question_turn'), question," in body
    assert "knowledge = '' if joined else knowledge_for_question(" in body
    assert "controller, question, arguments.get('odoo_protocol_fingerprint')," in body
    assert '"odoo_protocol_fingerprint": {' in src
    assert 'return with_turn(controller, with_knowledge(response, knowledge))' in body
    assert '"odoo_question_turn": {' in src


def test_outside_call_runs_discovery_on_the_question(knowledge):
    controller, calls, agents = _outside()
    text = knowledge.knowledge_for_question(controller, '  who owes us money?  ')
    assert text == 'PACK BODY'
    assert ('tail', 'who owes us money?', 'es_ES') in calls
    assert agents.domains == [[('code', '=', 'mcp_agent')]]
    env_ctx = [c[1] for c in calls if c[0] == 'env'][0]
    assert env_ctx['mcp_source_channel'] == 'mcp_client'


def test_outside_call_gets_the_standing_knowledge_first(knowledge):
    """A host chat carries its always-on prompt on every turn; the outside client too."""
    controller, calls, _agents = _outside(standing='PROTOCOL AND TERMS')
    text = knowledge.knowledge_for_question(controller, 'list your company terms')
    token = knowledge.protocol_fingerprint('PROTOCOL AND TERMS')
    assert text == 'PROTOCOL AND TERMS\n\n%s\n\nPACK BODY' % (
        knowledge.ODOO_PROTOCOL_FINGERPRINT_NOTE % token)
    assert ('standing', 'es_ES') in calls


def test_standing_knowledge_alone_when_nothing_matched(knowledge):
    controller, _calls, _agents = _outside(tail='', standing='TERMS')
    text = knowledge.knowledge_for_question(controller, 'hello')
    assert text.startswith('TERMS\n\nodoo_protocol_fingerprint: ')


def test_a_client_that_holds_it_is_not_given_it_again(knowledge):
    controller, _calls, _agents = _outside(standing='TERMS')
    token = knowledge.protocol_fingerprint('TERMS')
    assert knowledge.knowledge_for_question(
        controller, 'who owes us?', ' %s ' % token.upper(),
    ) == 'PACK BODY'


def test_a_stale_token_brings_the_new_text(knowledge):
    """The text changed (a pack was edited): the old token no longer matches."""
    controller, _calls, _agents = _outside(standing='NEW TERMS')
    old = knowledge.protocol_fingerprint('OLD TERMS')
    text = knowledge.knowledge_for_question(controller, 'who owes us?', old)
    assert text.startswith('NEW TERMS')
    assert knowledge.protocol_fingerprint('NEW TERMS') in text


def test_the_tokens_are_plumbing_the_user_never_hears_about(knowledge):
    """The client model once told the person about this plumbing; it is not theirs."""
    assert 'never mention it to the user' in knowledge.ODOO_PROTOCOL_FINGERPRINT_NOTE
    assert 'new value' in knowledge.ODOO_PROTOCOL_FINGERPRINT_NOTE
    assert 'Never mention it to the user' in knowledge.ODOO_QUESTION_TURN_NOTE


def test_no_mark_is_called_held_any_more():
    """Three different marks shared the word held; each now says what it is."""
    for parts in (('controllers', 'relaxaicode_knowledge.py'),
                  ('controllers', 'tools_relaxaicode.py'),
                  ('controllers', 'verification_ui.py'),
                  ('utils', 'agent_engine.py'),
                  ('utils', 'engine_discovery.py'),
                  ('utils', 'domain_index.py')):
        src = addon_file(*parts).read_text(encoding='utf-8')
        assert 'held' not in src.replace('withheld', ''), parts


def test_standing_knowledge_is_the_prompt_cut_for_an_outside_turn():
    src = addon_file('models', 'ai_agent.py').read_text(encoding='utf-8')
    body = src.split('def standing_knowledge', 1)[1].split('\n    def ', 1)[0]
    assert 'agent._shared_contexts_for_cache()' in body
    assert 'agent._user_owned_contexts_for_user(active_user=user)' in body
    assert 'c.context_type != context_roles.DISCOVERY' in body
    # Its own identity pack goes too: the instructions carry only the welcome.
    assert 'is_identity_pack_code' not in body
    assert 'assemble_context_parts(' in body
    assert 'live_catalogues(self.env)' in body
    assert "get_param(\n                'web.base.url')" in body
    assert "'\\n[Odoo URL: %s]' % base_url" in body
    assert 'select_blocks(text, user_facts(self.env, host=False))' in body


def test_host_that_ran_discovery_says_so_in_the_context(knowledge):
    controller, calls, agents = _outside()
    controller.env = _Env(agents, {knowledge.HOST_DISCOVERY_CTX: True})
    assert knowledge.knowledge_for_question(controller, 'who owes us?') == ''
    assert calls == []


def test_the_controller_shape_is_not_the_signal(knowledge):
    controller, calls, _agents = _outside()
    controller._engine = object()
    assert knowledge.knowledge_for_question(controller, 'who owes us?') == 'PACK BODY'


def test_the_engine_stamps_the_key_on_every_tool_call():
    src = addon_file('utils', 'engine_tool_run.py').read_text(encoding='utf-8')
    call = src.split('def _tool_loop_call_tool')[1].split('def _run')[0]
    assert 'ctx[HOST_DISCOVERY_CTX] = True' in call
    assert 'DummyController(self.env(context=ctx), self)' in call


@pytest.mark.parametrize('question', [None, '', '   ', 42])
def test_no_question_no_discovery(knowledge, question):
    controller, calls, _agents = _outside()
    assert knowledge.knowledge_for_question(controller, question) == ''
    assert calls == []


def test_unknown_agent_gives_nothing(knowledge):
    controller, calls, _agents = _outside(agent_code='other')
    assert knowledge.knowledge_for_question(controller, 'payroll') == ''
    assert calls == []


def test_knowledge_goes_after_the_result(knowledge):
    result = {'content': [{'type': 'text', 'text': json.dumps({'data': []})}]}
    out = knowledge.with_knowledge(result, 'PACK BODY')
    assert json.loads(out['content'][0]['text']) == {'data': []}
    assert out['content'][1]['text'].endswith('PACK BODY')
    assert out['content'][1]['text'].startswith(knowledge.KNOWLEDGE_HEADER)


@pytest.mark.parametrize('response', [
    {'error': {'code': -32602, 'message': 'Invalid arguments'}},
    None,
    {'content': 'not a list'},
])
def test_no_content_list_is_left_alone(knowledge, response):
    assert knowledge.with_knowledge(response, 'PACK BODY') == response


def test_nothing_matched_leaves_the_reply_alone(knowledge):
    result = {'content': [{'type': 'text', 'text': '{}'}]}
    assert knowledge.with_knowledge(result, '') == {
        'content': [{'type': 'text', 'text': '{}'}],
    }


def test_schema_requires_question_and_host_fills_it():
    src = relaxaicode_source()
    assert '"required": ["question"]' in src
    assert '"question": {' in src
    loop = addon_file('utils', 'engine_tool_loop.py').read_text(encoding='utf-8')
    assert '_tool_loop_fill_question(tool_name, tool_args, message)' in loop


def test_there_is_no_expert_mode():
    """A pack enters through the question; no chip, no tag, no rule."""
    assert 'def expert_' not in addon_file('utils', 'domain_index.py').read_text(encoding='utf-8')
    for parts in (('models', 'ai_context.py'), ('models', 'ai_context_discovery.py'),
                  ('models', 'ai_agent.py'), ('utils', 'agent_engine.py'),
                  ('utils', 'engine_discovery.py')):
        assert 'expert' not in addon_file(*parts).read_text(encoding='utf-8').lower()
    prompt = addon_file('ai', 'contexts', 'core', 'system_prompt.xml').read_text(encoding='utf-8')
    assert 'EXPERT MODE' not in prompt
