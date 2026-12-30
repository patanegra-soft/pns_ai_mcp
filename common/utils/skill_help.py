# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Deterministic slash help cards (no LLM, no business literals)."""
from __future__ import annotations

import json

ARGS_POLICIES = ('default', 'ask', 'none')


def _label(text, lang=None):
    """English msgid; wrap with Odoo ``_`` when the registry is present.

    ``_`` looks for the language in the frame that calls it, and a function
    outside a model has none: ``context`` is that language, read by name.
    """
    context = {'lang': lang or 'en_US'}  # noqa: F841
    try:
        from odoo import _
        return _(text)
    except ImportError:
        return text


def normalize_args_policy(value, *, has_params=False):
    """Return default|ask|none. Unknown/empty → default (empty runs)."""
    raw = (value or '').strip().lower()
    if raw in ARGS_POLICIES:
        return raw
    return 'default'


def _schema_rows(schema_txt):
    raw = (schema_txt or '').strip()
    if not raw:
        return []
    try:
        schema = json.loads(raw)
    except Exception:
        return []
    if not isinstance(schema, dict):
        return []
    rows = []
    for key, spec in schema.items():
        spec = spec if isinstance(spec, dict) else {}
        default = spec.get('default')
        if default is None:
            default = ''
        rows.append({
            'name': str(key),
            'label': str(spec.get('label') or key),
            'type': str(spec.get('type') or 'string'),
            'desc': str(
                spec.get('desc') or spec.get('description') or ''
            ),
            'default': default if default == '' else str(default),
            'required': bool(spec.get('required')),
        })
    return rows


def _owner_line(meta, lang=None):
    kind = (meta.get('owner_kind') or '').strip().lower()
    name = (meta.get('owner_name') or '').strip()
    if kind == 'user' and name:
        return name
    return _label('Common', lang)


def _example_slashes(code, hint, policy):
    """One ``/code …`` line per ``arg_hint`` piece (``|`` separates cases)."""
    lines = []
    seen = set()

    def add(token):
        token = (token or '').strip()
        line = ('/%s %s' % (code, token)).rstrip() if token else '/%s' % code
        if line in seen:
            return
        seen.add(line)
        lines.append(line)

    if policy == 'default':
        add('')
    for part in (hint or '').split('|'):
        add(part)
    return lines


def skill_reject_summary(code, trace, missing=False):
    """One line for the log (English): why the arguments were turned away."""
    trace = trace or {}
    refused = ', '.join(
        '%s=%r' % (row['param'], row['value'])
        for row in trace.get('refused') or []
    )
    if missing:
        why = 'a required parameter is missing'
    elif refused:
        why = 'refused %s' % refused
    elif not trace.get('parser_called'):
        why = 'Parser not called: %s' % (trace.get('why_not') or 'unknown')
    elif not trace.get('provider'):
        why = 'no usable reply from %s' % ', '.join(trace.get('tried') or [])
    else:
        why = 'the Parser found no parameter in it'
    return 'Skill args rejected (%s): %s' % (code, why)


def valid_example(meta):
    """The first ``/code …`` of the hint that can be typed as it is, or ''.

    Help tokens are not an example, and neither is a placeholder.
    """
    try:
        from .skill_dates import skill_args_are_help
    except ImportError:
        from skill_dates import skill_args_are_help
    meta = meta or {}
    code = (meta.get('code') or '').strip()
    policy = normalize_args_policy(meta.get('args_policy'))
    for part in (meta.get('arg_hint') or '').replace('·', '|').split('|'):
        token = part.strip()
        words = token.split()
        # Several words with no figure and no ``key=`` describe what to
        # write («customer name, VAT or email»); they are not it.
        if len(words) > 1 and not any(c.isdigit() or c == '=' for c in token):
            continue
        if not words or skill_args_are_help(words[0]):
            continue
        if any(mark in token for mark in '[]<>…') or '...' in token:
            continue
        return '/%s %s' % (code, token)
    return '/%s' % code if policy != 'ask' else ''


