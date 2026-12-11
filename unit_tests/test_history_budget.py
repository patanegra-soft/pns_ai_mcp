# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The history trim counts everything that follows it in the turn."""
from __future__ import annotations

from _load_addon import load_module

m = load_module('engine_turn_messages', 'utils', 'engine_turn_messages.py')


class _Engine(m.TurnMessagesMixin):
    _gen_max_tokens = 1000


def _history(turns, chars):
    out = []
    for i in range(turns):
        out.append({'role': 'user', 'content': 'q%d ' % i + 'x' * chars})
        out.append({'role': 'assistant', 'content': 'a%d ' % i + 'y' * chars})
    return out


def test_this_turns_hints_and_screen_shrink_the_history():
    engine = _Engine()
    history = _history(10, 400)
    user = [{'role': 'user', 'content': 'hola'}]
    alone = engine._fit_history_to_context('sys', history, user, None, 4000)
    hinted = engine._fit_history_to_context(
        'sys', history,
        [{'role': 'user', 'content': 'z' * 4000}] + user,
        None, 4000,
    )
    assert len(hinted) < len(alone)
    assert hinted == history[-len(hinted):]


def test_a_picture_counts_by_piece_not_by_base64():
    engine = _Engine()
    picture = {'type': 'image_url', 'image_url': {
        'url': 'data:image/png;base64,' + 'A' * 400_000,
    }}
    msg = {'role': 'user', 'content': [{'type': 'text', 'text': 'mira'}, picture]}
    assert engine._message_tokens(msg) == m.IMAGE_TOKENS + engine._estimate_tokens('mira')
    history = _history(3, 400)
    kept = engine._fit_history_to_context('sys', history, [msg], None, 8000)
    assert kept == history


def test_the_kept_history_starts_with_a_user_turn():
    engine = _Engine()
    history = _history(6, 400)
    kept = engine._fit_history_to_context(
        'sys', history, [{'role': 'user', 'content': 'hola'}], None, 2100,
    )
    assert kept and kept[0]['role'] == 'user'
