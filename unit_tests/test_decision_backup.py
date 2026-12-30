# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A second decision provider answers when the first one fails, never when it says no."""
from __future__ import annotations

import ast
import json
import logging
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from _load_addon import addon_file, load_module

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'common'))

import lib.llm.drivers.anthropic_driver as anthropic_driver  # noqa: E402
from lib.llm.drivers import LLMDriver, get_llm_driver, list_llm_driver_types  # noqa: E402
from utils import decision_choice as dc  # noqa: E402

fit = load_module('provider_fit', 'utils', 'provider_fit.py')
CRITERIA = {'yes': 'The same place.', 'none': 'Another one, or not sure.'}
_SOURCE = addon_file('models', 'ai_execution_engine.py').read_text(encoding='utf-8')


def _method(name, **names):
    for node in ast.walk(ast.parse(_SOURCE)):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            node.decorator_list = []
            # The relative import is given by the test.
            node.body = [b for b in node.body if not isinstance(b, ast.ImportFrom)]
            space = dict(names)
            exec(compile(ast.Module([node], []), name, 'exec'), space)
            return space[name]
    raise AssertionError(name)


# ── The engine: who is asked ─────────────────────────────────────

class _Provider:
    def __init__(self, name, result, minimum=0.7):
        self.name, self.result, self.decision_min_confidence = name, result, minimum
        self.waits = []

    def _choose(self, state, criteria, instructions, timeout):
        self.waits.append(timeout)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _ask(*providers):
    logged = []
    engine = SimpleNamespace(
        env={'ai.provider': None},
        get_providers_for_agent=lambda code, need: list(providers),
        _log_provider_failover=lambda agent, failed, following, exc: logged.append(
            (failed.name, [p.name for p in following], str(exc)),
        ),
    )
    choose = _method(
        '_choose', UserError=ValueError, RedirectWarning=KeyError,
        _logger=logging.getLogger(__name__), DECISION_WAIT_WITH_BACKUP=1.5,
    )
    provider, answer = choose(engine, 'a case', CRITERIA, 'Same place?', 'agent')
    return provider, answer, logged


def test_the_first_one_answers_and_nobody_else_is_asked():
    first = _Provider('First', {'choice': 'yes', 'confidence': 0.9})
    second = _Provider('Second', {'choice': 'none', 'confidence': 1.0})
    provider, answer, logged = _ask(first, second)
    assert provider is first and answer['choice'] == 'yes'
    assert second.waits == [] and logged == []


@pytest.mark.parametrize('said', [
    {'choice': 'none', 'confidence': 0.95}, {'choice': 'yes', 'confidence': 0.1},
])
def test_a_no_or_a_low_confidence_is_an_answer(said):
    second = _Provider('Second', {'choice': 'yes', 'confidence': 1.0})
    provider, answer, _logged = _ask(_Provider('First', said), second)
    assert provider.name == 'First' and answer is said
    assert second.waits == []


@pytest.mark.parametrize('failure', [
    dc.DecisionCallError('HTTP 500'), TimeoutError('timed out'),
])
def test_the_second_answers_when_the_first_fails(failure):
    first = _Provider('First', failure, minimum=0.9)
    second = _Provider('Second', {'choice': 'yes', 'confidence': 0.6}, minimum=0.5)
    provider, answer, logged = _ask(first, second)
    # The caller gets the one that answered, with its own minimum.
    assert provider is second and provider.decision_min_confidence == 0.5
    assert answer['choice'] == 'yes'
    assert logged == [('First', ['Second'], str(failure))]
    # With another one behind, the wait is short. The last one has it all.
    assert first.waits == [1.5] and second.waits == [3]


def test_both_fail_and_there_is_no_answer():
    provider, answer, logged = _ask(
        _Provider('First', TimeoutError('late')),
        _Provider('Second', dc.DecisionCallError('choice is not on the list')),
    )
    assert answer is None and provider.name == 'Second'
    assert [row[:2] for row in logged] == [('First', ['Second']), ('Second', [])]


# ── The chain: holders outside the agent's chain ─────────────────