def _param_bullet(row, lang=None):
    bits = []
    if row.get('desc'):
        bits.append(row['desc'])
    default = row.get('default')
    if default:
        bits.append('%s: %s' % (_label('Default', lang), default))
    if row.get('required'):
        bits.append(_label('Required', lang))
    tail = (' — %s' % '. '.join(bits)) if bits else ''
    concept = (row.get('label') or '').strip()
    name = row['name']
    if concept and concept != name:
        head = '%s (`%s`, %s)' % (concept, name, row['type'])
    else:
        head = '`%s` (%s)' % (name, row['type'])
    return '- %s%s' % (head, tail)


def _policy_line(policy, lang=None):
    if policy == 'default':
        return _label(
            'Empty arguments run with the built-in default. '
            'Help is deterministic (no AI).', lang,
        )
    if policy == 'ask':
        return _label(
            'This command asks for arguments when none are given. '
            'Help is deterministic (no AI).', lang,
        )
    return _label(
        'This command takes no arguments. Help is deterministic (no AI).', lang,
    )


def build_slash_help_markdown(meta, *, rejected=False, reject_reason='',
                              asking=False, lang=None):
    """Markdown card for ``/code ?``, an empty ``ask``, or a rejected argument.

    ``meta``: code, name, description, arg_hint, param_schema, args_policy,
    owner_kind (``user``|``common``), owner_name. ``lang``: the language of
    the person who reads it.
    """
    meta = meta or {}
    code = (meta.get('code') or meta.get('command') or '').strip() or 'skill'
    name = (meta.get('name') or code).strip()
    desc = (meta.get('description') or '').strip()
    hint = (meta.get('arg_hint') or '').strip()
    policy = normalize_args_policy(meta.get('args_policy'))
    rows = _schema_rows(meta.get('param_schema'))

    lines = ['# /%s' % code, '', '**%s**' % name, '']
    if rejected:
        reason = (reject_reason or '').strip() or _label(
            'Those arguments do not match this command.', lang,
        )
        lines.extend(['**%s**' % reason, ''])
    elif asking:
        lines.extend([
            _label('This command needs arguments before it can run.', lang),
            '',
        ])
    if desc:
        lines.extend([desc, ''])
    lines.extend([
        '**%s:** %s' % (_label('Owner', lang), _owner_line(meta, lang)),
        '',
        '**%s:**' % _label('Parameters', lang),
        '',
    ])
    if rows:
        for row in rows:
            lines.append(_param_bullet(row, lang))
        lines.append('')
    else:
        lines.append(_label('No formal parameters.', lang))
        lines.append('')
    examples = _example_slashes(code, hint, policy)
    if examples:
        lines.extend(['**%s:**' % _label('Examples', lang), ''])
        for ex in examples:
            lines.append('- `%s`' % ex)
        lines.append('')
    if rows:
        lines.extend([
            _label('Other wording is mapped onto these parameters.', lang),
            '',
        ])
    lines.append(_policy_line(policy, lang))
    return '\n'.join(lines).rstrip() + '\n'


def build_slash_help_html(meta, *, rejected=False, reject_reason='',
                          asking=False, lang=None):
    """Back-compat alias: help SoT is markdown."""
    return build_slash_help_markdown(
        meta, rejected=rejected, reject_reason=reject_reason, asking=asking,
        lang=lang,
    )


