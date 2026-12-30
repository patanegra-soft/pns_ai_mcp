# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The chain goes on when the provider failed, not when what was sent is wrong.

The real driver builds the error from the provider's answer and the real
``_chat_completion`` walks the chain; only Odoo and the network are stubs.
"""
from __future__ import annotations

import ast
import json
import logging
import sys
import types
from pathlib import Path

import pytest
import requests

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / 'common'))

from _load_addon import addon_file, engine_source  # noqa: E402
from common.utils import provider_errors as pe  # noqa: E402
from lib.llm.drivers.anthropic_driver import AnthropicDriver  # noqa: E402
from lib.llm.drivers.openai_driver import OpenAIDriver  # noqa: E402

TOO_BIG = 'messages.0.content.1.image: image exceeds 10 MB maximum: 11950368 bytes > 10485760 bytes'
NO_CREDIT = 'Your credit balance is too low to access the Anthropic API.'


class _Resp:
    def __init__(self, status, body=None, lines=()):
        self.status_code = status
        self._body = body
        self.text = json.dumps(body) if body is not None else ''
        self._lines = lines

    def json(self):
        if self._body is None:
            raise ValueError('no body')
        return self._body

    def iter_lines(self):
        return iter(self._lines)

    def close(self):
        pass


def _anthropic_body(kind, message):
    return {'type': 'error', 'error': {'type': kind, 'message': message}}


def _driver(cls):
    driver = cls()
    driver.initialize({
        'endpoint': 'https://example.com/v1/x', 'api_key': 'k',
        'model_name': 'some-model', 'temperature': 0,
    })
    return driver


def _error(monkeypatch, answer, cls=AnthropicDriver, stream=False):
    def post(*_args, **_kw):
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(requests, 'post', post)
    said = [{'role': 'user', 'content': 'hi'}]
    with pytest.raises(Exception) as caught:
        if stream:
            list(_driver(cls).iter_chat(said))
        else:
            _driver(cls).chat_completion(said)
    return caught.value


CASES = [
    (_Resp(400, _anthropic_body('invalid_request_error', TOO_BIG)), pe.PICTURE_SIZE),
    (_Resp(400, _anthropic_body('invalid_request_error', 'Could not process image')), pe.PICTURE_FORMAT),
    (_Resp(400, _anthropic_body('invalid_request_error', 'prompt is too long: 9 tokens > 8 maximum')), pe.TOO_LONG),
    (_Resp(400, _anthropic_body('invalid_request_error', 'messages: at least one is required')), pe.INVALID),
    (_Resp(400, _anthropic_body('invalid_request_error', NO_CREDIT)), 'credit'),
    (_Resp(400, _anthropic_body('invalid_request_error', 'You have reached your specified API usage limits.')), 'credit'),
    (_Resp(402, _anthropic_body('billing_error', 'pay')), 'credit'),
    (_Resp(401, _anthropic_body('authentication_error', 'invalid x-api-key')), 'auth'),
    (_Resp(403, _anthropic_body('permission_error', 'no')), 'auth'),
    (_Resp(404, _anthropic_body('not_found_error', 'model: x')), 'model'),
    (_Resp(429, _anthropic_body('rate_limit_error', 'slow down')), 'rate_limit'),
    (_Resp(500, _anthropic_body('api_error', 'oops')), 'server'),
    (_Resp(529, _anthropic_body('overloaded_error', 'Overloaded')), 'server'),
    (_Resp(503), 'server'),
    (requests.exceptions.ReadTimeout('slow'), 'timeout'),
    (requests.exceptions.ConnectionError('down'), 'network'),
]


@pytest.mark.parametrize('stream', [False, True])
@pytest.mark.parametrize('answer,kind', CASES)
def test_the_cause_comes_from_type_and_message(monkeypatch, answer, kind, stream):
    error = _error(monkeypatch, answer, stream=stream)
    assert pe.error_kind(error) == kind
    assert pe.worth_asking_next(kind) is (kind not in pe.CONTENT_KINDS)


def test_a_wrapped_error_keeps_its_cause(monkeypatch):
    error = _error(monkeypatch, _Resp(400, _anthropic_body('invalid_request_error', TOO_BIG)))
    outer = RuntimeError('could not be reached')
    outer.__cause__ = error
    assert pe.error_kind(outer) == pe.PICTURE_SIZE
    assert pe.error_bytes(outer) == (11950368, 10485760)


def test_a_router_says_what_the_model_behind_said(monkeypatch):
    body = {'error': {'code': 400, 'message': 'Provider returned error', 'metadata': {
        'raw': json.dumps(_anthropic_body('invalid_request_error', TOO_BIG)),
        'provider_name': 'Behind',
    }}}
    for stream in (False, True):
        error = _error(monkeypatch, _Resp(400, body), OpenAIDriver, stream)
        assert pe.error_kind(error) == pe.PICTURE_SIZE
    mute = _Resp(400, {'error': {'message': 'Provider returned error'}})
    assert pe.error_kind(_error(monkeypatch, mute, OpenAIDriver)) == 'unknown'


@pytest.mark.parametrize('cls,line,kind', [
    (OpenAIDriver, {'error': {'code': 502, 'message': 'upstream down'}, 'choices': []}, 'server'),
    (AnthropicDriver, _anthropic_body('overloaded_error', 'Overloaded'), 'server'),
])
def test_a_failure_inside_an_open_reply_is_not_an_empty_answer(monkeypatch, cls, line, kind):
    answer = _Resp(200, lines=[('data: %s' % json.dumps(line)).encode()])
    assert pe.error_kind(_error(monkeypatch, answer, cls, stream=True)) == kind


def test_a_longer_reader_is_asked_and_a_shorter_or_unknown_one_is_not():
    assert pe.worth_asking_next(pe.TOO_LONG, 32000, 200000) is True
    assert pe.worth_asking_next(pe.TOO_LONG, 200000, 32000) is False
    assert pe.worth_asking_next(pe.TOO_LONG, 200000, 0) is False
    assert pe.worth_asking_next(pe.PICTURE_SIZE, 32000, 200000) is False


# --- the chain itself ------------------------------------------------------

class UserError(Exception):
    pass


class _Provider:
    def __init__(self, name, answer, window=0, alias=''):
        self.id = name
        self.name, self.alias, self.answer = name, alias, answer
        self.context_window = window

    def __bool__(self):
        return True


class _Chain(list):
    def __getitem__(self, key):
        got = list.__getitem__(self, key)
        return got[0] if isinstance(key, slice) and got else got


def _engine_class():
    """The model's own methods, on a class without Odoo."""
    source = addon_file('models', 'ai_execution_engine.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    model = next(
        n for n in tree.body if isinstance(n, ast.ClassDef)
        and any(getattr(b, 'name', '') == '_chat_completion' for b in n.body)
    )
    wanted = {
        '_chat_completion', '_next_may_answer', '_content_failure_text',
        '_failure_reason', '_megabytes', '_provider_label',
    }
    body = [n for n in model.body if getattr(n, 'name', '') in wanted]
    for node in body:
        node.decorator_list = []
    cls = ast.ClassDef(name='Engine', bases=[], keywords=[], body=body, decorator_list=[])
    if sys.version_info >= (3, 12):
        cls.type_params = []
    space = {
        '__name__': 'common.models.engine', '__package__': 'common.models',
        '_': lambda text: text, 'UserError': UserError,
        '_is_context_overflow': lambda exc: False,
        '_logger': logging.getLogger('test'),
    }
    exec(compile(ast.fix_missing_locations(
        ast.Module(body=[cls], type_ignores=[])), 'engine', 'exec'), space)
    return space['Engine']


