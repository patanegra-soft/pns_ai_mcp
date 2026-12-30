# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The log keeps what the provider really answered."""
from __future__ import annotations

from _load_addon import addon_file, engine_source, load_module

errors = load_module('provider_errors', 'utils', 'provider_errors.py')


def _wrapped(cause):
    try:
        try:
            raise cause
        except Exception as inner:
            raise RuntimeError('The AI provider could not be reached.') from inner
    except RuntimeError as outer:
        return outer


def test_the_original_cause_is_kept_next_to_the_notice():
    text = errors.error_text(_wrapped(ValueError('image exceeds 10 MB maximum')))
    assert text.startswith('The AI provider could not be reached.')
    assert 'ValueError: image exceeds 10 MB maximum' in text


def test_a_cause_without_text_gives_its_class():
    assert '[TimeoutError: TimeoutError]' in errors.error_text(_wrapped(TimeoutError()))


def test_plain_text_and_nothing():
    assert errors.error_text('HTTP 400: bad') == 'HTTP 400: bad'
    assert errors.error_text(None) == ''


def test_what_travels_in_the_url_query_is_not_logged():
    text = errors.error_text('HTTP 401 from https://example.com/v1/chat?key=abc123: no')
    assert 'abc123' not in text
    assert 'https://example.com/v1/chat' in text


def test_the_last_failure_also_leaves_a_row():
    model = addon_file('models', 'ai_execution_engine.py').read_text(encoding='utf-8')
    row = model.split('def _log_provider_failover', 1)[1].split('\n    def ', 1)[0]
    assert 'error_text(error)' in row
    assert 'agent_code, failed_provider, None, last_error' in model
    engine = engine_source()
    assert 'self._log_last_failure(agent_code, failed_provider, last_error)' in engine
    assert 'self._log_last_failure(agent_code, current, exc)' in engine
    assert 'code, failed_provider, None, last_error' in engine
