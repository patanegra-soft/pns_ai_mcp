# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Temporary key PIN: digit shape, the per-IP budget and the key list."""
from __future__ import annotations

from pathlib import Path

from _load_addon import load_module

p = load_module('key_pin', 'utils', 'key_pin.py')
_ROOT = Path(__file__).resolve().parents[1]
_MCP_USER = (
    _ROOT / 'common' / 'models' / 'mcp_user.py'
).read_text(encoding='utf-8')


def test_pin_shaped_is_exact_digits():
    assert p.pin_shaped('12345678', 8)
    assert not p.pin_shaped('1234567', 8)
    assert not p.pin_shaped('12345678a', 8)
    assert not p.pin_shaped('abcdefgh', 8)


def test_one_past_the_budget_starts_the_block():
    assert not p.failure_starts_block(100, 100)
    assert p.failure_starts_block(101, 100)


def test_spaced_groups_are_the_same_pin():
    assert p.compact_pin('1234 5678', 8) == '12345678'
    assert p.compact_pin('12345678', 8) == '12345678'
    assert p.compact_pin('1234\u00a05678', 8) == '12345678'
    assert p.compact_pin('12 34\u202f56-78', 8) == '12345678'
    assert p.compact_pin('abcd-efgh-ijkl', 8) == 'abcd-efgh-ijkl'


def test_length_out_of_range_stays_eight():
    assert p.clamp_pin_length('') == 8
    assert p.clamp_pin_length(3) == 8
    assert p.clamp_pin_length(8) == 8
    assert p.clamp_pin_length(12) == 12


def test_key_list_rows_are_email_and_key():
    rows = p.parse_key_list(
        '# list\n'
        'Ana@Example.com, key-a, Ana\n'
        'luis@example.com;key-b\n'
        'eva@example.com key-c\n'
        'no-email, key-d\n'
        'solo@example.com\n'
    )
    assert rows == {
        'ana@example.com': 'key-a',
        'luis@example.com': 'key-b',
        'eva@example.com': 'key-c',
    }


def test_the_key_behind_a_pin_is_not_a_field():
    """The PIN is a field AI Administrators see; the key it hands is not."""
    assert 'key_pin = fields.Char' in _MCP_USER
    assert 'key_pin_key = fields' not in _MCP_USER
    assert 'ADD COLUMN IF NOT EXISTS key_pin_key' in _MCP_USER
    assert "'key_pin',  # a few days' PIN" in _MCP_USER
    # The link is the app's column, not the engine's.
    assert 'key_pin_link' not in _MCP_USER


def test_a_pin_accredits_nothing():
    assert "_enroll" not in _MCP_USER
    grant = (_ROOT / 'common' / 'models' / 'ai_grant.py').read_text(encoding='utf-8')
    assert "origin == 'pin'" not in grant
    assert 'def _holder_of' not in grant