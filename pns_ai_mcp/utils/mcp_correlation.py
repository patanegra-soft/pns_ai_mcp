# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Turn id and step counter for MCP log threading."""

import random
import re
import string
import threading
from collections import OrderedDict

_TURN_CHARS = string.ascii_uppercase + string.digits
_TURN_BODY = 6
_TURN_MAX = 8
# A turn code as a person types it: six characters with letters and digits
# (so a word or a date is not taken for one), or the four of before.
# ``-3`` names a step. The chat screens carry the same pattern.
_TURN_CODE_RE = re.compile(
    r'^((?=[A-Za-z]*\d)(?=\d*[A-Za-z])[A-Za-z0-9]{6}|[A-Za-z0-9]{4})(?:-\d+)?$'
)

# Last step written per turn, in this process. The engine and the work it
# starts (a tool, a side model call in a job thread) share no HTTP request,
# so they count here to keep one order on the turn.
_TURN_STEPS = OrderedDict()
_TURN_STEPS_LOCK = threading.Lock()
_TURN_STEPS_KEEP = 2000


def open_turn_steps(turn_id):
    """A turn starts: its steps count from 1 again."""
    if not turn_id:
        return
    with _TURN_STEPS_LOCK:
        _TURN_STEPS[turn_id] = 0
        _TURN_STEPS.move_to_end(turn_id)
        while len(_TURN_STEPS) > _TURN_STEPS_KEEP:
            _TURN_STEPS.popitem(last=False)


def claim_turn_step(turn_id, seed=None, floor=0):
    """Next step of ``turn_id``.

    ``seed()`` returns the last step already stored, for a turn this
    process has not counted yet. ``floor``: a step the caller already
    knows was used (a joined turn); the next one comes after it.
    """
    if not turn_id:
        return None
    with _TURN_STEPS_LOCK:
        known = turn_id in _TURN_STEPS
    start = 0
    if not known and seed is not None:
        try:
            start = int(seed() or 0)
        except Exception:
            start = 0
    with _TURN_STEPS_LOCK:
        step = max(_TURN_STEPS.get(turn_id, start), int(floor or 0)) + 1
        _TURN_STEPS[turn_id] = step
        _TURN_STEPS.move_to_end(turn_id)
        while len(_TURN_STEPS) > _TURN_STEPS_KEEP:
            _TURN_STEPS.popitem(last=False)
    return step


def _clean_prefix(prefix):
    raw = ''.join(
        ch for ch in str(prefix or '').upper() if ch.isalnum()
    )
    return raw[:_TURN_MAX - _TURN_BODY]


def turn_code(text):
    """The turn code in ``text`` (``K7Q2MA``, or a step ``K7Q2MA-3``), or ''."""
    found = _TURN_CODE_RE.match((text or '').strip())
    return found.group(1).upper() if found else ''


# ``system`` rows that are steps of a question: its discovery, and a call that
# failed before it reached the tool.
QUESTION_SYSTEM_STEPS = ('domain_index', 'tools/call')


def is_protocol(primitive, endpoint):
    """An MCP client connecting (discover, lists): no step of any question."""
    return primitive == 'system' and endpoint not in QUESTION_SYSTEM_STEPS


def new_turn_id(prefix=''):
    """One algorithm for every host.

    Six characters: with four, two turns of a busy log could share one.
    A host that passes no prefix gets the bare code. Others
    pass a short prefix so a walkie turn cannot group with a chat chip.
    Stored ``ai.log.turn`` is at most 8 chars.
    """
    head = _clean_prefix(prefix)
    body = ''
    while not turn_code(body):
        body = ''.join(random.choices(_TURN_CHARS, k=_TURN_BODY))
    return (head + body)[:_TURN_MAX]


def start_new_turn(req, prefix=''):
    """Start a new conversation turn. A host may pass its own prefix."""
    req.mcp_turn = new_turn_id(prefix=prefix)
    req.mcp_turn_step_counter = {}
    return req.mcp_turn


def ensure_turn(req):
    if not getattr(req, 'mcp_turn', None):
        prefix = getattr(req, 'mcp_turn_prefix', None) or ''
        try:
            req.mcp_turn = new_turn_id(prefix=prefix)
        except TypeError:
            req.mcp_turn = new_turn_id()
    if not getattr(req, 'mcp_turn_step_counter', None):
        req.mcp_turn_step_counter = {}
    return req.mcp_turn


def next_turn_step(req, turn_id=None):
    """Next step of an MCP request's turn, from the count the engine shares:
    discovery (logged by the engine) and the tool row after it never get
    the same step."""
    tid = turn_id or ensure_turn(req)
    counter = req.mcp_turn_step_counter
    counter[tid] = claim_turn_step(tid, floor=counter.get(tid, 0))
    return counter[tid]


def bind_session_turn(req, session):
    """Reuse turn id from an MCP SSE / Streamable HTTP session."""
    if not session:
        return ensure_turn(req)
    req.mcp_turn = session.turn
    if not getattr(req, 'mcp_turn_step_counter', None):
        req.mcp_turn_step_counter = {}
    counter = req.mcp_turn_step_counter
    counter[session.turn] = session.turn_step
    return session.turn


def next_turn_step_for_session(req, session):
    tid = bind_session_turn(req, session)
    if session is not None:
        session.turn_step += 1
        req.mcp_turn_step_counter[tid] = session.turn_step
        return session.turn_step
    return next_turn_step(req, tid)
