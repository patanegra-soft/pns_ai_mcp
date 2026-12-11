# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""The pending plan a new proposal repeats, so no second toast is born.

Same user, same chat session, same steps, still waiting and not expired.
"""

from .module_update_heal import steps_fingerprint

TWIN_LOOKBACK = 15


def _session(value):
    try:
        return int(value) if value else None
    except (TypeError, ValueError):
        return None


def pending_twin(env, steps, session_ref, now):
    """``(operation, operation_data)`` of the twin, or ``(None, None)``."""
    fp = steps_fingerprint(steps)
    session = _session(session_ref)
    waiting = env['ai.safe.operation'].sudo().search([
        ('user_id', '=', env.uid),
        ('status', '=', 'pending'),
        ('executed', '=', False),
        ('expires_at', '>', now),
    ], order='id desc', limit=TWIN_LOOKBACK)
    for twin in waiting:
        data = twin.get_operation_data() or {}
        if steps_fingerprint(data.get('plan_steps')) != fp:
            continue
        if _session(data.get('ai_session_ref')) != session:
            continue
        return twin, data
    return None, None
