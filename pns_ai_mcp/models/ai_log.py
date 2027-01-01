# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""One row per AI/MCP operation (read or write). Audit trail."""

from odoo import models, fields, api, SUPERUSER_ID, _
from odoo.tools import html_escape
from ..utils import mcp_ui
from ..utils.compat import read_sums, test_is_running
from ..utils.import_export_guard import ensure_ai_admin
from ..utils.mcp_correlation import QUESTION_SYSTEM_STEPS, is_protocol
from ..utils.portable_io import export_record_dict
from ..utils.turn_spend import (
    ROUND, SPEND, TOTAL_MARK, TURN_CLOSE, free_step, own_spend, turn_subtotals,
    turn_total, with_total,
)
import json
import re
import logging

import psycopg2

_logger = logging.getLogger(__name__)

LOG_RETENTION_PARAM = 'pns_ai_mcp.log_retention_days'

# Endpoint any module uses to say an optional capability did not run, and
# why. The row sits in its place inside the turn, greyed out: the step is
# there, and visibly inert. Detail goes in ``result_summary``.
CAPABILITY_SKIPPED = 'capability_skipped'


class AILog(models.Model):
    """One row per AI/MCP operation, read or write.

    Every request that flows through the MCP layer leaves a row here, whether
    it comes from a host screen (each host adds its door), an external MCP
    client (Cursor, Claude, Antigravity...) or an internal process. Write
    operations are the most important: they let us reconstruct altered,
    damaged or deleted records.

    The row carries orthogonal axes so the history is easy to read:

    * ``client_display`` -- WHO called: the name the program gave, else its door.
    * ``origin``    -- door token behind it (host / MCP client / internal);
      it decides the external flow and the "From ..." filters, not shown.
    * ``primitive`` + ``category`` -- WHAT kind of operation it was.
    * ``flow`` + ``flow_label``    -- the step's DIRECTION within the turn.

    For external MCP clients Odoo does not run the model (it lives on the client),
    so those rows only ever show tool/resource/prompt calls -- there is no
    internal orchestration to display.
    """
    _name = 'ai.log'
    _description = 'AI Operation Log'
    # Tie-break by turn_step: steps of the same turn share a timestamp
    # (second granularity), so without this tie-break Postgres returns them
    # in arbitrary order and the turn looks "out of order" (8,7,2,6,5,...).
    _order = 'timestamp desc, turn_step desc'
    _rec_name = 'display_name'

    # ── Who / where ──────────────────────────────────────────────────
    user_id = fields.Many2one(
        'res.users',
        string='Log user',
        readonly=True,
        index=True,
        ondelete='set null',
    )
    origin = fields.Selection(
        [
            ('mcp_client', 'MCP Client'),
            ('internal', 'Internal'),
        ],
        string='Door',
        readonly=True,
        index=True,
        help='Which door the request used: an MCP client (Cursor, Claude), '
             'a host screen that adds its own door, or an internal process (cron).',
    )
    client_display = fields.Char(
        string='Client',
        compute='_compute_client_display',
        store=True,
        index=True,
        help='Who called: the name the program gave (Cursor, Claude), '
             'otherwise its door (a host screen, MCP Client, Internal).',
    )
    remote_ip = fields.Char(
        string='IP',
        readonly=True,
        index=True,
        help='Remote IP address of the caller, when available.',
    )
    client_label = fields.Char(
        string='Client',
        readonly=True,
        index=True,
        help='Program that called, as it named itself (Cursor, Claude). '
             'Empty if it said nothing.',
    )

    # ── When ─────────────────────────────────────────────────────────
    timestamp = fields.Datetime(
        string='Date/Time',
        required=True,
        readonly=True,
        default=fields.Datetime.now,
        index=True,
        help='Operation timestamp (same source as create_date: Odoo/UTC time).',
    )

    # ── What ─────────────────────────────────────────────────────────
    access_mode = fields.Selection(
        [
            ('read', 'Read'),
            ('write', 'Supervised'),
        ],
        string='Access',
        required=True,
        readonly=True,
        index=True,
        help='Read, or a supervised step (human confirm: write, action, API, URL…).',
    )
    primitive = fields.Selection(
        [
            ('system', 'System'),
            ('tool', 'Tool'),
            ('resource', 'Resource'),
            ('prompt', 'Prompt'),
            ('llm', 'LLM'),
        ],
        string='Primitive',
        required=True,
        readonly=True,
        index=True,
        help='MCP primitive: protocol handshake (system), tool execution, '
             'resource/prompt fetch, or internal LLM orchestration.',
    )
    endpoint = fields.Char(
        string='Endpoint',
        required=True,
        readonly=True,
        index=True,
        help='Name of the executed MCP tool, resource URI or prompt.',
    )
    # Project-wide the executed tool is referred to as ``tool_name`` (the
    # _create_log_entry parameter, ai.safe.operation, AI-authored relaxaicode).
    # The stored column here is ``endpoint``; this read-only related alias keeps
    # ``tool_name`` valid to avoid AttributeError in code that uses that name.
    tool_name = fields.Char(
        related='endpoint',
        string='Tool name',
        readonly=True,
    )
    category = fields.Selection(
        [
            ('protocol', 'Protocol'),
            ('query', 'Query'),
            ('code', 'Code'),
            ('context', 'Context'),
            ('verification', 'Verification'),
            ('maintenance', 'Maintenance'),
            ('analytics', 'Analytics'),
        ],
        string='Category',
        compute='_compute_category',
        store=True,
        readonly=True,
        index=True,
        help='Functional category, derived from the primitive and endpoint.',
    )
    model_name = fields.Char(
        string='LLM model',
        readonly=True,
        index=True,
        help='Model that processed the request (e.g. ollama/llama3.1_8B). For '
             'external MCP clients, the client name (the model runs on their side).',
    )
    provider_id = fields.Many2one(
        'ai.provider',
        string='Provider',
        readonly=True,
        index=True,
        ondelete='set null',
        help='Inference provider that spent the tokens on this row, when known.',
    )

    # ── Turn threading ───────────────────────────────────────────────
    turn = fields.Char(
        string='Turn',
        readonly=True,
        index=True,
        help='Short id (<=8 chars) grouping all rows of the same conversation turn.',
    )
    turn_step = fields.Integer(
        string='Step',
        readonly=True,
        default=0,
        help='Step number within the turn (1, 2, 3...). 0 = no sequence assigned.',
    )
    # ── Flow (computed, honest per origin) ───────────────────────────
    flow = fields.Selection(
        [
            ('llm_request',  'AI Engine -> LLM'),
            ('llm_response', 'LLM -> AI Engine'),
            ('tool_call',    'AI Engine -> Tool'),
            ('tool_result',  'Tool -> AI Engine'),
            ('domain_index', 'Discovery'),
            ('turn_done',    'Turn completed'),
            ('failover',     'Provider failover'),
            ('external',     'MCP client -> Odoo'),
            ('protocol',     'Protocol'),
            ('skipped',      'Not done'),
            ('other',        'Other'),
        ],
        string='Flow type',
        compute='_compute_flow',
        store=True,
        readonly=True,
        help='Direction of this step within the turn.',
    )
    flow_label = fields.Char(
        string='Flow',
        compute='_compute_flow',
        store=True,
        readonly=True,
        help='Human-readable flow: who sends what to whom.',
    )
    flow_legend_html = fields.Html(
        string='Color legend',
        compute='_compute_flow_legend_html',
        sanitize=False,
        readonly=True,
        help='Color legend for the history (single source, shared with the '
             'list-view legend bar).',
    )
    flow_icon_html = fields.Html(
        string='Icon',
        compute='_compute_flow_icon_html',
        sanitize=False,
        readonly=True,
        help='Negotiation-state icon (same drawings as the color legend). '
             'Supervised steps use the flag, matching the red row.',
    )

    # ── Payloads ─────────────────────────────────────────────────────
    prompt_data = fields.Text(
        string='Prompt/Args',
        readonly=True,
        help='Arguments or code sent to the tool (JSON serialized).',
    )
    result_data = fields.Text(
        string='Result',
        readonly=True,
        help='Result returned by the tool (JSON serialized).',
    )
    result_summary = fields.Text(
        string='Result Summary',
        readonly=True,
        help='Result summary for quick search.',
    )
    prompt_data_compressed = fields.Char(
        string='Prompt/Args (Short)',
        compute='_compute_compressed_fields',
        store=False,
        readonly=True,
    )
    result_summary_compressed = fields.Char(
        string='Result (Short)',
        compute='_compute_compressed_fields',
        store=False,
        readonly=True,
    )
    additional_info = fields.Text(
        string='Additional Info',
        readonly=True,
        help='Additional information such as errors, warnings, etc.',
    )
    user_prompt = fields.Text(
        string='User Prompt',
        readonly=True,
        help='Original user prompt (without system prompts).',
    )
    code_to_execute = fields.Text(
        string='Code to Execute',
        readonly=True,
        help='Python code to execute (for relaxaicode).',
    )

    # ── Sizes / tokens ───────────────────────────────────────────────
    request_size_bytes = fields.Integer(
        string='Size (In)',
        readonly=True,
        help='Request size in bytes (prompt_data).',
    )
    response_size_bytes = fields.Integer(
        string='Size (Out)',
        readonly=True,
        help='Response size in bytes (result_data).',
    )
    prompt_tokens = fields.Integer(
        string='Prompt Tokens',
        readonly=True,
        help='Number of tokens in the prompt.',
    )
    completion_tokens = fields.Integer(
        string='Completion Tokens',
        readonly=True,
        help='Number of tokens in the model response.',
    )
    total_tokens = fields.Integer(
        string='Total Tokens',
        readonly=True,
        help='Total tokens used in the request.',
    )
    cost_usd = fields.Float(
        string='Cost (USD)',
        digits=(16, 8),
        readonly=True,
        help='USD cost of this LLM step: the one the provider reported, or the '
             'tokens at the price of the model.',
    )
    cost_state = fields.Selection(
        [('known', 'Known'), ('unknown', 'Unknown')],
        string='Cost state',
        readonly=True,
        help='Unknown: the provider did not report a cost and the model has '
             'no price. The cost then shows as unknown, not as zero.',
    )
    cost_display = fields.Char(
        string='Cost',
        compute='_compute_shown_spend',
        help='Cost in the configured display currency. The closing row of a '
             'turn shows the total of the turn (Σ).',
    )

    shown_prompt_tokens = fields.Integer(
        string='Shown prompt tokens', compute='_compute_shown_spend')
    shown_completion_tokens = fields.Integer(
        string='Shown completion tokens', compute='_compute_shown_spend')
    shown_total_tokens = fields.Integer(
        string='Shown total tokens', compute='_compute_shown_spend')
    shown_cost_usd = fields.Float(
        string='Shown cost (USD)', digits=(16, 8), compute='_compute_shown_spend')

    # ── Display ──────────────────────────────────────────────────────
    display_name = fields.Char(
        string='Name',
        compute='_compute_display_name',
        store=True,
    )

    # ── Computes ─────────────────────────────────────────────────────

    @api.depends('turn', 'endpoint', 'cost_state', *SPEND)
    def _compute_shown_spend(self):
        """What each row shows: its own spend, or the subtotal of the turn on
        the row that closes it. The stored columns keep only their own."""
        from ..utils.usage_display import format_cost_label
        turns = {rec.turn for rec in self if rec.turn and rec.endpoint == TURN_CLOSE}
        # sudo: a step of the turn may be of another user; only its spend is read.
        totals = turn_subtotals(self.sudo().search_read(
            [('turn', 'in', list(turns))], ['turn', 'cost_state'] + list(SPEND),
        )) if turns else {}
        for rec in self:
            subtotal = totals.get(rec.turn) if rec.endpoint == TURN_CLOSE else None
            spend = subtotal or rec
            for name in SPEND:
                rec['shown_%s' % name] = spend[name]
            usd, state = spend['cost_usd'], spend['cost_state']
            if usd or state == 'known':
                label = format_cost_label(rec.env, usd)['label']
                # Part of it has no price: at least this much.
                rec.cost_display = ('Σ ' if subtotal else '') + (
                    '≥ %s' % label if state == 'unknown' else label
                )
            else:
                rec.cost_display = 'unknown' if state == 'unknown' else ''

    @api.depends('user_id', 'timestamp', 'endpoint', 'access_mode')
    def _compute_display_name(self):
        for record in self:
            user_name = record.user_id.name if record.user_id else 'No user'
            endpoint = record.endpoint or 'No endpoint'
            access = dict(record._fields['access_mode'].selection).get(
                record.access_mode, record.access_mode)
            ts = record.timestamp.strftime('%Y-%m-%d %H:%M:%S') if record.timestamp else 'No date'
            record.display_name = f"{user_name} - {access} - {endpoint} - {ts}"

    @api.model
    def _category_for(self, primitive, endpoint):
        """Deterministic functional category from the primitive and endpoint.

        Pure mapping (no DB lookups) so it is safe to call from anywhere,
        including the safe-logging cursor.
        """
        endpoint = endpoint or ''
        if primitive == 'system':
            return 'protocol'
        if primitive == 'tool':
            if endpoint == 'relaxaicode':
                return 'code'
            if endpoint == 'get_context':
                return 'context'
            if endpoint in ('confirm_write_operation', 'cancel_write_operation',
                            'test_write_confirmation',
                            'safe_plan_request', 'safe_plan_status',
                            'propose_safe_operations', 'get_safe_operation_status'):
                return 'verification'
            if endpoint == 'clean_system':
                return 'maintenance'
            if endpoint == 'get_context_usage_stats':
                return 'analytics'
            return 'query'
        if primitive == 'resource':
            return 'context' if endpoint.startswith('mcp://contexts/') else 'query'
        if primitive == 'prompt':
            return 'context'
        return 'query'

    @api.depends('primitive', 'endpoint')
    def _compute_category(self):
        for rec in self:
            rec.category = self._category_for(rec.primitive, rec.endpoint)

    @api.depends('client_label', 'origin')
    def _compute_client_display(self):
        labels = dict(self._fields['origin'].selection or [])
        for rec in self:
            name = (rec.client_label or '').strip()
            rec.client_display = name or labels.get(rec.origin) or rec.origin or ''

    def init(self):
        super().init()
        self._align_mcp_discovery_flow()
        self._align_tool_flow_label()
        self._align_turn_close_spend()
        self._align_connection_rows()

    @api.model
    def _align_turn_close_spend(self):
        """Leftover: the closing row of a turn had the total of the turn in the
        columns where each call has its own, so adding them counted twice. The
        total goes to its result. A row that already says it is left alone."""
        self.env.cr.execute(
            """
            WITH spent AS (
                SELECT turn,
                    SUM(COALESCE(prompt_tokens, 0)) FILTER (WHERE endpoint = %(round)s) AS p,
                    SUM(COALESCE(completion_tokens, 0)) FILTER (WHERE endpoint = %(round)s) AS c,
                    SUM(COALESCE(total_tokens, 0)) FILTER (WHERE endpoint = %(round)s) AS t,
                    SUM(COALESCE(cost_usd, 0)) FILTER (WHERE endpoint = %(round)s) AS usd,
                    SUM(COALESCE(total_tokens, 0)) FILTER (WHERE endpoint <> %(round)s) AS other_t,
                    SUM(COALESCE(cost_usd, 0)) FILTER (WHERE endpoint <> %(round)s) AS other_usd
                FROM ai_log
                WHERE turn IS NOT NULL AND endpoint <> %(close)s
                GROUP BY turn
            ), own AS (
                SELECT l.id,
                    GREATEST(COALESCE(l.prompt_tokens, 0) - COALESCE(s.p, 0), 0) AS p,
                    GREATEST(COALESCE(l.completion_tokens, 0) - COALESCE(s.c, 0), 0) AS c,
                    GREATEST(COALESCE(l.total_tokens, 0) - COALESCE(s.t, 0), 0) AS t,
                    CASE WHEN COALESCE(l.cost_usd, 0) - COALESCE(s.usd, 0) > 0.000001
                        THEN l.cost_usd - COALESCE(s.usd, 0) ELSE 0 END AS usd,
                    GREATEST(COALESCE(l.total_tokens, 0), COALESCE(s.t, 0))
                        + COALESCE(s.other_t, 0) AS all_t,
                    GREATEST(COALESCE(l.cost_usd, 0), COALESCE(s.usd, 0))
                        + COALESCE(s.other_usd, 0) AS all_usd
                FROM ai_log l LEFT JOIN spent s ON s.turn = l.turn
                WHERE l.endpoint = %(close)s
                    AND STRPOS(COALESCE(l.result_summary, ''), %(mark)s) = 0
            )
            UPDATE ai_log l SET
                prompt_tokens = own.p, completion_tokens = own.c,
                total_tokens = own.t, cost_usd = own.usd,
                cost_state = CASE WHEN own.usd > 0 OR own.t > 0 THEN l.cost_state END,
                result_summary = COALESCE(l.result_summary, '') || %(mark)s
                    || own.all_t::text || ' tokens · '
                    || ROUND(own.all_usd::numeric, 4)::text || ' USD'
            FROM own WHERE own.id = l.id AND (own.all_t > 0 OR own.all_usd > 0)
            """,
            {'round': ROUND, 'close': TURN_CLOSE, 'mark': TOTAL_MARK},
        )
        return self.env.cr.rowcount

    @api.model
    def _align_connection_rows(self):
        """Leftover: an MCP client connecting (discover, lists of tools) opened
        a turn for each message. It is protocol, no step of any question."""
        self.env.cr.execute(
            "UPDATE ai_log SET turn = NULL, turn_step = 0, flow = 'protocol' "
            "WHERE origin = 'mcp_client' AND primitive = 'system' "
            "AND endpoint NOT IN %s "
            "AND (turn IS NOT NULL OR flow IS DISTINCT FROM 'protocol')",
            (QUESTION_SYSTEM_STEPS,),
        )
        return self.env.cr.rowcount

    @api.model
    def _turn_close_vals(self, turn, total, summary, state):
        """Spend columns and result of the row that closes ``turn``."""
        from ..utils.usage_display import format_usage_chip
        Log = self.sudo()
        rows = [('turn', '=', turn), ('endpoint', '!=', TURN_CLOSE)] if turn else None
        rounds = read_sums(
            Log, rows + [('endpoint', '=', ROUND)], list(SPEND)) if rows else {}
        spent = read_sums(Log, rows, list(SPEND)) if rows else {}
        own = own_spend(total, rounds)
        whole = turn_total(own, spent)
        usage = {name: whole[name] for name in SPEND if name != 'cost_usd'}
        if whole['cost_usd'] or state == 'known':
            usage['cost'] = whole['cost_usd']
        label = format_usage_chip(self.env, usage)
        if label and state == 'unknown':
            label += ' (part of the cost is unknown)'
        return dict(
            own,
            cost_state=state if own['total_tokens'] or own['cost_usd'] else False,
            result_summary=with_total(summary, label),
        )

    @api.model
    def _align_tool_flow_label(self):
        """Leftover: the chat's tool rows called a tool by a nickname
        (Python, plan, plan status); it is the tool's own name, as from an
        MCP client."""
        label = (
            "'AI Engine -> Tool: ' || endpoint || CASE "
            "WHEN category = 'code' THEN ' (code)' "
            "WHEN access_mode = 'write' THEN ' (supervised)' ELSE '' END"
        )
        self.env.cr.execute(
            "UPDATE %s SET flow_label = %s "
            "WHERE flow = 'tool_call' AND primitive = 'tool' "
            "AND COALESCE(origin, '') <> 'mcp_client' "
            "AND flow_label IS DISTINCT FROM %s" % (self._table, label, label),
        )
        return self.env.cr.rowcount

    @api.model
    def _align_mcp_discovery_flow(self):
        """Leftover: discovery asked by an MCP client was stored as an MCP
        client row; it is Discovery, as from the chat."""
        self.env.cr.execute(
            "UPDATE %s SET flow = 'domain_index', "
            "flow_label = COALESCE(NULLIF(result_summary, ''), 'Discovery') "
            "WHERE origin = 'mcp_client' AND endpoint = 'domain_index' "
            "AND flow = 'external'" % self._table,
        )
        return self.env.cr.rowcount

    @api.depends('origin', 'primitive', 'endpoint', 'access_mode', 'category', 'result_summary')
    def _compute_flow(self):
        for rec in self:
            origin = rec.origin or ''
            prim = rec.primitive or ''
            ep = rec.endpoint or ''
            cat = rec.category or ''
            rs = rec.result_summary or ''

            # External MCP clients run their own model; Odoo only sees the
            # primitive call. Be honest: there is no local orchestrator here.
            # Discovery of the packs is Odoo's work (the decision provider),
            # whoever asked: it paints as Discovery for an MCP client too.
            if origin == 'mcp_client' and ep == 'domain_index':
                rec.flow = 'domain_index'
                rec.flow_label = rs or 'Discovery'
                continue
            if origin == 'mcp_client':
                verb = {
                    'tool': 'Tool',
                    'resource': 'Resource',
                    'prompt': 'Prompt',
                    'system': 'Protocol',
                    'llm': 'Model',
                }.get(prim, prim)
                rec.flow = 'protocol' if is_protocol(prim, ep) else 'external'
                rec.flow_label = 'MCP client -> %s: %s' % (verb, ep)
                continue

            # Internal orchestration (hosts / internal processes).
            if ep == CAPABILITY_SKIPPED:
                rec.flow = 'skipped'
                # Keep English: ai.log surface, shared with logs and AIs.
                rec.flow_label = rs or 'Not done'
            elif ep == 'provider_failover':
                rec.flow = 'failover'
                rec.flow_label = rs or 'Provider failover'
            elif ep == 'domain_index':
                rec.flow = 'domain_index'
                # Keep English: debug terminology shared with AIs / logs.
                rec.flow_label = rs or 'Discovery'
            elif ep == 'llm_response_hdr':
                rec.flow = 'llm_response'
                rec.flow_label = 'LLM -> AI Engine (intro/outro)'
            elif ep == 'orchestration_summary':
                # Logged with primitive='llm'; must win over the generic llm branch.
                rec.flow = 'turn_done'
                rec.flow_label = 'Turn completed'
            elif prim == 'llm':
                if ep == 'llm_response':
                    rec.flow = 'llm_response'
                    rec.flow_label = 'LLM -> AI Engine (response)'
                elif ep == 'llm_orchestration':
                    rec.flow = 'llm_request'
                    rec.flow_label = 'AI Engine -> LLM (request)'
                else:
                    rec.flow = 'llm_request'
                    rec.flow_label = 'AI Engine -> LLM (%s)' % ep
            elif prim == 'tool':
                # The tool's own name, as an MCP client row says it.
                tl = ep
                rec.flow = 'tool_call'
                if cat == 'code':
                    rec.flow_label = 'AI Engine -> Tool: %s (code)' % tl
                elif rec.access_mode == 'write':
                    rec.flow_label = 'AI Engine -> Tool: %s (supervised)' % tl
                else:
                    rec.flow_label = 'AI Engine -> Tool: %s' % tl
            elif prim in ('resource', 'prompt', 'system'):
                rec.flow = 'tool_call'
                rec.flow_label = 'AI Engine -> %s (context)' % ep
            else:
                rec.flow = 'other'
                rec.flow_label = '%s / %s' % (prim, ep)

    # ── Color legend (SINGLE SOURCE) ─────────────────────────────────
    # Canonical legend for the history colors. This is the ONLY place the
    # chips (color + label + icon) are defined; both the list-view legend
    # bar (JS) and the form-view banner render from here (via
    # ``render_flow_legend``), so grid and form never drift again.
    #   (background, text_color, label, italic, icon_key)
    # Icons: clean paths from pns_suite/design/AI/icons (no C2PA metadata).
    # Order = turn negotiation start → end, then outliers (failover, MCP).
    _FLOW_WRENCH = (
        '<path d="M20.6 3.9a5.4 5.4 0 0 0-7.2 7.0L5.1 19.2a2.1 2.1 0 0 0 '
        '3.0 3.0l8.3-8.3a5.4 5.4 0 0 0 7.0-7.2l-3.3 3.3-2.8-2.8 3.3-3.3z" '
        'fill="currentColor" stroke="none"/>'
    )
    _FLOW_ICON_INNER = {
        'discovery': (
            '<circle cx="10" cy="10" r="6.4"/>'
            '<line x1="14.9" y1="14.9" x2="21" y2="21"/>'
        ),
        'engine_to_llm_request': (
            '<line x1="4" y1="20" x2="19" y2="5"/>'
            '<polyline points="10,5 19,5 19,14"/>'
        ),
        'llm_to_engine_response': (
            '<line x1="20" y1="4" x2="5" y2="19"/>'
            '<polyline points="14,19 5,19 5,10"/>'
        ),
        'engine_to_tool': _FLOW_WRENCH,
        'safe_plan': (
            '<line x1="6.5" y1="3" x2="6.5" y2="21"/>'
            '<polygon points="6.5,4.5 18.5,8.2 6.5,11.9"/>'
        ),
        'turn_completed': (
            '<polyline points="4,13 9.5,18.5 20,6"/>'
        ),
        'provider_failover': (
            '<line x1="3" y1="9" x2="21" y2="9"/>'
            '<polyline points="17,5 21,9 17,13"/>'
            '<line x1="21" y1="16" x2="3" y2="16"/>'
            '<polyline points="7,12 3,16 7,20"/>'
        ),
        'capability_skipped': (
            # A crossed-out circle: the step was offered and did not happen.
            '<circle cx="12" cy="12" r="8.4"/>'
            '<line x1="6.1" y1="17.9" x2="17.9" y2="6.1"/>'
        ),
        'mcp_client_to_odoo': (
            # Same silhouette as Font Awesome fa-plug, rotated 90° CW so
            # the prongs do not read as cat ears at 15px.
            '<g transform="rotate(90 12 12)">'
            '<line x1="9" y1="3" x2="9" y2="8"/>'
            '<line x1="15" y1="3" x2="15" y2="8"/>'
            '<rect x="6" y="8" width="12" height="8" rx="1.8"/>'
            '<path d="M12 16v2.2c0 2 2.4 2 2.4 4.2"/>'
            '</g>'
        ),
        'mcp_protocol': (
            # Two linked rings: the client and Odoo get in touch.
            '<circle cx="8.6" cy="12" r="5.4"/>'
            '<circle cx="15.4" cy="12" r="5.4"/>'
        ),
    }
    # flow selection → icon key. 'other' has no drawing (do not invent).
    _FLOW_ICON_BY_TYPE = {
        'llm_request': 'engine_to_llm_request',
        'llm_response': 'llm_to_engine_response',
        'tool_call': 'engine_to_tool',
        'tool_result': 'engine_to_tool',
        'domain_index': 'discovery',
        'turn_done': 'turn_completed',
        'failover': 'provider_failover',
        'external': 'mcp_client_to_odoo',
        'protocol': 'mcp_protocol',
        'skipped': 'capability_skipped',
    }
    _FLOW_LEGEND = [
        ('#1565c0', '#ffffff', 'Discovery', False, 'discovery'),
        ('#008694', '#ffffff', 'AI Engine \u2192 LLM (request)', False,
         'engine_to_llm_request'),
        ('#1e7e34', '#ffffff', 'LLM \u2192 AI Engine (response)', False,
         'llm_to_engine_response'),
        ('#e67e00', '#ffffff', 'AI Engine \u2192 Tool', False, 'engine_to_tool'),
        ('#c0392b', '#ffffff', 'Supervised', False, 'safe_plan'),
        ('#37474f', '#ffffff', 'Turn completed', False, 'turn_completed'),
        ('#7b1fa2', '#ffffff', 'Provider failover', False, 'provider_failover'),
        ('#039BE5', '#ffffff', 'MCP client \u2192 Odoo', False,
         'mcp_client_to_odoo'),
        ('#90a4ae', '#ffffff', 'Protocol', False, 'mcp_protocol'),
        ('#78909c', '#ffffff', 'Not done', True, 'capability_skipped'),
    ]

    @classmethod
    def _flow_chip_icon_html(cls, icon_key):
        inner = cls._FLOW_ICON_INNER.get(icon_key)
        if not inner:
            return ''
        return (
            '<svg class="o_mcp_flow_chip_icon" width="15" height="15" '
            'viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="2.35" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true">%s</svg>' % inner
        )

    @api.model
    def render_flow_legend(self, layout='form'):
        """Build the color-legend HTML from the single source ``_FLOW_LEGEND``.

        ``layout='grid'`` returns the list-view bar (control-panel width, spend
        chip slot on the right, ``o_mcp_log_legend_bar`` for CSS);
        ``layout='form'`` returns the in-sheet banner. Both share the same chips.
        """
        chips = []
        for bg, fg, label, italic, icon_key in self._FLOW_LEGEND:
            style = (
                'background:%s;color:%s;padding:3px 8px;border-radius:3px;'
                'white-space:nowrap;display:inline-flex;align-items:center;'
                'gap:4px;' % (bg, fg)
            )
            if italic:
                style += 'font-style:italic;'
            chips.append(
                '<span class="o_mcp_flow_chip" style="%s">%s%s</span>'
                % (style, self._flow_chip_icon_html(icon_key), label)
            )
        chips_html = ''.join(chips)
        if layout == 'grid':
            return (
                '<div class="o_mcp_log_legend_bar">'
                '<div class="o_mcp_log_legend_chips">%s</div>'
                '<span class="o_mcp_log_usage_chip" hidden="hidden" '
                'role="status"></span>'
                '</div>'
                % chips_html
            )
        return (
            '<div style="display:flex;flex-wrap:wrap;gap:6px;'
            'padding:6px 0 10px 0;font-size:11px;line-height:1.4;">%s</div>'
            % chips_html
        )

    def _compute_flow_legend_html(self):
        legend = self.env['ai.log'].render_flow_legend(layout='form')
        for rec in self:
            rec.flow_legend_html = legend

    @classmethod
    def _icon_key_for_row(cls, flow, access_mode):
        if access_mode == 'write':
            return 'safe_plan'
        return cls._FLOW_ICON_BY_TYPE.get(flow or '')

    @api.depends('flow', 'access_mode', 'flow_label')
    def _compute_flow_icon_html(self):
        for rec in self:
            key = rec._icon_key_for_row(rec.flow, rec.access_mode)
            icon = rec._flow_chip_icon_html(key) if key else ''
            if not icon:
                rec.flow_icon_html = False
                continue
            rec.flow_icon_html = (
                '<span class="o_mcp_flow_row_icon" title="%s">%s</span>'
                % (html_escape(rec.flow_label or ''), icon)
            )

    @api.depends('prompt_data', 'result_summary')
    def _compute_compressed_fields(self):
        """Compressed versions of JSON fields for the list view."""
        for record in self:
            if record.prompt_data:
                try:
                    data = None
                    try:
                        data = json.loads(record.prompt_data)
                        if isinstance(data, str):
                            try:
                                data = json.loads(data)
                            except Exception:
                                pass
                    except json.JSONDecodeError:
                        try:
                            cleaned = record.prompt_data.replace('\\n', '\n').replace('\\"', '"').replace('\\t', '\t')
                            data = json.loads(cleaned)
                            if isinstance(data, str):
                                data = json.loads(data)
                        except Exception:
                            raise
                    compressed = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
                    compressed = re.sub(r'\s+', ' ', compressed).strip()
                    record.prompt_data_compressed = (
                        compressed[:47] + '...' if len(compressed) > 50 else compressed)
                except Exception:
                    text = record.prompt_data.strip()
                    try:
                        if text.startswith('"') and text.endswith('"'):
                            unescaped = json.loads(text)
                            if isinstance(unescaped, str):
                                text = unescaped
                    except Exception:
                        pass
                    text = text.replace('\\n', ' ').replace('\\"', '"').replace('\\t', ' ')
                    text = text.replace('\\r', ' ').replace('\\\\', '\\')
                    text = re.sub(r'\s+', ' ', text)
                    record.prompt_data_compressed = (
                        text[:47] + '...' if len(text) > 50 else text)
            else:
                record.prompt_data_compressed = ''

            if record.result_summary:
                text = record.result_summary.strip()
                text = text.replace('\\n', ' ').replace('\\"', '"')
                text = re.sub(r'\s+', ' ', text)
                record.result_summary_compressed = (
                    text[:147] + '...' if len(text) > 150 else text)
            else:
                record.result_summary_compressed = ''

    # ── Logging entry point ──────────────────────────────────────────

    @api.model
    def _create_log_entry(self, user_id, operation_type, tool_name, prompt_data=None,
                         result_data=None, result_summary=None, additional_info=None,
                         user_prompt=None, code_to_execute=None, agent_llm=None,
                         request_size_bytes=None, response_size_bytes=None,
                         request_type=None, prompt_tokens=None, completion_tokens=None,
                         total_tokens=None, cost_usd=None, usage=None,
                         turn=None, turn_step=None,
                         source_channel=None, remote_ip=None, client_label=None,
                         provider_id=None,
                         **legacy):
        """Create a log entry safely, on its own cursor, committing immediately.

        Parameter names are kept stable for callers; they map onto the model
        fields (``operation_type`` -> ``access_mode``, ``request_type`` ->
        ``primitive``, ``tool_name`` -> ``endpoint``, ``agent_llm`` ->
        ``model_name``, ``source_channel`` -> ``origin``). ``category`` is
        computed, so callers no longer pass a payload subtype.

        Args:
            user_id: ID of the user who executed the operation.
            operation_type: 'read' or 'write'.
            tool_name: MCP tool name, resource URI or prompt.
            request_type: MCP primitive ('system'/'tool'/'resource'/'prompt'/'llm').
            source_channel: a token of ``origin`` (door).
            agent_llm: Model that processed the request.

        Returns:
            ai.log record, or None on error (logging never breaks operations).
        """
        if test_is_running(self.env):
            return None
        _logger.info(f"TRACE_MCP: _create_log_entry START - Endpoint: {tool_name}, User: {user_id}")
        # Odoo 14: every environment of the thread shares one write queue,
        # and committing the log cursor flushes it. The caller's pending
        # writes must reach the caller's own transaction first.
        # That flush runs on the caller's cursor, outside the guard below: a
        # database error there means the caller's transaction is already dead.
        # Hiding it leaves the request on a broken cursor (InFailedSqlTransaction
        # on its next query) and stops Odoo from retrying a concurrent-update
        # clash, so it goes up. Only the log's own cursor is guarded.
        try:
            flush_all = getattr(self.env, 'flush_all', None)
            if flush_all is not None:
                flush_all()  # Odoo 16+
            else:
                self.env['base'].flush()  # Odoo 14/15
        except psycopg2.Error:
            raise
        except Exception:
            _logger.warning("TRACE_MCP: caller's pending writes not flushed", exc_info=True)
        try:
            new_cr = self.env.registry.cursor()
            try:
                # The step is checked against the rows other processes have
                # just written: each query must see them, not a snapshot
                # taken before waiting for the lock.
                new_cr.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
                env_log = api.Environment(new_cr, SUPERUSER_ID, {})

                primitive = (request_type or 'tool')
                if primitive == 'LLM':
                    primitive = 'llm'

                prompt_json = None
                if prompt_data is not None:
                    try:
                        prompt_json = json.dumps(prompt_data, indent=2, default=str, ensure_ascii=False)
                    except Exception as e:
                        prompt_json = f"Error serializing prompt: {str(e)}\nData: {str(prompt_data)[:1000]}"

                result_json = None
                if result_data is not None:
                    try:
                        if isinstance(result_data, dict) and 'content' in result_data:
                            content = result_data.get('content', [])
                            if content and isinstance(content, list) and len(content) > 0:
                                first_item = content[0]
                                if isinstance(first_item, dict) and 'text' in first_item and isinstance(first_item['text'], str):
                                    result_json = first_item['text']
                                else:
                                    result_json = json.dumps(result_data, indent=2, default=str, ensure_ascii=False)
                            else:
                                result_json = json.dumps(result_data, indent=2, default=str, ensure_ascii=False)
                        else:
                            result_json = json.dumps(result_data, indent=2, default=str, ensure_ascii=False)
                    except Exception as e:
                        result_json = f"Error serializing result: {str(e)}\nData: {str(result_data)[:1000]}"

                max_length = 100000  # ~100KB per field
                if prompt_json and len(prompt_json) > max_length:
                    prompt_json = prompt_json[:max_length] + "\n... (truncated)"
                if result_json and len(result_json) > max_length:
                    result_json = result_json[:max_length] + "\n... (truncated)"

                if request_size_bytes is None:
                    request_size_bytes = len(prompt_json.encode('utf-8')) if prompt_json else 0
                if response_size_bytes is None:
                    response_size_bytes = len(result_json.encode('utf-8')) if result_json else 0

                user_prompt_limited = None
                if user_prompt:
                    user_prompt_limited = user_prompt[:max_length] if len(user_prompt) > max_length else user_prompt

                code_to_execute_limited = None
                if code_to_execute:
                    code_to_execute_limited = code_to_execute[:max_length] if len(code_to_execute) > max_length else code_to_execute

                if usage:
                    from ..utils.llm_usage import usage_log_fields
                    _pt, _ct, _tt, _cost = usage_log_fields(usage)
                    if prompt_tokens is None:
                        prompt_tokens = _pt
                    if completion_tokens is None:
                        completion_tokens = _ct
                    if total_tokens is None:
                        total_tokens = _tt
                    if cost_usd is None:
                        cost_usd = _cost
                from ..utils.model_price import cost_state
                _cost_state = cost_state(
                    usage, cost_usd,
                    prompt_tokens or completion_tokens or total_tokens,
                )

                # Capture remote IP centrally when the caller did not provide it.
                from ..utils.mcp_logging import (
                    known_doors,
                    normalize_remote_ip,
                    request_log_stamp,
                    resolve_client_label,
                )
                remote_ip = normalize_remote_ip(remote_ip)
                ctx = self.env.context or {}
                stamp = request_log_stamp()
                if not source_channel:
                    source_channel = (
                        ctx.get('mcp_source_channel')
                        or stamp.get('source_channel')
                    )
                if not client_label:
                    client_label = (
                        ctx.get('mcp_client_label')
                        or stamp.get('client_label')
                    )
                origin = source_channel or 'internal'
                if origin not in known_doors(env_log):
                    origin = 'internal'
                client_label = resolve_client_label(
                    env_log, user_id, origin, explicit=client_label,
                )

                if provider_id in (None, False, 0) and isinstance(prompt_data, dict):
                    provider_id = prompt_data.get('provider_id')
                try:
                    provider_id = int(provider_id) if provider_id else False
                except (TypeError, ValueError):
                    provider_id = False

                turn = turn[:8] if turn else None
                if turn and turn_step:
                    turn_step = free_step(new_cr, turn, turn_step)
                close = {}
                if tool_name == TURN_CLOSE:
                    close = env_log['ai.log']._turn_close_vals(turn, {
                        'prompt_tokens': prompt_tokens,
                        'completion_tokens': completion_tokens,
                        'total_tokens': total_tokens,
                        'cost_usd': cost_usd,
                    }, result_summary, _cost_state)

                log_entry = env_log['ai.log'].create(dict({
                    'user_id': user_id,
                    'timestamp': fields.Datetime.now(),
                    'access_mode': operation_type,
                    'primitive': primitive,
                    'endpoint': tool_name,
                    'provider_id': provider_id,
                    'prompt_data': prompt_json,
                    'result_data': result_json,
                    'result_summary': result_summary[:5000] if result_summary and len(result_summary) > 5000 else result_summary,
                    'additional_info': additional_info[:5000] if additional_info and len(additional_info) > 5000 else additional_info,
                    'user_prompt': user_prompt_limited,
                    'code_to_execute': code_to_execute_limited,
                    'model_name': agent_llm[:255] if agent_llm and len(agent_llm) > 255 else agent_llm,
                    'request_size_bytes': request_size_bytes,
                    'response_size_bytes': response_size_bytes,
                    'prompt_tokens': prompt_tokens,
                    'completion_tokens': completion_tokens,
                    'total_tokens': total_tokens,
                    'cost_usd': cost_usd,
                    'cost_state': _cost_state or False,
                    'turn': turn,
                    'turn_step': turn_step or 0,
                    'origin': origin,
                    'remote_ip': remote_ip,
                    'client_label': client_label[:255] if client_label else None,
                }, **close))

                log_id = log_entry.id
                if new_cr:
                    new_cr.commit()
                _logger.info(f"MCP: _create_log_entry SUCCESS - ID: {log_id}")
                return log_entry
            finally:
                if new_cr:
                    new_cr.close()
        except Exception as e:
            # Never let a logging failure break the actual operation.
            _logger.exception("TRACE_MCP: CRITICAL FAILURE creating log entry (Safe Transaction): %s", str(e))
            return None

    # ── Maintenance ──────────────────────────────────────────────────

    @api.model
    def _delete_oldest_logs(self, keep_count=None):
        """Delete the oldest logs, keeping the most recent ones.

        Args:
            keep_count: Number of most recent logs to keep. If None, deletes all.

        Returns:
            dict: Notification action with the result.
        """
        total_count = self.sudo().search_count([])
        if total_count == 0:
            return mcp_ui.client_notification(
                _('Information'),
                _('No logs to delete.'),
                notification_type='info',
                sticky=False,
                reload=True,
            )

        if keep_count is None:
            logs_to_delete = self.sudo().search([])
            deleted_count = len(logs_to_delete)
            logs_to_delete.unlink()
            message = _('All logs deleted (%s record(s))') % deleted_count
        else:
            recent_logs = self.sudo().search([], order='timestamp desc', limit=keep_count)
            recent_ids = recent_logs.ids
            logs_to_delete = self.sudo().search([('id', 'not in', recent_ids)])
            deleted_count = len(logs_to_delete)
            logs_to_delete.unlink()
            message = _('%(deleted)s old log(s) deleted, keeping the %(kept)s most recent') % {
                'deleted': deleted_count, 'kept': keep_count,
            }

        return mcp_ui.client_notification(
            _('Log Deletion'),
            message,
            sticky=False,
            reload=True,
        )

    @api.model
    def _cron_purge_old_logs(self):
        """Delete rows older than the retention an admin set. Unset = keep.

        Nothing is purged until a person fixes the days in Settings: an
        update must not start deleting the audit trail on its own.
        """
        from datetime import timedelta
        raw = self.env['ir.config_parameter'].sudo().get_param(
            LOG_RETENTION_PARAM,
        )
        if raw is None or raw is False or str(raw).strip() == '':
            return 0
        try:
            days = int(raw)
        except (TypeError, ValueError):
            return 0
        if days <= 0:
            return 0
        cutoff = fields.Datetime.now() - timedelta(days=days)
        old = self.sudo().search([('timestamp', '<', cutoff)])
        count = len(old)
        if count:
            old.unlink()
            _logger.info('ai.log: purged %d row(s) older than %d days', count, days)
        return count

    @api.model
    def get_user_usage_summary(self, domain=None, days=30):
        """Aggregate LLM spend for rows matching ``domain`` (Activity list filter).

        When ``domain`` is passed (from the list search model), totals reflect
        the current filter plus ``ir.rule``. The row that closes a turn is its
        subtotal: when it is in the filter the turn counts once, whole, and its
        steps are not added again; see ``docs/llm_usage_metering.md``.

        Legacy callers without ``domain`` keep the old 30-day / own-user window.
        """
        from datetime import timedelta

        from ..utils.display_currency import get_display_currency
        from ..utils.usage_display import format_usage_chip

        window = None
        if domain is not None:
            base = list(domain)
        else:
            try:
                window = max(1, min(int(days or 30), 366))
            except (TypeError, ValueError):
                window = 30
            since = fields.Datetime.now() - timedelta(days=window)
            base = [
                ('user_id', '=', self.env.uid),
                ('primitive', '=', 'llm'),
                ('timestamp', '>=', since),
            ]
        names = ['total_tokens', 'cost_usd']
        closed = list(set(self.search(
            base + [('endpoint', '=', TURN_CLOSE), ('turn', '!=', False)],
        ).mapped('turn')))
        sums = read_sums(self, base + [('turn', 'not in', closed)] if closed else base, names)
        if closed:
            # sudo: the same subtotal the closing row shows.
            whole = read_sums(self.sudo(), [('turn', 'in', closed)], names)
            sums = {name: sums[name] + whole[name] for name in names}
        total_tokens = int(sums['total_tokens'])
        cost_usd = float(sums['cost_usd'])
        usage = {}
        if total_tokens:
            usage['total_tokens'] = total_tokens
        if cost_usd:
            usage['cost'] = cost_usd
        chip = format_usage_chip(self.env, usage) if usage else ''
        return {
            'days': window,
            'total_tokens': total_tokens,
            'cost_usd': cost_usd,
            'display_currency': get_display_currency(self.env),
            'spend_label': chip,
            'filtered': domain is not None,
        }

    # ── Export ───────────────────────────────────────────────────────

    _LOG_EXPORT_ONLY = (
        'timestamp', 'client_display', 'access_mode', 'primitive', 'endpoint',
        'category', 'flow', 'flow_label', 'turn', 'turn_step',
        'model_name', 'result_summary',
    )

    @api.model
    def action_export_logs(self, *args, **kwargs):
        """Export all AI operation log entries to a downloadable JSON file.

        Export-only (logs are operational data, not config). Bodies and
        token payloads stay out via ``only_fields``.
        """
        ensure_ai_admin(self.env)
        logs = self.search([])
        if not logs:
            return mcp_ui.open_json_export_empty_wizard(
                self.env,
                dialog_title=_('Export'),
                message=_('There are no log entries to export.'),
            )
        export_data = [
            export_record_dict(
                rec,
                only_fields=self._LOG_EXPORT_ONLY,
                extra={'user': rec.user_id.name or ''},
            )
            for rec in logs
        ]
        filename = mcp_ui.build_export_filename(self.env, 'ai_logs', 'json')
        attachment = mcp_ui.write_json_attachment(
            self.env, filename, export_data,
        )
        return mcp_ui.open_json_export_wizard(
            self.env,
            dialog_title=_('Export result'),
            summary_text=_('%s log entry(ies) exported.') % len(export_data),
            count=len(export_data),
            attachment=attachment,
        )