class _Set(list):
    @property
    def ids(self):
        return [p.id for p in self]

    def filtered(self, rule):
        return _Set(p for p in self if rule(p))

    def mapped(self, _name):
        return self

    def sudo(self):
        return self

    def browse(self, ids=()):
        return _Set(p for p in ALL if p.id in ids)

    def search(self, domain, order=None):
        out = [i for leaf in domain if leaf[0] == 'id' for i in leaf[2]]
        return _Set(p for p in ALL if p.id not in out)

    def __add__(self, other):
        return _Set(list(self) + list(other))


def _holder(pk, *roles, **more):
    flags = {role: True for role in roles}
    return SimpleNamespace(
        id=pk, _fit_flags=lambda: flags,
        _fits=lambda need: fit.provider_fits(flags, need), **more
    )


ALL = _Set()


def _chain(everyone, linked, need):
    ALL[:] = everyone
    getter = _method(
        'get_providers_for_agent', UserError=ValueError, RedirectWarning=KeyError,
        _=str, _logger=logging.getLogger(__name__),
    )
    rank = _method('_specialists_first', is_specialist=fit.is_specialist)
    local = _method('_without_external_after_local')
    engine = SimpleNamespace(
        env={'ai.provider': ALL, 'ai.provider.role': None},
        get_failovers=lambda code: _Set(p for p in ALL if p.id in linked),
        _without_capped=lambda chain: chain,
    )
    engine._without_external_after_local = lambda chain: local(engine, chain)
    engine._specialists_first = lambda chain, role: rank(engine, chain, role)
    return getter(engine, 'agent', need=need).ids


def test_the_specialist_outside_the_chain_goes_before_the_generalist_inside():
    talker = _holder(1, 'conversation', no_external_failover=False)
    specialist = _holder(2, 'decision', no_external_failover=False)
    backup = _holder(3, 'parser', 'decision', no_external_failover=False)
    everyone = [talker, specialist, backup]
    # Giving the role to one of the chain does not silence the specialist.
    assert _chain(everyone, {1, 3}, 'decision') == [2, 3]
    assert _chain(everyone, {1}, 'decision') == [2, 3]
    # The other roles stay as they were: the chain, and nobody from outside.
    assert _chain(everyone, {1, 3}, 'conversation') == [1]
    assert _chain(everyone + [_holder(4, 'parser', no_external_failover=False)],
                  {1, 3}, 'parser') == [3]


# ── The drivers: whoever chats can choose ─────────────────────────

CHATTING = [name for name in list_llm_driver_types() if get_llm_driver(name).chats]
OPTIONS = {'a': 'One', 'b': 'Two'}


class _Reply:
    headers = {}

    def __init__(self, body, status=200):
        self.status_code, self._body, self.text = status, body, json.dumps(body)

    def json(self):
        return self._body


def _said(text):
    """The same answer in the shape of every wire format we speak."""
    return _Reply({
        'model': 'a-model', 'stop_reason': 'end_turn',
        'content': [{'type': 'text', 'text': text}],
        'choices': [{'message': {'role': 'assistant', 'content': text}}],
        'usage': {'input_tokens': 120, 'output_tokens': 12,
                  'prompt_tokens': 120, 'completion_tokens': 12},
    })


def _driver(monkeypatch, protocol, *replies):
    driver = get_llm_driver(protocol)
    sent, queue = [], list(replies)

    def post(url, headers=None, json=None, timeout=None, **_more):
        sent.append((dict(json), timeout))
        return queue.pop(0)

    module = sys.modules[next(
        cls.__module__ for cls in type(driver).__mro__
        if hasattr(sys.modules[cls.__module__], 'requests')
    )]
    monkeypatch.setattr(module.requests, 'post', post)
    driver.initialize({
        'endpoint': 'https://example.com/v1', 'api_key': 'x', 'model_name': 'a-model',
        'send_temperature': False,
    })
    return driver, sent


def test_no_driver_that_chats_has_a_choice_of_its_own():
    assert len(CHATTING) >= 3
    for name in CHATTING:
        assert type(get_llm_driver(name)).choose is LLMDriver.choose, name
    source = addon_file('models', 'ai_provider.py').read_text(encoding='utf-8')
    assert 'chooses' not in source


