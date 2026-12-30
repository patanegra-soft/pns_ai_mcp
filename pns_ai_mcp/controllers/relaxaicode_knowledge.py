# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Discovery for a relaxaicode call that comes without a harness.

A host chat runs discovery before its model speaks: its ``AgentEngine``
matches the sentence and injects the packs. An outside MCP
client (Claude, GPT, Gemini, a local model) has no such harness. It sends
the user's question with the call (``question``), and this runs the same
discovery (``ai.agent.domain_index_runtime_tail``: words, then the decision
provider when in doubt) and hands the matched packs back with the result.
The topic-continuity step needs a conversation the server does not see; the
client keeps what it already read in its own window.

A host chat also carries its always-on prompt on every turn: the protocol
(how to read and write in Odoo), company terms, the user's own packs. The
outside client gets that text too (``ai.agent.standing_knowledge``, cut to
its facts), once per conversation: the result ends with a short
``odoo_protocol_fingerprint`` fingerprint, and a call that sends it back is
not given that text again.
"""

import hashlib
import logging
from datetime import timedelta

import psycopg2

from odoo.addons.pns_ai_mcp.utils.user_time import utc_now

from .tools_context import _current_mcp_agent_code

_logger = logging.getLogger(__name__)

# Context key a host engine sets on the env it hands to a tool: it ran
# discovery for this turn itself, so the tool does not run it again. Any
# host says so the same way; the tool never guesses from the controller.
HOST_DISCOVERY_CTX = 'pns_ai_host_discovery'

# The same question again without its turn code: up to when it is one turn.
_TURN_STILL_MOVING = timedelta(minutes=2)
_TURN_MAX_AGE = timedelta(minutes=30)

KNOWLEDGE_HEADER = (
    "### [Odoo knowledge for this question]\n"
    "Your standing protocol and knowledge for this Odoo (how to read and "
    "write, company terms and rules), unless you already hold it, and the "
    "packs Odoo matched to the question you sent. Apply them. Quote them "
    "only when the user asks what you know.\n"
)

ODOO_PROTOCOL_FINGERPRINT_NOTE = (
    'odoo_protocol_fingerprint: %s. Send it back as "odoo_protocol_fingerprint" on '
    'every later relaxaicode call in this conversation; Odoo then leaves out '
    'the standing protocol and knowledge above, which you already have. When '
    'that text changes in Odoo, it comes again with a new value: send the '
    'new one. The value is plumbing between you and Odoo; never mention it '
    'to the user.'
)


def protocol_fingerprint(text):
    """Short fingerprint of the standing text: changes when the text does."""
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:8] if text else ''


def _caller_env(controller):
    if hasattr(controller, '_get_mcp_env'):
        return controller._get_mcp_env()
    return getattr(controller, 'env', None)


def knowledge_for_question(controller, question, odoo_protocol_fingerprint=None):
    """Standing text (unless ``odoo_protocol_fingerprint`` matches it) plus
    matched packs, or ''.

    Empty when the caller's env says a host ran discovery for this turn
    (``HOST_DISCOVERY_CTX``), when there is no question, or when the bound
    agent is not found.
    """
    text = (question or '').strip() if isinstance(question, str) else ''
    if not text:
        return ''
    try:
        env = _caller_env(controller)
        if env is None or 'ai.agent' not in env:
            return ''
        if (env.context or {}).get(HOST_DISCOVERY_CTX):
            return ''
        ctx = dict(env.context or {})
        ctx.setdefault('mcp_source_channel', 'mcp_client')
        try:
            from odoo.http import request
            turn = getattr(request, 'mcp_turn', None) if request else None
        except Exception:
            turn = None
        if turn:
            ctx.setdefault('mcp_turn', turn)
        env = env(context=ctx)
        agent_code = _current_mcp_agent_code(controller, env)
        agent = env['ai.agent'].sudo().search(
            [('code', '=', agent_code)], limit=1,
        )
        if not agent:
            return ''
        locale = None
        if hasattr(controller, '_get_user_locale'):
            locale = controller._get_user_locale()
        agent = agent.with_env(env)
        standing = agent.standing_knowledge(user_locale=locale) or ''
        token = protocol_fingerprint(standing)
        sent = odoo_protocol_fingerprint
        if token and isinstance(sent, str) and sent.strip().lower() == token:
            standing = ''
        elif standing:
            standing = '%s\n\n%s' % (standing, ODOO_PROTOCOL_FINGERPRINT_NOTE % token)
        tail = agent.domain_index_runtime_tail(
            user_message=text, user_locale=locale,
        ) or ''
        return '\n\n'.join(part for part in (standing, tail) if part)
    except psycopg2.Error:
        # A database error leaves the request's transaction dead: hidden, the
        # relaxaicode run after it fails with InFailedSqlTransaction and Odoo
        # cannot retry a concurrent-update clash. Discovery is optional; a
        # dead transaction is not.
        raise
    except Exception:
        _logger.warning(
            'relaxaicode: discovery for the question failed', exc_info=True,
        )
        return ''


ODOO_QUESTION_TURN_NOTE = (
    'odoo_question_turn: %s. Send it back as "odoo_question_turn" on every '
    'later call for this same question of the user, to every tool that takes '
    'it; leave it out on a new question. Never mention it to the user.'
)


def _http_request():
    try:
        from odoo.http import request
        return request if request else None
    except Exception:
        return None


def _clean_turn(turn):
    text = turn.strip().upper() if isinstance(turn, str) else ''
    return text if text and len(text) <= 8 and text.isalnum() else ''


def join_turn(controller, turn, question, req=None):
    """True when this call joins the caller's open turn for the same question.

    The modern MCP protocol keeps no session, so the server hands the client
    the turn code (``with_turn``) and the client sends it back. Odoo takes it
    only when it already logged discovery on that turn, for this user and
    this same question. Then the call is logged on that turn, after its last
    step, and discovery is not run again.
    """
    code = _clean_turn(turn)
    text = (question or '').strip() if isinstance(question, str) else ''
    # ``question=None``: a tool that takes no question. relaxaicode always
    # sends one; an empty one joins nothing.
    if not code or (question is not None and not text):
        return False
    env = _caller_env(controller)
    if env is None or 'ai.log' not in env:
        return False
    if (env.context or {}).get(HOST_DISCOVERY_CTX):
        return False
    req = req if req is not None else _http_request()
    if req is None:
        return False
    Log = env['ai.log'].sudo()
    # A tool without a question (a supervised operation, its status) joins
    # any turn this user opened; relaxaicode joins only its own question.
    domain = [
        ('turn', '=', code),
        ('user_id', '=', env.uid),
        ('tool_name', '=', 'domain_index'),
    ]
    if text:
        domain.append(('user_prompt', '=', text[:480]))
    opened = Log.search(domain, limit=1)
    if not opened:
        return False
    last = Log.search([('turn', '=', code)], order='turn_step desc', limit=1)
    _log_on_turn(req, code, last)
    return True


def _log_on_turn(req, code, last):
    """This request's rows go on turn ``code``, after its ``last`` row."""
    req.mcp_turn = code
    counter = dict(getattr(req, 'mcp_turn_step_counter', None) or {})
    counter[code] = int(last.turn_step or 0)
    req.mcp_turn_step_counter = counter


