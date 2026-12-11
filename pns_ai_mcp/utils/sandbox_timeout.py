# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""How long one SQL statement of relaxaicode may run before PostgreSQL stops it.

System parameter in seconds (decimals allowed); 0 turns the limit off. A
Python loop that runs no SQL is not stopped here: the worker limits cut it.
"""

STATEMENT_TIMEOUT_PARAM = 'pns_ai_mcp.relaxaicode_statement_timeout'
DEFAULT_STATEMENT_TIMEOUT = 60

STATEMENT_TIMEOUT_HINT = (
    ' The query ran longer than the read limit and the database stopped it. '
    'Narrow it before retrying: filter by date or state, add a limit, or '
    'aggregate with read_group instead of reading every row.'
)


def statement_timeout_ms(raw):
    """Milliseconds for ``SET LOCAL statement_timeout`` from the parameter value."""
    if raw in (None, False, ''):
        seconds = DEFAULT_STATEMENT_TIMEOUT
    else:
        try:
            seconds = float(raw)
        except (TypeError, ValueError):
            seconds = DEFAULT_STATEMENT_TIMEOUT
    return max(0, int(seconds * 1000))


def is_statement_timeout(exc):
    """True when PostgreSQL cancelled the statement (SQLSTATE 57014)."""
    return getattr(exc, 'pgcode', None) == '57014'
