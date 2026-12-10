# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A finished reply sent back for a tool comes back when no tool follows."""
from __future__ import annotations

import logging
import textwrap
from pathlib import Path
from types import SimpleNamespace

from _load_addon import load_module

text = load_module('agent_stream_text', 'utils', 'agent_stream_text.py')
_CLOSE = (Path(__file__).resolve().parents[1] / 'common' / 'utils'
          / 'engine_turn_close.py').read_text(encoding='utf-8')


def _take():
    src = _CLOSE.split('    def _tool_loop_take_bounced_reply', 1)[1]
    src = 'def _tool_loop_take_bounced_reply' + src.split('\n    def ', 1)[0]
    ns = {'_logger': logging.getLogger(__name__)}
    exec(textwrap.dedent('    ' + src), ns)
    return ns['_tool_loop_take_bounced_reply']


def test_finished_prose_is_a_finished_reply():
    reply = 'Puedo ayudarte con roles, permisos y personas. ¿Qué quieres revisar?'
    assert text.is_finished_reply(reply, ['relaxaicode'], [])


def test_tease_progress_and_echo_are_not():
    assert not text.is_finished_reply('Voy a usar relaxaicode ahora', ['relaxaicode'], [])
    assert not text.is_finished_reply('Buscando las facturas', [], [])
    old = 'Soy el asistente de ACME y puedo leer y proponer cambios en Odoo.'
    assert not text.is_finished_reply(old, [], [old])
    assert not text.is_finished_reply('', [], [])


def test_second_round_without_tool_gives_the_first_back():
    take = _take()
    first = 'Primera respuesta completa.'
    messages = [
        {'role': 'system', 'content': 's'},
        {'role': 'user', 'content': 'u'},
        {'role': 'assistant', 'content': first},
        {'role': 'user', 'content': 'STOP: nudge'},
    ]
    turn = SimpleNamespace(no_tool_bounce=(1, 2, first))
    assert take(None, turn, messages, 2) == first
    assert messages == [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'u'}]
    assert turn.no_tool_bounce is None


def test_a_later_round_keeps_its_own_answer():
    take = _take()
    messages = [{'role': 'assistant', 'content': 'a'}, {'role': 'user', 'content': 'n'}]
    turn = SimpleNamespace(no_tool_bounce=(1, 0, 'a'))
    assert take(None, turn, messages, 3) == ''
    assert len(messages) == 2
    assert take(None, SimpleNamespace(no_tool_bounce=None), messages, 2) == ''