@pytest.mark.parametrize('protocol', CHATTING)
def test_every_protocol_that_chats_answers_a_closed_choice(monkeypatch, protocol):
    driver, sent = _driver(
        monkeypatch, protocol, _said('{"choice": "b", "confidence": 0.8}'),
    )
    answer = driver.choose('which?', OPTIONS, 'Pick.', timeout=1.5)
    assert (answer['choice'], answer['confidence']) == ('b', 0.8)
    assert answer['usage']['prompt_tokens'] == 120
    payload, timeout = sent[0]
    assert timeout == 1.5
    assert '["a", "b", "none"]' in json.dumps(payload)


def _failed_call():
    """The error as the driver imports it: in a whole run another test may
    have loaded the same file under its Odoo name."""
    try:
        from odoo.addons.pns_ai_mcp.utils import decision_choice
    except ImportError:
        return dc.DecisionCallError
    return decision_choice.DecisionCallError


@pytest.mark.parametrize('protocol', CHATTING)
@pytest.mark.parametrize('text', [
    '{"choice": "c", "confidence": 0.9}', '{"choice": "a"}', 'I think a', '',
])
def test_anything_off_the_list_is_a_failed_call(monkeypatch, protocol, text):
    driver, _sent = _driver(monkeypatch, protocol, _said(text))
    with pytest.raises(_failed_call()):
        driver.choose('which?', OPTIONS, 'Pick.')


@pytest.mark.parametrize('protocol', CHATTING)
def test_a_server_without_structured_output_is_asked_in_words(monkeypatch, protocol):
    refused = [_Reply({'error': {'message': 'unknown field'}}, 400) for _i in range(9)]
    driver, sent = _driver(monkeypatch, protocol)
    good = _said('```json\n{"choice": "a", "confidence": 1}\n```')

    def post(url, headers=None, json=None, timeout=None, **_more):
        sent.append(json)
        plain = 'response_format' not in json and 'output_config' not in json
        return good if plain else refused.pop()

    monkeypatch.setattr(anthropic_driver.requests, 'post', post)
    assert driver.choose('which?', OPTIONS, 'Pick.')['choice'] == 'a'
    assert 'Reply with one JSON object' in json.dumps(sent[-1])


def test_a_model_that_refuses_the_temperature_still_decides(monkeypatch):
    for protocol in CHATTING:
        refused = _Reply({'error': {'message': 'temperature is not supported'}}, 400)
        good = _said('{"choice": "a", "confidence": 1}')
        driver, sent = _driver(monkeypatch, protocol)
        driver.send_temperature = True

        def post(url, headers=None, json=None, timeout=None, **_more):
            sent.append(json)
            return refused if 'temperature' in json else good

        monkeypatch.setattr(anthropic_driver.requests, 'post', post)
        assert driver.choose('which?', OPTIONS, 'Pick.')['choice'] == 'a', protocol


def test_a_driver_of_tomorrow_decides_without_a_line_about_it():
    class Tomorrow(LLMDriver):
        model_name = 'new-model'

        def initialize(self, config):
            pass

        def chat_completion(self, messages, tools=None, **kwargs):
            return {'choices': [{'message': {
                'content': '{"choice": "a", "confidence": 0.7}'}}]}

    Tomorrow.__abstractmethods__ = frozenset()  # The rest is not under test.
    assert Tomorrow().choose('which?', OPTIONS, 'Pick.')['choice'] == 'a'


def test_a_failure_of_the_provider_is_not_asked_three_times(monkeypatch):
    for protocol in CHATTING:
        driver, sent = _driver(
            monkeypatch, protocol, _Reply({'error': {'message': 'down'}}, 503),
        )
        with pytest.raises(Exception):
            driver.choose('which?', OPTIONS, 'Pick.')
        assert len(sent) == 1


def test_the_log_says_who_decided():
    source = addon_file('utils', 'engine_discovery.py').read_text(encoding='utf-8')
    assert source.count("'decided_by'") == 3
    assert 'provider_id=getattr(decider' in source
