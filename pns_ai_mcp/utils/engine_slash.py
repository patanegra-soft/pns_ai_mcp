# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Slash commands of a turn: a skill named with /, and the built-in ones."""

import json
import logging

from odoo import _

_logger = logging.getLogger(__name__)


def friendly_skill_fast_path_reason(reason):
    """User-facing fast-path bail. Empty ``result = {}`` is not engine jargon."""
    raw = (reason or '').strip() or 'unknown'
    if raw == 'empty_result' or raw.startswith('no_propose_steps(keys=[]'):
        return _(
            'The skill ran but produced nothing to show '
            '(no table and no query).'
        )
    return raw


class SlashMixin:
    """Part of ``AgentEngine``; only used through it."""

    def _run_slash_command(
            self,
            agent_code,
            command,
            message,
            provider,
            provider_id,
            resumed_state,
            session_id,
            resumed=False,
    ):
        """Slash command turn: help, axis commands, skill code or prompt. Returns (stop, message).

        ``resumed``: the user typed no slash; the text came in as the reply to a
        skill that was waiting for arguments.
        """
        if command is not None:
            cmd, args = command
            from .skill_help import is_skills_list_command
            if is_skills_list_command(cmd):
                from .skill_dates import skill_args_are_help as _cmd_help
                from .skill_help import builtin_slash_help_meta
                if (args or '').strip() and _cmd_help(args):
                    yield from self._emit_slash_help(
                        builtin_slash_help_meta('skills'),
                        session_id, agent_code, provider, provider_id,
                    )
                    return True, None
                yield {'event': 'token', 'content': self._skills_list_markdown(agent_code)}
                yield self._done_event(
                    session_id,
                    agent_code=agent_code,
                    provider=provider,
                    provider_id=provider_id,
                )
                return True, None
            from .formatting_mode_policy import (
                AXIS_COMMANDS,
                AXIS_FOOTMODE,
                AXIS_COMPOSE,
                AXIS_SHOWMODE,
                COMPOSE_MODEL,
            )
            if cmd.lower() in AXIS_COMMANDS:
                from .skill_dates import skill_args_are_help as _axis_help
                from .skill_help import builtin_slash_help_meta
                if _axis_help(args):
                    yield from self._emit_slash_help(
                        builtin_slash_help_meta(cmd.lower()),
                        session_id, agent_code, provider, provider_id,
                    )
                    return True, None
                axis, value = AXIS_COMMANDS[cmd.lower()]
                ctx = dict(self.env.context or {})
                if axis == AXIS_COMPOSE:
                    ctx['llm_remote_formatting_override'] = (value == COMPOSE_MODEL)
                    ctx['turn_compose'] = value
                    if value == COMPOSE_MODEL:
                        content = _(
                            'compose-model for this turn only — the model '
                            'composes the bubble. Later messages inherit the provider '
                            'unless you prefix with `/compose-model`.'
                        )
                    else:
                        content = _(
                            'compose-agent for this turn only — the agent '
                            'composes tables/charts. Later messages inherit the '
                            'provider unless you prefix with `/compose-agent`.'
                        )
                elif axis == AXIS_FOOTMODE:
                    ctx['turn_footmode'] = value
                    if value == 'foot-laconic':
                        content = _(
                            'Footmode foot-laconic for this turn only — no footer '
                            'after local tables. Later messages inherit the provider '
                            'unless you prefix with `/foot-laconic`.'
                        )
                    else:
                        content = _(
                            'Footmode foot-verbose for this turn only — short warm '
                            'footer after local tables. Later messages inherit the '
                            'provider unless you prefix with `/foot-verbose`.'
                        )
                else:
                    ctx['presentation_show_mode'] = value
                    content = _(
                        'Showmode %s for this session — stays until you switch '
                        'with `/show-table` or `/show-chart`.'
                    ) % value
                self.env = self.env(context=ctx)
                if (args or '').strip():
                    message = (args or '').strip()
                else:
                    yield {'event': 'token', 'content': content}
                    yield self._done_event(
                        session_id,
                        agent_code=agent_code,
                        provider=provider,
                        provider_id=provider_id,
                    )
                    return True, None
            else:
                skill = self._resolve_skill(agent_code, cmd)
                if not skill:
                    content = _('There is no skill `/%s`.') % cmd
                    yield {'event': 'token', 'content': content}
                    yield self._done_event(
                        session_id,
                        agent_code=agent_code,
                        provider=provider,
                        provider_id=provider_id,
                    )
                    return True, None
                self._remember_skill_domain_codes(skill)
                yield self._domain_codes_event()
                slash = skill.invoke_code()
                from .skill_dates import skill_args_are_help as _skill_args_are_help
                from .skill_help import skill_help_meta, skill_reject_summary
                _help_args = _skill_args_are_help(args)
                _args_policy = self._skill_args_policy(skill)
                if _help_args:
                    self._mcp_log(
                        operation_type='read',
                        tool_name='skill_help_direct',
                        prompt_data={'skill': slash, 'arguments': args},
                        result_summary=('Skill help card (%s)' % slash)[:480],
                        request_type='tool',
                    )
                    yield from self._emit_slash_help(
                        skill_help_meta(skill),
                        session_id, agent_code, provider, provider_id,
                        skill_code=slash,
                    )
                    return True, None
                _need_required = False
                if not (args or '').strip() and _args_policy != 'none':
                    try:
                        from .skill_runtime import (
                            empty_args_need_required_ask,
                            parse_param_schema_txt,
                        )
                        _need_required = empty_args_need_required_ask(
                            parse_param_schema_txt(
                                getattr(skill, 'param_schema', '') or '',
                            ),
                        )
                    except Exception:
                        _need_required = False
                if not (args or '').strip() and (
                    _args_policy == 'ask' or _need_required
                ):
                    self._mcp_log(
                        operation_type='read',
                        tool_name='skill_args_ask',
                        prompt_data={'skill': slash, 'arguments': args},
                        result_summary=('Skill ask args (%s)' % slash)[:480],
                        request_type='tool',
                    )
                    yield from self._emit_slash_help(
                        skill_help_meta(skill),
                        session_id, agent_code, provider, provider_id,
                        skill_code=slash, asking=True,
                    )
                    return True, None
                if (args or '').strip() and _args_policy == 'none':
                    self._mcp_log(
                        operation_type='read',
                        tool_name='skill_args_reject',
                        prompt_data={
                            'skill': slash,
                            'arguments': args,
                            'parser_called': False,
                            'why_not': 'takes_no_arguments',
                        },
                        result_summary=(
                            'Skill args rejected (%s): takes no arguments'
                            % slash
                        )[:480],
                        request_type='tool',
                        user_prompt=args,
                    )
                    _meta = skill_help_meta(skill)
                    yield from self._emit_slash_help(
                        _meta,
                        session_id, agent_code, provider, provider_id,
                        skill_code=slash, rejected=True,
                        reject_reason=self._skill_reject_reason(
                            _meta, args, {'why_not': 'takes_no_arguments'},
                        ),
                    )
                    return True, None
                # Params: deterministic first; LLM only if param_schema + unresolved
                # free text (hybrid). No sticky session state.
                user_lang = self._resolve_user_locale()
                payload = skill.build_invocation_payload(user_locale=user_lang, arguments=args)

                if (skill.code_body or '').strip():
                    # Skill WITH code: resolved server-side deterministically
                    # or compose-model hands the data to the LLM (one-shot, no sticky).
                    from .formatting_mode_policy import (
                        COMPOSE_AGENT,
                        COMPOSE_MODEL,
                        normalize_compose,
                    )
                    from .skill_runtime import (
                        bootstrap_skill_code_body,
                        presentation_from_bootstrap,
                        should_await_skill_args,
                        skill_state_for_await,
                        try_skill_fast_path,
                    )
                    skill_compose = normalize_compose(
                        getattr(skill, 'compose', None) or '',
                    )
                    # Declared params (schema or hint) = the skill takes args.
                    _accepts_args = (
                        _args_policy != 'none'
                        and bool(
                            (getattr(skill, 'param_schema', '') or '').strip()
                            or (getattr(skill, 'arg_hint', '') or '').strip()
                        )
                    )
                    if (
                        skill_compose in (COMPOSE_MODEL, COMPOSE_AGENT)
                        and not (self.env.context or {}).get('turn_compose')
                    ):
                        self.env = self.env(context=dict(
                            self.env.context or {},
                            llm_remote_formatting_override=(
                                skill_compose == COMPOSE_MODEL and not _help_args
                            ),
                            turn_compose=(
                                None if _help_args else skill_compose
                            ),
                        ))
                    norm_params = None
                    if _help_args:
                        # Deterministic help card: no hybrid LLM, no report handoff.
                        _tok = (args or '').strip() or '?'
                        norm_params = {
                            'arguments': _tok,
                            'periodo': _tok,
                            'lugar': _tok,
                        }
                    else:
                        try:
                            norm_params = self._normalize_skill_params(
                                skill, args, agent_code,
                                provider=provider, provider_id=provider_id,
                            )
                        except Exception as exc:
                            _logger.debug(
                                'param normalization skipped for %s: %s',
                                slash, exc,
                            )
                    if (
                        resumed
                        and isinstance(norm_params, dict)
                        and norm_params.get('_skill_args_reject')
                    ):
                        # The reply fills none of the waiting skill's
                        # parameters: it is a new question, not an answer.
                        # Release the skill so it does not ask again forever.
                        self._mcp_log(
                            operation_type='read',
                            tool_name='skill_args_release',
                            prompt_data=dict(
                                norm_params.get('_skill_args_trace') or {},
                                skill=slash, arguments=args,
                            ),
                            result_summary=(
                                'Reply is not an argument of %s; skill released'
                                % slash
                            )[:480],
                            request_type='tool',
                        )
                        yield {'event': 'active_skill', 'code': None, 'params': {}}
                        return False, message
                    if (
                        isinstance(norm_params, dict)
                        and norm_params.get('_skill_args_reject')
                    ):
                        _trace = norm_params.get('_skill_args_trace') or {}
                        _missing = bool(norm_params.get('_skill_args_missing'))
                        self._mcp_log(
                            operation_type='read',
                            tool_name='skill_args_reject',
                            prompt_data=dict(
                                _trace, skill=slash, arguments=args,
                                missing=_missing,
                            ),
                            result_summary=skill_reject_summary(
                                slash, _trace, _missing,
                            )[:480],
                            request_type='tool',
                            user_prompt=args,
                            result_data={'reply': _trace.get('ai_raw') or ''},
                        )
                        _meta = skill_help_meta(skill)
                        yield from self._emit_slash_help(
                            _meta,
                            session_id, agent_code, provider, provider_id,
                            skill_code=slash,
                            rejected=not _missing,
                            asking=_missing,
                            reject_reason='' if _missing else (
                                self._skill_reject_reason(_meta, args, _trace)
                            ),
                        )
                        return True, None
                    # Sticky slots: the skill reads ``skill_state`` (empty on
                    # a new invocation) and decides what it still lacks.
                    norm_params = dict(norm_params or {})
                    norm_params['skill_state'] = resumed_state
                    boot_diag = {}
                    bootstrap = bootstrap_skill_code_body(
                        self.env, skill.code_body, arguments=args,
                        skill_code=slash, extra_params=norm_params,
                        diag=boot_diag,
                        param_schema=getattr(skill, 'param_schema', None),
                    )
                    if isinstance(bootstrap, dict):
                        _page_card = self._offer_page_card(
                            presentation_from_bootstrap(bootstrap) or bootstrap,
                        )
                        if _page_card:
                            self._mcp_log(
                                operation_type='read',
                                tool_name='skill_report_handoff',
                                prompt_data={
                                    'skill': slash,
                                    'arguments': args,
                                },
                                result_summary=(
                                    'Skill page card (%s)' % slash
                                )[:480],
                                request_type='tool',
                            )
                            yield {'event': 'replace', 'content': _page_card}
                            yield {
                                'event': 'active_skill',
                                'code': None,
                                'params': {},
                            }
                            yield self._done_event(
                                session_id, agent_code=agent_code,
                                provider=provider, provider_id=provider_id,
                                skill_code=slash,
                            )
                            return True, None
                    fp_diag = {}
                    fast = None
                    # Help cards always use fast-path HTML (even on compose-model).
                    if bootstrap is not None and (
                        skill_compose != COMPOSE_MODEL or _help_args
                    ):
                        fast = try_skill_fast_path(
                            self.env, bootstrap,
                            title=skill.name or slash,
                            code=skill.code_body, arguments=args,
                            skill_code=slash, extra_params=norm_params,
                            diag=fp_diag,
                            param_schema=getattr(skill, 'param_schema', None),
                        )
                    if _help_args:
                        _help_html = (fast or {}).get('html') if fast else None
                        if not _help_html and isinstance(bootstrap, dict):
                            _pres = (
                                presentation_from_bootstrap(bootstrap)
                                or bootstrap
                            )
                            _help_html = (
                                (_pres.get('formatted_text') or '').strip()
                                or None
                            )
                        if not _help_html:
                            from .skill_help import build_slash_help_html
                            _help_html = build_slash_help_html(
                                skill_help_meta(skill),
                                lang=self._resolve_user_locale(),
                            )
                        self._mcp_log(
                            operation_type='read',
                            tool_name='skill_help_direct',
                            prompt_data={
                                'skill': slash,
                                'arguments': args,
                            },
                            result_summary=(
                                'Skill help card (%s)' % slash
                            )[:480],
                            request_type='tool',
                        )
                        yield {'event': 'replace', 'content': _help_html}
                        yield {
                            'event': 'active_skill',
                            'code': None,
                            'params': {},
                        }
                        yield self._done_event(
                            session_id, agent_code=agent_code,
                            provider=provider, provider_id=provider_id,
                            skill_code=slash,
                            local=True,
                        )
                        return True, None
                    # compose-model: hand tabular data to the LLM (it owns the UI).
                    # Exception: deterministic cards (help/?, soft errors) that
                    # already ship formatted_text + __return_direct__ without
                    # tabular rows — no LLM (same as compose-agent fast-path).
                    if (
                        skill_compose == COMPOSE_MODEL
                        and isinstance(bootstrap, dict)
                    ):
                        from .mcp_tool_payload import (
                            payload_has_tabular_rows,
                            remote_format_handoff_payload,
                        )
                        pres = presentation_from_bootstrap(bootstrap) or bootstrap
                        _ft = (pres.get('formatted_text') or '').strip()
                        if (
                            _ft
                            and (
                                pres.get('__return_direct__')
                                or pres.get('__stop_after_direct__')
                            )
                            and not payload_has_tabular_rows(pres)
                        ):
                            self._mcp_log(
                                operation_type='read',
                                tool_name='skill_report_direct',
                                prompt_data={
                                    'skill': slash,
                                    'arguments': args,
                                },
                                result_summary=(
                                    'Skill report direct HTML (%s)' % slash
                                )[:480],
                                request_type='tool',
                            )
                            yield {'event': 'replace', 'content': _ft}
                            if should_await_skill_args(
                                pres, arguments=args,
                                is_help=_help_args,
                                accepts_args=_accepts_args,
                                args_policy=_args_policy,
                            ):
                                yield {
                                    'event': 'active_skill',
                                    'code': slash,
                                    'params': {
                                        'awaiting_args': True,
                                        'state': skill_state_for_await(
                                            pres, bootstrap,
                                        ),
                                    },
                                }
                            else:
                                yield {
                                    'event': 'active_skill',
                                    'code': None,
                                    'params': {},
                                }
                            yield self._done_event(
                                session_id, agent_code=agent_code,
                                provider=provider, provider_id=provider_id,
                                skill_code=slash,
                            )
                            return True, None
                        if payload_has_tabular_rows(pres):
                            handoff = remote_format_handoff_payload(pres) or {
                                'remote_format': True,
                                'data_rendered': False,
                                'data': pres.get('data'),
                                'groups': pres.get('groups'),
                                'sections': pres.get('sections'),
                                'tables': pres.get('tables'),
                                'summary': pres.get('summary'),
                                'title': pres.get('title') or skill.name,
                            }
                            # Drop Nones for a cleaner JSON blob.
                            handoff = {
                                k: v for k, v in handoff.items()
                                if v is not None
                            }
                            try:
                                data_json = json.dumps(
                                    handoff, ensure_ascii=False, default=str,
                                )
                            except Exception:
                                data_json = str(handoff)
                            _outline = handoff.get('report_outline')
                            _closing = handoff.get('closing_required')
                            _reco_stub = handoff.get('recommendations_stub')
                            _reco_heading = handoff.get('recommendations_heading')
                            # Persist for post-stream: outline completion + HTML tables.
                            import copy as _copy_pres
                            self._report_contract = {
                                'report_outline': _outline,
                                'closing_required': _closing,
                                'recommendations_stub': _reco_stub,
                                'recommendations_heading': _reco_heading,
                            }
                            self._report_tables_payload = _copy_pres.deepcopy(pres)
                            _contract = ''
                            if isinstance(_outline, (list, tuple)) and _outline:
                                _contract += (
                                    '\nREQUIRED OUTLINE (`report_outline` '
                                    'from the JSON), in this order and with these '
                                    'exact headings:\n%s\n'
                                ) % '\n'.join(
                                    '- %s' % h for h in _outline
                                )
                            if isinstance(_closing, str) and _closing.strip():
                                _contract += (
                                    '\nREQUIRED CLOSING: the LAST section '
                                    'of the report must include this line '
                                    '(copy it verbatim if it is already complete; '
                                    'never leave it out):\n`%s`\n'
                                ) % _closing.strip()
                            message = (
                                'The user invoked the skill `/%s` in report '
                                'mode (this turn only).\n'
                                'NEW REPORT this turn: write the complete '
                                'narrative now. Do not tell the user the report '
                                'is already in a previous message. History stubs '
                                'forbid reprinting table rows, not this outline.\n'
                                '%s\n'
                                'You compose the whole response UI: '
                                'Markdown, HTML, the chat\'s native tables/charts, '
                                'or a mix. Nothing is forbidden. '
                                'If the JSON carries `formatted_text`, that HTML '
                                'has NOT been shown yet: embed it if you want '
                                'native tables/charts (it already carries '
                                'data-ai-dataset).\n\n'
                                'OPEN the report with ONE single H1 (`# …`) '
                                'written from the period/label in the JSON '
                                '(e.g. last 12 months, YTD, a year or a range). '
                                'Do not use `PERIOD=`. '
                                'Right below the H1, if the JSON carries `company`, '
                                'copy that name VERBATIM (untranslated, without '
                                'a Company label).\n\n'
                                'Skill procedure:\n\n%s\n\n'
                                'Deterministic skill data (the ONLY valid '
                                'figures; do not invent any):\n```json\n%s\n```\n\n'
                                'Write the report. FIXED OUTLINE: do not leave out '
                                'any section. Quote figures from the JSON.'
                            ) % (slash, _contract, payload, data_json)
                            self._mcp_log(
                                operation_type='read',
                                tool_name='skill_report_handoff',
                                prompt_data={
                                    'skill': slash,
                                    'arguments': args,
                                },
                                result_summary=(
                                    'Skill report handoff (%s)' % slash
                                )[:480],
                                request_type='tool',
                            )
                            # Resolved period — drop clarification sticky.
                            yield {
                                'event': 'active_skill',
                                'code': None,
                                'params': {},
                            }
                            # The skill's rows stay in the session for the
                            # next turn (a later relaxaicode in the loop
                            # replaces them, as in any turn).
                            yield from self._skill_result_events(
                                skill.code_body, pres,
                            )
                            # Fall through to the LLM provider loop.
                        elif boot_diag.get('bootstrap_error'):
                            yield {
                                'event': 'token',
                                'content': _(
                                    "Could not run the skill '/%s' "
                                    'deterministically.\n\n**Reason:** %s'
                                ) % (
                                    slash,
                                    friendly_skill_fast_path_reason(
                                        boot_diag.get('bootstrap_error'),
                                    ),
                                ),
                            }
                            yield self._done_event(
                                session_id, agent_code=agent_code,
                                provider=provider, provider_id=provider_id,
                                skill_code=slash,
                            )
                            return True, None
                        else:
                            yield {
                                'event': 'token',
                                'content': _(
                                    "Skill '/%s' is in report mode but returned "
                                    'no tabular data to format.'
                                ) % slash,
                            }
                            yield self._done_event(
                                session_id, agent_code=agent_code,
                                provider=provider, provider_id=provider_id,
                                skill_code=slash,
                            )
                            return True, None
                    elif fast and fast.get('html'):
                        self._mcp_log(
                            operation_type='read',
                            tool_name='skill_fast_path',
                            prompt_data={
                                'skill': slash,
                                'arguments': args,
                                'verification_id': fast.get('verification_id'),
                            },
                            result_summary=(
                                'Skill fast-path HTML (%s)' % slash
                            )[:480],
                            request_type='tool',
                        )
                        yield {'event': 'replace', 'content': fast['html']}
                        # CRUD propose_steps: same toast as safe_plan_request
                        if fast.get('verification_id'):
                            event = {
                                'event': 'verification',
                                'verification_id': fast['verification_id'],
                                'title': fast.get('title') or skill.name or '',
                                'plan': fast.get('plan') or [],
                                'danger_level': fast.get('danger_level') or 'medium',
                            }
                            token = self._mint_card_token(fast['verification_id'])
                            if token:
                                event['confirm_token'] = token
                            yield event
                        _pres_fp = (
                            presentation_from_bootstrap(bootstrap)
                            or bootstrap
                        ) if isinstance(bootstrap, dict) else {}
                        _await_args = should_await_skill_args(
                            _pres_fp, arguments=args,
                            is_help=_help_args,
                            accepts_args=_accepts_args,
                            args_policy=_args_policy,
                        )
                        if _await_args:
                            yield {
                                'event': 'active_skill',
                                'code': slash,
                                'params': {
                                    'awaiting_args': True,
                                    'state': skill_state_for_await(
                                        _pres_fp, bootstrap,
                                    ),
                                },
                            }
                        else:
                            yield {
                                'event': 'active_skill',
                                'code': None,
                                'params': {},
                            }
                        # Leave the session what a tool-loop query leaves:
                        # the code and the rows, for the next turn.
                        yield from self._skill_result_events(
                            skill.code_body, _pres_fp,
                        )
                        yield self._done_event(
                            session_id, agent_code=agent_code,
                            provider=provider, provider_id=provider_id,
                            skill_code=slash,
                            sources=fast.get('sources'),
                            clip_data=self._clip_data_from_payload(_pres_fp),
                        )
                        return True, None
                    else:
                        # Could not resolve server-side -> CLEAR ERROR, no LLM.
                        reason = (
                            boot_diag.get('bootstrap_error')
                            or fp_diag.get('reason')
                            or _('unknown')
                        )
                        shown = friendly_skill_fast_path_reason(reason)
                        self._mcp_log(
                            operation_type='read',
                            tool_name='skill_fast_path_error',
                            prompt_data={
                                'skill': slash,
                                'round': fp_diag.get('round'),
                                'reason': reason,
                            },
                            result_summary=(
                                'Skill %s no resuelto server-side: %s'
                                % (slash, reason)
                            )[:480],
                            request_type='tool',
                        )
                        yield {
                            'event': 'token',
                            'content': _(
                                "Could not run the skill '/%s' deterministically."
                                '\n\n**Reason:** %s'
                            ) % (slash, shown),
                        }
                        yield self._done_event(
                            session_id, agent_code=agent_code,
                            provider=provider, provider_id=provider_id,
                            skill_code=slash,
                        )
                        return True, None

                else:
                    # Prompt-only skill (no code_body): the LLM runs the procedure.
                    message = (
                        'The user invoked the skill `/%s`. Follow its '
                        'procedure to the letter:\n\n%s'
                        % (slash, payload)
                    )
        return False, message
