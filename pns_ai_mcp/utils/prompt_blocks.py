# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Sections of the system prompt that only serve a turn with a capability.

A context wraps them in ``<when fact="…">…</when>``. The facts come from the
turn (its tools, the user's groups, the API catalogue, who runs the turn),
never from words of the sentence. ``fact`` may name several facts, all of
which must hold, and ``!fact`` asks for a false one: ``plan !host`` is a
writer whose turn is run by its own client.

``host`` says Odoo's engine runs the turn (a chat inside Odoo): it keeps the
history, paints the answer, shows the Confirm toast. A client that runs its
own turn and calls the tools from outside does not have those; it reads
the ``!host`` sections instead.

The agent cache keeps the whole text; the turn drops the sections whose
facts do not hold and unwraps the rest, in the order of the source, so the
core stays a common prefix for the provider cache.

Decision: docs/decisions/prompt_invariantes.md.
"""

import logging
import re

_logger = logging.getLogger(__name__)

# What the engine publishes. A fact named in a context and missing here
# keeps its section (a rule is never lost by mistake) and logs a warning.
FACTS = ('plan', 'system_actions', 'external_api', 'fetch', 'host')

GROUP_AI_ADMIN = 'pns_ai_mcp.group_ai_admin'
GROUP_AI_EXTERNAL_URL = 'pns_ai_mcp.group_ai_external_url'

_WHEN_RE = re.compile(
    r'[ \t]*<when\s+fact="([^"]*)"\s*>[ \t]*\n?(.*?)[ \t]*</when>[ \t]*\n?',
    re.S,
)


def _tool_name(tool):
    tool = tool or {}
    return (tool.get('function') or {}).get('name') or tool.get('name')


def turn_facts(env, tools, api_catalogue='', host=True):
    """The facts of this turn, every one of ``FACTS``, as booleans.

    ``tools`` is the turn's tool schema; ``api_catalogue`` the injected
    block of external API servers (empty when there is none). ``host`` is
    True when Odoo's engine runs the turn.
    """
    names = {_tool_name(tool) for tool in tools or ()}
    user = env.user
    return {
        'plan': 'safe_plan_request' in names,
        'system_actions': bool(user.has_group(GROUP_AI_ADMIN)),
        'external_api': bool((api_catalogue or '').strip()),
        'fetch': bool(user.has_group(GROUP_AI_EXTERNAL_URL)),
        'host': bool(host),
    }


def user_facts(env, host=False):
    """``turn_facts`` for a caller outside a chat turn (MCP prompts/get, get_context).

    ``host`` is False for a client that runs its own turn; a tool called
    from inside an engine turn passes True.
    """
    from ..controllers.mcp_decorators import get_registered_tools, tool_visible_to

    tools = [
        {'name': name} for name, tool in get_registered_tools().items()
        if tool_visible_to(tool, env.user)
    ]
    catalogue = ''
    if 'ai.api.server' in env:
        try:
            catalogue = env['ai.api.server'].get_servers_prompt_block()
        except Exception:
            _logger.debug('prompt_blocks: API catalogue unavailable', exc_info=True)
    return turn_facts(env, tools, catalogue, host=host)


def select_blocks(content, facts):
    """``(text, blocks)``: the text for this turn and what it kept.

    ``blocks`` is ``{'on': [...], 'off': [...], 'chars': N}`` with the
    section labels (``plan``, ``plan !host``) in source order, plus
    ``'unknown'`` when a section named a fact the engine does not publish
    (that fact holds, with a warning).
    """
    on, off, unknown = [], [], []

    def _note(bucket, fact):
        if fact not in bucket:
            bucket.append(fact)

    def _choose(match):
        label = ' '.join(match.group(1).split())
        body = match.group(2)
        holds = True
        for token in label.split(' '):
            name = token.lstrip('!')
            if name not in facts:
                # A rule is never lost by mistake: an unknown fact holds.
                _note(unknown, name)
                continue
            wanted = not token.startswith('!')
            if bool(facts[name]) != wanted:
                holds = False
        if holds:
            _note(on, label)
            return body
        _note(off, label)
        return ''

    text = _WHEN_RE.sub(_choose, content or '')
    blocks = {'on': on, 'off': off, 'chars': len(text)}
    if unknown:
        _logger.warning(
            'prompt_blocks: unknown fact(s) %s kept their sections', unknown,
        )
        blocks['unknown'] = unknown
    return text, blocks
