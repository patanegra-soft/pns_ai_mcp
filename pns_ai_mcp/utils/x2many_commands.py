# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""A plan value for a many2many / one2many must be a list of commands.

Odoo reads a bare list of ids (``[5]``) as "these and nothing else": every
other link is dropped. A plan that meant "add 5" would wipe the rest, so the
plan is refused and the message teaches the commands. It is not rewritten:
add and replace are both plausible readings.
"""

X2MANY_TYPES = ('many2many', 'one2many')


def x2many_names(fields):
    """Names of the x2many columns in a ``Model._fields`` mapping."""
    return {
        name for name, field in (fields or {}).items()
        if getattr(field, 'type', None) in X2MANY_TYPES
    }


def _is_command(item):
    return isinstance(item, (list, tuple)) and bool(item) and isinstance(item[0], int)


def bare_x2many_error(values, x2many):
    """Teaching message for the first x2many field given a bare list, or ``None``."""
    if not isinstance(values, dict):
        return None
    for name in sorted(values):
        value = values[name]
        if name not in x2many or not isinstance(value, (list, tuple)):
            continue
        if value and all(_is_command(item) for item in value):
            continue
        return (
            "%s gets a bare list (%s). On a many2many or one2many that "
            "REPLACES every existing link. Send commands instead: add "
            "[[4, id]], remove the link [[3, id]], replace on purpose "
            "[[6, 0, [ids]]], clear [[5, 0, 0]], new line [[0, 0, {...}]]."
            % (name, list(value)[:5])
        )
    return None