def skill_help_meta(skill):
    """Serialize an ``ai.skill`` record for the help card."""
    invoke = ''
    try:
        invoke = skill.invoke_code() or skill.code or ''
    except Exception:
        invoke = getattr(skill, 'code', '') or ''
    owner = getattr(skill, 'owner_id', None)
    owner_name = ''
    if owner:
        owner_name = (
            getattr(owner, 'name', None)
            or getattr(owner, 'display_name', None)
            or ''
        )
        if not owner_name and getattr(owner, 'id', None):
            owner_name = str(owner)
    return {
        'code': invoke,
        'name': getattr(skill, 'name', '') or invoke,
        'description': getattr(skill, 'description', '') or '',
        'arg_hint': getattr(skill, 'arg_hint', '') or '',
        'param_schema': getattr(skill, 'param_schema', '') or '',
        'args_policy': normalize_args_policy(
            getattr(skill, 'args_policy', None),
        ),
        'owner_kind': 'user' if owner_name else 'common',
        'owner_name': owner_name,
    }


# Builtins / presentation axes — description lives to the right of /code.
# No business literals: only command UX.
BUILTIN_SLASH_META = {
    'skills': {
        'code': 'skills',
        'name': 'Skills',
        'description': 'List the available skills in the slash menu.',
        'args_policy': 'none',
        'owner_kind': 'common',
    },
    'mode': {
        'code': 'mode',
        'name': 'Mode',
        'description': 'List presentation modes (compose, footer, table/chart).',
        'args_policy': 'none',
        'owner_kind': 'common',
    },
    'create-skill': {
        'code': 'create-skill',
        'name': 'Create skill',
        'description': (
            'Capture a turn as an instance skill (extra, with you as author). '
            'The line always starts with the turn chip (filled from the last '
            'turn; you can change it). Then the slash name. Settings prefixes '
            'apply to the slash and the catalog code. If you already own that '
            'slash, the wizard replaces it. Other users do not see it unless '
            'an admin publishes it. Words after the name fill the parameter '
            'description in the wizard. The turn chip is not a skill '
            'parameter. Help is /create-skill ?'
        ),
        'arg_hint': 'VWVN slash-name [description…]  |  ? help',
        'param_schema': (
            '{"turn_id":{"type":"string","desc":"4-character MCP turn chip. '
            'Required. Auto-filled from the last turn."},'
            '"name":{"type":"string","desc":"Slash name (kebab). Instance '
            'prefix from Settings is applied."},'
            '"description":{"type":"string","desc":"Parameter description '
            'in prose. Fills the wizard. Not the turn chip."}}'
        ),
        'args_policy': 'ask',
        'owner_kind': 'common',
    },
    'delete-skill': {
        'code': 'delete-skill',
        'name': 'Delete skill',
        'description': (
            'Delete a skill you created. Empty opens the picker. '
            'The stem or the prefixed slash both resolve. Help is /delete-skill ?'
        ),
        'arg_hint': 'slash-name  |  ? help',
        'param_schema': (
            '{"name":{"type":"string","desc":"Slash of a skill you created. '
            'Stem or prefixed.","default":"opens picker"}}'
        ),
        'args_policy': 'ask',
        'owner_kind': 'common',
    },
    'rename-skill': {
        'code': 'rename-skill',
        'name': 'Rename skill',
        'description': (
            'Rename a skill you created. Empty opens the picker. '
            'The new slash gets the instance prefix. Help is /rename-skill ?'
        ),
        'arg_hint': 'old-name new-name  |  ? help',
        'param_schema': (
            '{"old":{"type":"string","desc":"Current slash (stem or prefixed)."},'
            '"new":{"type":"string","desc":"New slash name. Instance prefix '
            'is applied."}}'
        ),
        'args_policy': 'ask',
        'owner_kind': 'common',
    },
    'edit-skill': {
        'code': 'edit-skill',
        'name': 'Edit skill',
        'description': (
            'Open the skill wizard on a skill you created. '
            'Empty opens the picker. Stem, prefixed slash, or a word '
            'from the skill name all resolve; if several match, pick one. '
            'Help text and parameters are edited in the wizard. '
            'Help is /edit-skill ?'
        ),
        'arg_hint': 'slash-or-name  |  ? help',
        'param_schema': (
            '{"name":{"type":"string","desc":"Slash or name of a skill you '
            'created. Stem or prefixed.","default":"opens picker"}}'
        ),
        'args_policy': 'ask',
        'owner_kind': 'common',
    },
    'compose-agent': {
        'code': 'compose-agent',
        'name': 'Compose agent',
        'description': 'The agent composes tables and charts for this turn.',
        'args_policy': 'none',
        'arg_hint': 'optional question…',
        'owner_kind': 'common',
    },
    'compose-model': {
        'code': 'compose-model',
        'name': 'Compose model',
        'description': 'The model owns the whole bubble for this turn.',
        'args_policy': 'none',
        'arg_hint': 'optional question…',
        'owner_kind': 'common',
    },
    'foot-laconic': {
        'code': 'foot-laconic',
        'name': 'Foot laconic',
        'description': 'No footer after local tables (this turn).',
        'args_policy': 'none',
        'arg_hint': 'optional question…',
        'owner_kind': 'common',
    },
    'foot-verbose': {
        'code': 'foot-verbose',
        'name': 'Foot verbose',
        'description': 'Warm footer after local tables (this turn).',
        'args_policy': 'none',
        'arg_hint': 'optional question…',
        'owner_kind': 'common',
    },
    'show-table': {
        'code': 'show-table',
        'name': 'Show table',
        'description': 'Table first for this session (compose-agent).',
        'args_policy': 'none',
        'arg_hint': 'optional question…',
        'owner_kind': 'common',
    },
    'show-chart': {
        'code': 'show-chart',
        'name': 'Show chart',
        'description': 'Chart first for this session (compose-agent).',
        'args_policy': 'none',
        'arg_hint': 'optional question…',
        'owner_kind': 'common',
    },
}


