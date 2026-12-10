# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""An AccessError in a chat turn goes back to the model once; the next one stops."""
from __future__ import annotations

from _load_addon import addon_file, load_module

ux = load_module('error_ux', 'utils', 'error_ux.py')

_RAW = (
    "ERROR (-32603): No puedes ingresar a los registros 'Grupo de cuenta' "
    "(account.group)" + ux.ACCESS_DENIED_RETRY_HINT + "\n"
    'Details: {\n  "error_type": "AccessError"\n}'
)


def test_hint_tells_the_model_to_answer_without_the_model():
    hint = ux.ACCESS_DENIED_RETRY_HINT
    assert 'once more without that model' in hint
    assert 'do not reach it through another model' in hint
    assert 'which part is missing' in hint


def test_the_hint_never_reaches_the_person():
    msg, is_perm = ux.humanize_exhausted_tool_error(_RAW)
    assert is_perm
    assert '[HINT]' not in msg
    assert 'Details' not in msg
    assert msg.startswith('No puedes ingresar')


def test_failures_retry_only_when_the_turn_still_may():
    src = addon_file('controllers', 'relaxaicode_failures.py').read_text(encoding='utf-8')
    secret = src.index('is_secret_read_denial(error_msg)')
    retry = src.index("getattr(controller, 'access_retry_left', False)")
    stop = src.index('# ACL / business denials')
    # A secret column is a code fix first; the ACL stop stays last.
    assert secret < retry < stop
    branch = src[retry:stop]
    assert 'retryable=True' in branch
    assert "error_response['__access_denied__'] = True" in branch
    assert 'ACCESS_DENIED_RETRY_HINT' in branch


def test_engine_spends_the_retry_once_per_turn():
    loop = addon_file('utils', 'engine_tool_loop.py').read_text(encoding='utf-8')
    assert "'access_retried'," in loop
    assert 'self.access_retried = False' in loop
    run = addon_file('utils', 'engine_tool_run.py').read_text(encoding='utf-8')
    assert '_ctl.access_retry_left = not turn.access_retried' in run
    assert "if result.get('__access_denied__'):\n                turn.access_retried = True" in run
