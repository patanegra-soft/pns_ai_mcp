# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Rounds run out while the model still calls tools: it says what is missing.

No silent cut: one last call without tools, logged like any round, answers
with what it has and names the parts it did not get to. If that call fails
or is empty, a fixed notice. A table already in the bubble stays.
"""
from __future__ import annotations

import logging
import re
import textwrap
from pathlib import Path
from types import SimpleNamespace

from _load_addon import load_module

payload = load_module('mcp_tool_payload', 'utils', 'mcp_tool_payload.py')
policy = load_module('direct_return_policy', 'utils', 'direct_return_policy.py')

_UTILS = Path(__file__).resolve().parents[1] / 'common' / 'utils'
_CLOSE = (_UTILS / 'engine_turn_close.py').read_text(encoding='utf-8')
_LOOP = (_UTILS / 'engine_tool_loop.py').read_text(encoding='utf-8')
_DIRECT = (_UTILS / 'engine_direct_delivery.py').read_text(encoding='utf-8')

NOTICE = (
    'I ran out of steps for this question and some parts are not done. '
    'Ask me for what is missing.'
)


def _method():
    src = _CLOSE.split('    def _tool_loop_out_of_rounds', 1)[1]
    src = 'def _tool_loop_out_of_rounds' + src.split('\n    def ', 1)[0]
    ns = {
        '_': lambda s: s,
        '_logger': logging.getLogger(__name__),
        'OUT_OF_ROUNDS': policy.OUT_OF_ROUNDS,
        'append_local_closing': payload.append_local_closing,
        'add_usage': lambda total, usage: total.update(usage),
        'strip_think_blocks': lambda s: re.sub(r'<think>.*?</think>', '', s, flags=re.S),
        'time': __import__('time'),
    }
    exec(textwrap.dedent('    ' + src), ns)
    return ns['_tool_loop_out_of_rounds']


class _Engine:
    """What the method reads from ``AgentEngine``."""

    _turn_uid = 7
    _turn_corr = 'ACME'
    _source_channel = 'chat'
    _client_label = None

    def __init__(self, reply='', fail=False):
        self.reply = reply
        self.fail = fail
        self.logged = []
        self.sent = None
        log = self.logged

        class _Gate:
            def _log_provider_llm_request(self, provider, **kw):
                log.append(('request', kw))

        self.env = {'ai.execution.engine': _Gate()}

    def _next_step(self):
        return len(self.logged) + 1

    def _tool_loop_stream(self, config, provider, model_name, messages, tools, *rest):
        self.sent = (messages, tools)
        if self.fail:
            raise RuntimeError('provider down')
        yield {'event': 'status', 'message': 'thinking'}
        return self.reply, {'total_tokens': 42}, None

    def _tool_loop_log_response(self, provider, agent_code, content, calls, model, usage):
        self.logged.append(('response', content))
        return None, None


def _run(engine, turn, messages):
    gen = _method()(
        engine, turn=turn, config={}, provider=None, agent_code='chat',
        model_name='m', messages=messages, round_n=10, turn_usage={},
    )
    events = []
    try:
        while True:
            events.append(next(gen))
    except StopIteration as stop:
        return events, stop.value


def _turn(direct=None, delivered=''):
    return SimpleNamespace(
        direct_formatted=direct, delivered_html=delivered, finished_with_answer=False,
    )


def test_the_last_call_has_no_tools_and_is_logged():
    engine = _Engine(reply='Balance done.\nNot done: staff cost.')
    messages = [{'role': 'user', 'content': 'q'}]
    events, total = _run(engine, _turn(), messages)
    sent, tools = engine.sent
    assert tools == []
    assert sent[-1] == {'role': 'user', 'content': policy.OUT_OF_ROUNDS}
    assert [kind for kind, _ in engine.logged] == ['request', 'response']
    assert engine.logged[0][1]['num_tools'] == 0
    assert events[-1] == {'event': 'token', 'content': 'Balance done.\nNot done: staff cost.'}
    assert messages[-1]['role'] == 'assistant'
    assert total == 42


def test_a_table_in_the_bubble_stays_and_the_text_goes_under_it():
    engine = _Engine(reply='Not done: <b>staff</b> cost.')
    turn = _turn(direct='<table>ACME</table>')
    events, _total = _run(engine, turn, [])
    last = events[-1]
    assert last['event'] == 'replace'
    assert last['content'].startswith('<table>ACME</table>')
    assert '&lt;b&gt;staff&lt;/b&gt;' in last['content'], 'The model text is escaped.'
    assert turn.delivered_html == last['content']
    assert turn.finished_with_answer


def test_a_failed_or_empty_call_gives_the_fixed_notice():
    for engine in (_Engine(fail=True), _Engine(reply='<think>x</think>  ')):
        turn = _turn(delivered='<table>ACME</table>')
        events, _total = _run(engine, turn, [])
        assert NOTICE in events[-1]['content']
        assert events[-1]['content'].startswith('<table>ACME</table>')


def test_the_loop_asks_only_when_the_rounds_ran_out():
    loop = _LOOP.split('        while round_n < MAX_ROUNDS:', 1)[1]
    assert 'else:\n            # No break' in loop
    assert 'turn.rounds_ran_out = True' in loop
    assert '_tool_loop_out_of_rounds(' in loop
    branch = _DIRECT.split('elif round_n >= MAX_ROUNDS:', 1)[1].split('        else:', 1)[0]
    assert 'turn.rounds_ran_out = True' in branch
    assert 'append_local_warm_footer' not in branch, 'No warm footer on a cut.'


def test_the_instruction_is_english_and_names_what_is_missing():
    text = policy.OUT_OF_ROUNDS
    assert text.isascii()
    assert 'not done' in text


def test_closing_text_keeps_its_lines():
    out = payload.append_local_closing('<p>t</p>', 'one\n\n two \n')
    assert out == '<p>t</p><p class="mt-2 mb-0 o_ai_closing">one<br/>two</p>'
    assert payload.append_local_closing('<p>t</p>', '  ') == '<p>t</p>'