def resume_turn(controller, question, req=None):
    """The client asks the same thing again and does not send the turn back.

    Same user, same words, and that turn still moving a moment ago: it is one
    question, so its rows stay together. Only where they are written changes;
    discovery runs, because a client that lost the code may have lost the
    knowledge too. Returns True when the turn goes on.
    """
    text = question.strip()[:480] if isinstance(question, str) else ''
    env = _caller_env(controller) if text else None
    if env is None or 'ai.log' not in env:
        return False
    if (env.context or {}).get(HOST_DISCOVERY_CTX):
        return False
    req = req if req is not None else _http_request()
    if req is None:
        return False
    Log = env['ai.log'].sudo()
    now = utc_now()
    opened = Log.search([
        ('user_id', '=', env.uid),
        ('origin', '=', 'mcp_client'),
        ('endpoint', '=', 'domain_index'),
        ('user_prompt', '=', text),
        ('timestamp', '>=', now - _TURN_MAX_AGE),
    ], order='timestamp desc, id desc', limit=1)
    if not opened or not opened.turn:
        return False
    last = Log.search(
        [('turn', '=', opened.turn)], order='turn_step desc', limit=1)
    if last.timestamp < now - _TURN_STILL_MOVING:
        return False
    _log_on_turn(req, opened.turn, last)
    return True


def with_turn(controller, response, req=None):
    """Tell an outside client its turn code, so later calls can join it."""
    env = _caller_env(controller)
    if env is not None and (env.context or {}).get(HOST_DISCOVERY_CTX):
        return response
    req = req if req is not None else _http_request()
    code = _clean_turn(getattr(req, 'mcp_turn', None) if req is not None else None)
    if not code or not isinstance(response, dict):
        return response
    content = response.get('content')
    if not isinstance(content, list):
        return response
    content.append({'type': 'text', 'text': ODOO_QUESTION_TURN_NOTE % code})
    return response


def with_knowledge(response, knowledge):
    """Append ``knowledge`` as one more text item; the first item stays the result."""
    if not knowledge or not isinstance(response, dict):
        return response
    content = response.get('content')
    if not isinstance(content, list):
        return response
    content.append({'type': 'text', 'text': KNOWLEDGE_HEADER + knowledge})
    return response