@pytest.fixture
def ask(monkeypatch):
    misc = types.ModuleType('odoo.tools.misc')
    misc.formatLang = lambda env, value, digits=2: ('%.*f' % (digits, value)).replace('.', ',')
    for name in ('odoo', 'odoo.tools'):
        if name not in sys.modules:
            monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, 'odoo.tools.misc', misc)

    def run(*providers):
        engine = _engine_class()()
        engine._with_log_turn = lambda: engine
        asked, rows = [], []

        class _Agents(dict):
            def resolve_inference_agent_code(self, code):
                return code

        class _Driver:
            def __init__(self, provider):
                self.provider = provider

            def chat_completion(self, **_kw):
                asked.append(self.provider.name)
                if isinstance(self.provider.answer, Exception):
                    raise self.provider.answer
                return self.provider.answer

        engine.env = {'ai.agent': _Agents()}
        engine.get_providers_for_agent = lambda code, need=None: _Chain(providers)
        engine._driver_for_provider = lambda provider, agent_code=None: _Driver(provider)
        engine._log_provider_failover = (
            lambda code, failed, following, error: rows.append(
                (failed.name, following.name if following else None))
        )
        try:
            return engine._chat_completion('chat', []), asked, rows
        except UserError as exc:
            return str(exc), asked, rows
    return run


def test_picture_too_big_stops_at_once_and_says_what_to_do(ask, monkeypatch):
    error = _error(monkeypatch, _Resp(400, _anthropic_body('invalid_request_error', TOO_BIG)))
    said, asked, rows = ask(_Provider('A', error), _Provider('B', 'ok'))
    assert asked == ['A']
    assert rows == [('A', None)]
    assert '11,4 MB; maximum, 10 MB' in said
    assert 'less resolution' in said


@pytest.mark.parametrize('answer', [
    _Resp(400, _anthropic_body('invalid_request_error', NO_CREDIT)),
    _Resp(429, _anthropic_body('rate_limit_error', 'slow down')),
    _Resp(500, _anthropic_body('api_error', 'oops')),
    requests.exceptions.ReadTimeout('slow'),
])
def test_a_provider_failure_goes_to_the_next(ask, monkeypatch, answer):
    said, asked, rows = ask(
        _Provider('A', _error(monkeypatch, answer)), _Provider('B', 'ok'),
    )
    assert said == 'ok'
    assert asked == ['A', 'B']
    assert rows == [('A', 'B')]


def test_when_all_fail_the_first_cause_is_told(ask, monkeypatch):
    first = _error(monkeypatch, _Resp(400, _anthropic_body('invalid_request_error', NO_CREDIT)))
    second = _error(monkeypatch, _Resp(503))
    said, asked, rows = ask(
        _Provider('A', first, alias='Main'), _Provider('B', second),
    )
    assert asked == ['A', 'B']
    assert rows == [('A', 'B'), ('B', None)]
    assert 'Main: ' in said and 'credit balance' in said


def test_the_chat_cascade_follows_the_same_rule():
    source = engine_source()
    loop = source.split('for idx, current in enumerate(cascade_providers):', 1)[1]
    loop = loop.split('def ', 1)[0]
    assert 'Engine._next_may_answer(' in loop
    assert 'Engine._content_failure_text(last_error)' in loop
    assert "if _ev == 'done' and first_failure:" in loop
    assert 'failover_notice=' in loop
    assert "'%s: %s' % provider_errors[0]" in loop
    short = source.split('def llm_json_completion_for_agent', 1)[1].split('\ndef ', 1)[0]
    assert 'worth_asking_next(kind)' in short
