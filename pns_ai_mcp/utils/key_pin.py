# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Temporary key PIN: length, how many days a key list lives, attempts per IP.

The PIN is a short number an admin reads out or sends. An AI Administrator
pastes the key list on AI Users; each person on it gets a PIN that hands
their existing API key to an app, once. The list and its PINs live in Odoo
for a number of days, then they are wiped. The PIN shows on AI Users; the
key it stands for shows nowhere.
"""

DEFAULT_PIN_LENGTH = 8
DEFAULT_PIN_ATTEMPTS = 100
DEFAULT_PIN_BLOCK_HOURS = 1
DEFAULT_PIN_DAYS = 7

PIN_LENGTH_MIN = 4
PIN_LENGTH_MAX = 12

ICP_PIN_LENGTH = 'pns_ai_mcp.key_pin_length'
ICP_PIN_ATTEMPTS = 'pns_ai_mcp.key_pin_attempts'
ICP_PIN_BLOCK_HOURS = 'pns_ai_mcp.key_pin_block_hours'
ICP_PIN_DAYS = 'pns_ai_mcp.key_pin_days'
# When the key list in Odoo stops being valid. System's, not a setting.
ICP_PIN_UNTIL = 'pns_ai_mcp.key_pin_until'


def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def clamp_pin_length(value):
    """Digits in a new PIN. Out of range or empty falls back to 8."""
    number = _as_int(value)
    if number is None or number < PIN_LENGTH_MIN or number > PIN_LENGTH_MAX:
        return DEFAULT_PIN_LENGTH
    return number


def clamp_positive(value, default):
    """A setting that must be at least 1. Empty or lower keeps ``default``."""
    number = _as_int(value)
    if number is None or number < 1:
        return default
    return number


def compact_pin(raw, length):
    """Digits of a PIN typed with or without spaces between groups of four.

    Any space counts (a copied PIN can bring a no-break one). Anything that
    is not only digits and separators is left as it was, so an API key is
    not stripped.
    """
    text = (raw or '').strip()
    if not text:
        return text
    number = _as_int(length) or DEFAULT_PIN_LENGTH
    for ch in text:
        if ch not in '0123456789-' and not ch.isspace():
            return text
    digits = ''.join(ch for ch in text if ch.isdigit())
    if len(digits) == number:
        return digits
    return text


def pin_shaped(raw, length):
    """True when ``raw`` is a PIN attempt: exactly ``length`` digits."""
    if not isinstance(raw, str):
        return False
    text = raw.strip()
    return bool(text) and text.isdigit() and len(text) == length


def failure_starts_block(failures, limit):
    """True once this IP has gone past the allowed PIN failures.

    ``limit`` failures are still answered. The next one starts the block.
    A successful handoff does not increment ``failures``.
    """
    cap = clamp_positive(limit, DEFAULT_PIN_ATTEMPTS)
    try:
        count = int(failures)
    except (TypeError, ValueError):
        return False
    return count > cap


def pin_length(env):
    ICP = env['ir.config_parameter'].sudo()
    return clamp_pin_length(ICP.get_param(ICP_PIN_LENGTH))


def pin_attempts(env):
    ICP = env['ir.config_parameter'].sudo()
    return clamp_positive(ICP.get_param(ICP_PIN_ATTEMPTS), DEFAULT_PIN_ATTEMPTS)


def pin_days(env):
    ICP = env['ir.config_parameter'].sudo()
    return clamp_positive(ICP.get_param(ICP_PIN_DAYS), DEFAULT_PIN_DAYS)


def parse_key_list(text):
    """``{email: key}`` from the pasted list: email, key, name. Name ignored.

    Commas, semicolons or blanks separate. ``#`` lines and rows without an
    email or a key are skipped.
    """
    out = {}
    for line in str(text or '').splitlines():
        raw = line.strip()
        if not raw or raw.startswith('#'):
            continue
        if ',' in raw:
            parts = raw.split(',')
        elif ';' in raw:
            parts = raw.split(';')
        else:
            parts = raw.split()
        if len(parts) < 2:
            continue
        email = parts[0].strip().lower()
        key = parts[1].strip()
        if email and '@' in email and key:
            out[email] = key
    return out


def pin_block_hours(env):
    ICP = env['ir.config_parameter'].sudo()
    return clamp_positive(
        ICP.get_param(ICP_PIN_BLOCK_HOURS), DEFAULT_PIN_BLOCK_HOURS,
    )
