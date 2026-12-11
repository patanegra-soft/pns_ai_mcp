# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Cache marks go on the stable system part and the last turn, never on the
date and discovery tail. OpenRouter sends them; plain OpenAI does not."""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / 'common'))

from lib.llm.drivers.anthropic_driver import AnthropicDriver  # noqa: E402
from lib.llm.drivers.base import split_system  # noqa: E402
from lib.llm.drivers.openai_driver import OpenAIDriver  # noqa: E402
from lib.llm.drivers.openrouter_driver import OpenRouterDriver  # noqa: E402

_STABLE = 'You are the assistant. Rules.'
_TAIL = '\n\n---\n[Server date: 2026-01-01]'
_SYSTEM = {
    'role': 'system',
    'content': _STABLE + _TAIL,
    'cache_prefix_chars': len(_STABLE),
}
_MESSAGES = [_SYSTEM, {'role': 'user', 'content': 'hola'}]


class _Resp:
    status_code = 200
    text = ''

    def __init__(self, code=200):
        self.status_code = code

    def json(self):
        if self.status_code != 200:
            return {'error': {'message': 'bad field'}}
        return {
            'choices': [{'message': {'role': 'assistant', 'content': 'ok'}}],
            'content': [{'type': 'text', 'text': 'ok'}],
            'stop_reason': 'end_turn',
            'usage': {},
        }


def _init(driver, protocol):
    driver.initialize({
        'protocol': protocol,
        'endpoint': 'https://gateway.example/v1/chat/completions',
        'api_key': 'k',
        'model_name': 'model-x',
    })
    return driver


def _capture(monkeypatch, codes=(200,)):
    import requests
    sent = []
    queue = list(codes)

    def _post(*a, **k):
        sent.append(k['json'])
        return _Resp(queue.pop(0) if queue else 200)

    monkeypatch.setattr(requests, 'post', _post)
    return sent


def test_split_keeps_the_tail_out_of_the_stable_part():
    stable, rest, others = split_system(_MESSAGES)
    assert stable == _STABLE
    assert rest == '---\n[Server date: 2026-01-01]'
    assert others == [_MESSAGES[1]]


def test_without_the_key_everything_is_the_tail():
    stable, rest, _ = split_system([{'role': 'system', 'content': 'x'}])
    assert stable == ''
    assert rest == 'x'


def test_openrouter_marks_the_stable_part_and_the_last_turn(monkeypatch):
    sent = _capture(monkeypatch)
    _init(OpenRouterDriver(), 'openrouter').chat_completion(_MESSAGES)
    system, user = sent[0]['messages']
    assert system['content'][0] == {
        'type': 'text', 'text': _STABLE, 'cache_control': {'type': 'ephemeral'},
    }
    assert 'cache_control' not in system['content'][1]
    assert 'Server date' in system['content'][1]['text']
    assert user['content'][0]['cache_control'] == {'type': 'ephemeral'}
    assert 'cache_prefix_chars' not in system


def test_openai_sends_plain_text_and_no_key(monkeypatch):
    sent = _capture(monkeypatch)
    _init(OpenAIDriver(), 'openai').chat_completion(_MESSAGES)
    system, user = sent[0]['messages']
    assert system == {'role': 'system', 'content': _STABLE + _TAIL}
    assert user == {'role': 'user', 'content': 'hola'}


def test_a_refused_mark_is_retried_plain(monkeypatch):
    sent = _capture(monkeypatch, codes=(400, 200))
    out = _init(OpenRouterDriver(), 'openrouter').chat_completion(_MESSAGES)
    assert out['choices'][0]['message']['content'] == 'ok'
    assert len(sent) == 2
    assert isinstance(sent[1]['messages'][0]['content'], str)


_CACHE_USAGE = {
    'input_tokens': 100,
    'cache_creation_input_tokens': 50,
    'cache_read_input_tokens': 200,
}


def test_anthropic_counts_the_cache(monkeypatch):
    import requests

    class _Counted(_Resp):
        def json(self):
            body = super().json()
            body['usage'] = dict(_CACHE_USAGE, output_tokens=20)
            return body

    monkeypatch.setattr(requests, 'post', lambda *a, **k: _Counted())
    usage = _init(AnthropicDriver(), 'anthropic').chat_completion(_MESSAGES)['usage']
    assert usage == {
        'prompt_tokens': 350, 'completion_tokens': 20, 'total_tokens': 370,
        'cached_tokens': 200, 'cache_creation_tokens': 50,
    }


def test_anthropic_stream_counts_the_cache(monkeypatch):
    import json

    import requests

    events = [
        {'type': 'message_start', 'message': {'usage': dict(_CACHE_USAGE, output_tokens=1)}},
        {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': 'ok'}},
        {'type': 'message_delta', 'usage': {'output_tokens': 20}},
    ]

    class _Stream(_Resp):
        def iter_lines(self):
            return [('data: ' + json.dumps(e)).encode() for e in events]

        def close(self):
            pass

    monkeypatch.setattr(requests, 'post', lambda *a, **k: _Stream())
    pieces = list(_init(AnthropicDriver(), 'anthropic').iter_chat(_MESSAGES))
    assert pieces[-1]['usage'] == {
        'prompt_tokens': 350, 'completion_tokens': 20, 'total_tokens': 370,
        'cached_tokens': 200, 'cache_creation_tokens': 50,
    }


def test_anthropic_caches_the_stable_block_only(monkeypatch):
    sent = _capture(monkeypatch)
    _init(AnthropicDriver(), 'anthropic').chat_completion(_MESSAGES)
    first, second = sent[0]['system']
    assert first == {
        'type': 'text', 'text': _STABLE, 'cache_control': {'type': 'ephemeral'},
    }
    assert 'cache_control' not in second
    last = sent[0]['messages'][-1]['content'][-1]
    assert last['cache_control'] == {'type': 'ephemeral'}
