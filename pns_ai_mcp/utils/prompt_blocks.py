# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Sections of the system prompt that only serve a turn with a capability.

A context wraps them in ``<when fact="…">…</when>``. The facts come from the
turn (its tools, the user's groups, the API catalogue), never from words of
the sentence. The agent cache keeps the whole text; the turn drops the
sections whose fact is false and unwraps the rest, in the order of the
source, so the core stays a common prefix for the provider cache.

Decision: docs/decisions/prompt_invariantes.md.
"""

import logging
import re

_logger = logging.getLogger(__name__)

# What the engine publishes. A fact named in a context and missing here
# keeps its section (a rule is never lost by mistake) and logs a warning.
FACTS = ('plan', 'system_actions', 'external_api', 'fetch')

GROUP_AI_ADMIN = 'pns_ai_mcp.group_ai_admin'
GROUP_AI_EXTERNAL_URL = 'pns_ai_mcp.group_ai_external_url'

_WHEN_RE = re.compile(
    r'[ \t]*<when\s+fact="([^"]*)"\s*>[ \t]*\n?(.*?)[ \t]*</when>[ \t]*\n?',
    re.S,
)


def _tool_name(tool):
    tool = tool or {}
    return (tool.get('function') or {}).get('name') or tool.get('name')


def turn_facts(env, tools, api_catalogue=''):
    """The facts of this turn, every one of ``FACTS``, as booleans.

    ``tools`` is the turn's tool schema; ``api_catalogue`` the injected
    block of external API servers (empty when there is none).
    """
    names = {_tool_name(tool) for tool in tools or ()}
    user = env.user
    return {
        'plan': 'safe_plan_request' in names,
        'system_actions': bool(user.has_group(GROUP_AI_ADMIN)),
        'external_api': bool((api_catalogue or '').strip()),
        'fetch': bool(user.has_group(GROUP_AI_EXTERNAL_URL)),
    }


def user_facts(env):
    """``turn_facts`` for a caller outside a chat turn (MCP prompts/get, get_context)."""
    from ..controllers.mcp_decorators import get_registered_tools, tool_visible_to

    tools = [
        {'name': name} for name, tool in get_registered_tools().items()
        if tool_visible_to(tool, env.user)
    ]
    catalogue = ''
    if 'ai.api.server' in env:
        try:
            catalogue = env['ai.api.server'].get_tools_prompt_block()
        except Exception:
            _logger.debug('prompt_blocks: API catalogue unavailable', exc_info=True)
    return turn_facts(env, tools, catalogue)


def select_blocks(content, facts):
    """``(text, blocks)``: the text for this turn and what it kept.

    ``blocks`` is ``{'on': [...], 'off': [...], 'chars': N}`` with the facts
    in source order, plus ``'unknown'`` when a section named a fact the
    engine does not publish (kept, with a warning).
    """
    on, off, unknown = [], [], []

    def _note(bucket, fact):
        if fact not in bucket:
            bucket.append(fact)

    def _choose(match):
        fact = match.group(1).strip()
        body = match.group(2)
        if fact not in facts:
            _note(unknown, fact)
            return body
        if facts[fact]:
            _note(on, fact)
            return body
        _note(off, fact)
        return ''

    text = _WHEN_RE.sub(_choose, content or '')
    blocks = {'on': on, 'off': off, 'chars': len(text)}
    if unknown:
        _logger.warning(
            'prompt_blocks: unknown fact(s) %s kept their sections', unknown,
        )
        blocks['unknown'] = unknown
    return text, blocks