def _spoken():
    try:
        from . import spoken_words
        return spoken_words
    except ImportError:
        import importlib.util
        import os
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'spoken_words.py')
        spec = importlib.util.spec_from_file_location('spoken_words', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def skills_list_commands():
    """Slash names that list the skills: ``skill(s)``, ``?`` and each language's help word."""
    return frozenset({'skill', 'skills', '?'}) | _spoken().words('help_command')


def is_skills_list_command(cmd):
    return (cmd or '').strip().lower() in skills_list_commands()


def builtin_slash_help_meta(code):
    """Return help meta for a builtin / axis slash, or None."""
    key = (code or '').strip().lower().replace('_', '-')
    if is_skills_list_command(key):
        key = 'skills'
    meta = BUILTIN_SLASH_META.get(key)
    return dict(meta) if meta else None


_ORIGIN_RANK = {'mine': 0, 'extra': 1, 'injected': 2, 'native': 3}


def slash_list_origin(mine, factory, is_system=False):
    """Menu group: mine, extra (published), injected (custom/), native (system/)."""
    if mine:
        return 'mine'
    if is_system:
        return 'native'
    if factory:
        return 'injected'
    return 'extra'


def slash_list_sort_key(row):
    """Sort key: mine, extra, injected, native; A–Z within each group."""
    origin = slash_list_origin(
        bool(row.get('mine')),
        bool(row.get('factory')),
        bool(row.get('is_system')),
    )
    return (_ORIGIN_RANK[origin], (row.get('code') or '').casefold())


def build_builtin_commands_markdown(lang=None):
    """Slash-command catalog from ``BUILTIN_SLASH_META``. No skill inventory."""
    lines = [
        _label('**Slash commands** (use `/<code>`):', lang),
        '',
    ]
    for key, meta in BUILTIN_SLASH_META.items():
        code = (meta.get('code') or key or '').strip()
        if not code:
            continue
        desc = (meta.get('description') or meta.get('name') or '').strip()
        if desc:
            lines.append('- `/%s` — %s' % (code, desc))
        else:
            lines.append('- `/%s`' % code)
    return '\n'.join(lines).rstrip() + '\n'
