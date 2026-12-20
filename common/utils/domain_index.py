# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Deterministic domain index: match user text against routing entries.

Pure helpers (no ``env``). The routing entries (target code + triggers +
priority + soft_depends) now live as ``ai.context`` rows with
``context_type='discovery'`` and are composed in
``ai.context.get_discovery_entries`` — see
``docs/decisions/domain_index_dynamic_load.md``. This module keeps only the
env-free scoring/formatting helpers.

A hit's *effect* depends on ``target_kind`` (same channel, different payload):
domain pack body, short ``api_call`` hint, or (phase 2) whitelist hint.
"""
from __future__ import annotations

import json
import logging
import re
import time
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

_logger = logging.getLogger(__name__)

DEFAULT_MAX_PACKS = 2
DEFAULT_MAX_SERVICES = 4
# Single kill-switch (Settings → AI Engine). Default ON.
INJECT_ICP_KEY = 'pns_ai_mcp.domain_index_inject'
# Legacy observation flag (removed from product; migrate may delete the ICP).
LEGACY_SHADOW_ICP_KEY = 'pns_ai_mcp.domain_index_shadow'

TARGET_KIND_DOMAIN = 'domain'
TARGET_KIND_API_SERVER = 'api_server'
TARGET_KIND_URL_WHITELIST = 'url_whitelist'


def entry_target_kind(entry: Dict[str, Any]) -> str:
    """Normalize ``target_kind``; missing/empty means a domain pack (compat)."""
    kind = str(entry.get('target_kind') or TARGET_KIND_DOMAIN).strip()
    return kind or TARGET_KIND_DOMAIN


def filter_entries_by_kind(
    entries: Sequence[Dict[str, Any]],
    kind: str,
) -> List[Dict[str, Any]]:
    want = (kind or TARGET_KIND_DOMAIN).strip() or TARGET_KIND_DOMAIN
    return [e for e in (entries or []) if entry_target_kind(e) == want]


def detection_row_code(server_code: str, locale: str = '') -> str:
    """Stable discovery ``code`` for an ``ai.api.server`` detection row."""
    safe = re.sub(r'[^a-zA-Z0-9_]+', '_', (server_code or '').strip())
    safe = safe.strip('_').lower() or 'server'
    base = 'discovery_api_%s' % safe
    loc = (locale or '').strip().replace('-', '_')
    return '%s_%s' % (base, loc) if loc else base


def compose_discovery_entries(
    rows: Sequence[Dict[str, Any]],
    *,
    core_codes: Optional[Set[str]] = None,
    active_server_codes: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """Locale-collapsed rows → matchable index entries.

    Each *row* is already the chosen locale variant and has ``target``,
    optional ``target_kind``, ``triggers``, ``priority``, ``soft_depends``.
    Domain rows that target core, and ``api_server`` rows whose server is
    missing or inactive, are soft-skipped (same idea as orphan packs).
    """
    core = set(core_codes or ())
    servers = set(active_server_codes or ())
    entries: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, str]] = set()
    for row in rows or []:
        kind = entry_target_kind(row)
        target = (row.get('target') or row.get('code') or '')
        target = str(target).strip()
        if not target:
            continue
        if kind == TARGET_KIND_DOMAIN and target in core:
            continue
        if kind == TARGET_KIND_API_SERVER and target not in servers:
            continue
        key = (kind, target)
        if key in seen:
            continue
        seen.add(key)
        soft = [
            str(s).strip()
            for s in (row.get('soft_depends') or [])
            if str(s).strip()
        ]
        entries.append({
            'code': target,
            'target_kind': kind,
            'triggers': list(row.get('triggers') or []),
            'priority': int(row.get('priority') or 0),
            'soft_depends': soft,
            'source_module': row.get('source_module') or '',
        })
    return entries


def indexed_codes_from_entries(entries: Sequence[Dict[str, Any]]) -> set:
    """Turn-scoped **domain** codes (primary + soft_depends).

    ``api_server`` / whitelist hits do not occupy the pack cache exclusion
    set — they are hints, not context bodies.
    """
    codes = set()
    for entry in entries or []:
        if entry_target_kind(entry) != TARGET_KIND_DOMAIN:
            continue
        code = (entry.get('code') or '').strip()
        if code:
            codes.add(code)
        for dep in entry.get('soft_depends') or []:
            dep_c = str(dep).strip()
            if dep_c:
                codes.add(dep_c)
    return codes


def icp_flag_enabled(raw, default=True) -> bool:
    """Parse ICP string; missing/empty uses ``default``."""
    if raw is None or raw is False or str(raw).strip() == '':
        return bool(default)
    return str(raw).strip().lower() not in ('0', 'false', 'no', 'off')


def strip_accents(text: str) -> str:
    if not text:
        return ''
    norm = unicodedata.normalize('NFKD', text)
    return ''.join(ch for ch in norm if not unicodedata.combining(ch))


def normalize_text(text: str) -> str:
    return strip_accents((text or '').lower())


def _word_pattern(trigger: str) -> re.Pattern:
    """Whole-word-ish match; multi-word triggers match as substring phrase."""
    t = normalize_text(trigger).strip()
    if ' ' in t:
        return re.compile(re.escape(t))
    return re.compile(r'(?<!\w)%s(?!\w)' % re.escape(t))


def score_entry(norm_message: str, entry: Dict[str, Any]) -> Tuple[int, List[str]]:
    hits = []
    score = 0
    for trigger in entry.get('triggers') or []:
        pat = _word_pattern(trigger)
        if pat.search(norm_message):
            hits.append(trigger)
            # Longer triggers weigh more (phrase > token).
            score += max(1, len(normalize_text(trigger).split()))
    return score, hits


def match_domains(
    message: str,
    entries: Sequence[Dict[str, Any]],
    *,
    max_packs: int = DEFAULT_MAX_PACKS,
) -> Dict[str, Any]:
    """Return ranked domain codes for ``message``.

    Output::
        {
          'codes': [...],           # primary + soft_depends, capped
          'matches': [{'code', 'score', 'priority', 'hits'}, ...],
          'elapsed_ms': float,
        }
    """
    t0 = time.perf_counter()
    norm = normalize_text(message)
    ranked = []
    for entry in entries:
        score, hits = score_entry(norm, entry)
        if score <= 0:
            continue
        ranked.append({
            'code': entry['code'],
            'target_kind': entry_target_kind(entry),
            'score': score,
            'priority': int(entry.get('priority') or 0),
            'hits': hits,
            'soft_depends': list(entry.get('soft_depends') or []),
        })
    ranked.sort(key=lambda m: (m['score'], m['priority']), reverse=True)
    primary = ranked[: max(0, int(max_packs or 0))]
    codes: List[str] = []
    for m in primary:
        if m['code'] not in codes:
            codes.append(m['code'])
        for dep in m.get('soft_depends') or []:
            if dep not in codes:
                codes.append(dep)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        'codes': codes,
        'matches': ranked,
        'elapsed_ms': elapsed_ms,
    }


def parse_domain_codes(raw: Any) -> List[str]:
    """Normalize a stored or inbound list of domain pack codes."""
    if not raw:
        return []
    if isinstance(raw, dict):
        return [str(c).strip() for c in raw if str(c).strip()]
    if isinstance(raw, (list, tuple)):
        return [str(c).strip() for c in raw if str(c).strip()]
    text = str(raw).strip()
    if not text:
        return []
    if text[0] in '[{':
        try:
            parsed = json.loads(text)
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, dict):
            return [str(c).strip() for c in parsed if str(c).strip()]
        if isinstance(parsed, list):
            return [str(c).strip() for c in parsed if str(c).strip()]
    return [c.strip() for c in text.split(',') if c.strip()]


def parse_domain_ages(raw: Any) -> Dict[str, int]:
    """``{code: n}`` — turns a pack has been on the table. List → all ``1``."""
    if not raw:
        return {}
    if isinstance(raw, dict):
        out: Dict[str, int] = {}
        for key, val in raw.items():
            code = str(key).strip()
            if not code:
                continue
            try:
                n = int(val)
            except (TypeError, ValueError):
                n = 1
            out[code] = n if n >= 1 else 1
        return out
    if isinstance(raw, str):
        text = raw.strip()
        if text.startswith('{'):
            try:
                parsed = json.loads(text)
            except (TypeError, ValueError):
                parsed = None
            if isinstance(parsed, dict):
                return parse_domain_ages(parsed)
    return {code: 1 for code in parse_domain_codes(raw)}


def age_domain_codes(
    codes: Sequence[str],
    matched: Sequence[str],
    prior_ages: Optional[Any] = None,
) -> Dict[str, int]:
    """Rematch → ``1``. Only carried → previous ``n`` + 1. Does not drop."""
    matched_set = set(parse_domain_codes(matched))
    prior = parse_domain_ages(prior_ages)
    ages: Dict[str, int] = {}
    for code in parse_domain_codes(codes):
        if code in matched_set:
            ages[code] = 1
        else:
            ages[code] = int(prior.get(code) or 1) + 1
    return ages


def format_codes_with_age(
    ages: Optional[Dict[str, int]],
    codes: Optional[Sequence[str]] = None,
) -> str:
    """``invoice_concepts (1), custom_acme_crm_team (2)``."""
    order = parse_domain_codes(codes if codes is not None else list(ages or []))
    parts = []
    age_map = parse_domain_ages(ages)
    for code in order:
        parts.append('%s (%s)' % (code, age_map.get(code, 1)))
    return ', '.join(parts)


def skill_domain_context_codes(
    skill_codes: Optional[Sequence[str]],
    indexed_targets: Optional[Any] = None,
) -> List[str]:
    """Skill context codes that discovery can inject. No handwritten list.

    ``indexed_targets`` is the live domain-index set (entry codes +
    soft_depends). Core / always-on contexts on the skill are dropped.
    """
    if isinstance(indexed_targets, set):
        allowed = {str(c).strip() for c in indexed_targets if str(c).strip()}
    else:
        allowed = set(parse_domain_codes(indexed_targets))
    out: List[str] = []
    for code in parse_domain_codes(skill_codes):
        if code in allowed and code not in out:
            out.append(code)
    return out


def union_domain_codes(
    matched: Sequence[str],
    carried: Sequence[str],
    keep_disjoint: bool = False,
) -> Dict[str, Any]:
    """This sentence's packs, plus the previous turn only when it is the same topic.

    A follow-up that matches nothing stays on the previous packs (sticky).
    Overlap keeps those previous packs and adds the new ones.
    A sentence that names packs and shares none with the previous turn
    drops the previous packs: one topic at a time.

    ``keep_disjoint=True`` is the skill path: the slash adds its packs
    and still keeps the conversation packs.

    Matched codes stay first. Carried codes that are already matched are
    not listed again under ``carried``.
    """
    matched_codes = parse_domain_codes(matched)
    carried_codes = parse_domain_codes(carried)
    if matched_codes and not keep_disjoint and not (
        set(matched_codes) & set(carried_codes)
    ):
        carried_codes = []
    carried_only: List[str] = []
    seen = set(matched_codes)
    for code in carried_codes:
        if code in seen:
            continue
        seen.add(code)
        carried_only.append(code)
    codes = list(matched_codes) + carried_only
    if matched_codes and carried_only:
        mode = 'union'
    elif matched_codes:
        mode = 'injected'
    elif carried_only:
        mode = 'sticky'
    else:
        mode = 'none'
    return {
        'codes': codes,
        'matched': matched_codes,
        'carried': carried_only,
        'mode': mode,
    }


def add_host_session_packs(
    codes: Sequence[str],
    host_session_packs: Optional[Sequence[str]] = None,
) -> List[str]:
    """``codes`` plus the packs the host's session keeps on every turn.

    The session keeps a pack because of its own state (an open page), not
    because of the words. A topic change does not drop it, and it does
    not count as matched by this sentence.
    """
    out = parse_domain_codes(codes)
    for code in parse_domain_codes(host_session_packs):
        if code not in out:
            out.append(code)
    return out


def format_inject_header(
    codes: Sequence[str],
    elapsed_ms: float,
    carried: Optional[Sequence[str]] = None,
) -> str:
    """Section header before turn-scoped domain bodies."""
    if not codes:
        return ''
    carried_codes = [
        str(c).strip()
        for c in (carried or [])
        if str(c).strip() and str(c).strip() in set(codes)
    ]
    extra = ''
    if carried_codes:
        extra = ' previous_turn=%s' % ','.join(carried_codes)
    return (
        '\n\n---\n[DOMAIN_PACKS codes=%s%s elapsed_ms=%.2f]\n'
        % (','.join(codes), extra, float(elapsed_ms or 0.0))
    )


def format_service_detect_hint(service_codes: Sequence[str]) -> str:
    """Short hint for the ``api_server`` codes this turn kept.

    Takes the codes discovery decided on, never the word matches: a server
    the decision provider turned down must not reach the prompt.
    Cheap: does not consume the 1–2 domain-pack budget. No vendor literals.
    """
    codes: List[str] = []
    for one in service_codes or []:
        code = str(one or '').strip()
        if code and code not in codes:
            codes.append(code)
    if not codes:
        return ''
    listed = ', '.join(codes)
    return (
        '\n\n---\n[EXTERNAL_SERVICE codes=%s]\n'
        'Matched external service: use propose api_call with server code %s. '
        'Its usage guide and tools follow; do not inspect ai.api.server.\n'
        % (listed, listed)
    )


def format_index_catalog(entries: Sequence[Dict[str, Any]], max_entries: int = 48) -> str:
    """Compact always-available index for MCP clients without a query yet.

    Lists **domain** ``code`` + a few triggers so the model can
    ``get_context(code)`` or re-call ``system_prompt`` with ``query``.
    Service rows are not packs and stay out of this listing.
    """
    domain_entries = filter_entries_by_kind(entries, TARGET_KIND_DOMAIN)
    if not domain_entries:
        return ''
    lines = [
        '',
        '---',
        '[DOMAIN_INDEX catalog — pass arguments.query on prompts/get(system_prompt) '
        'to inject matched pack bodies; or get_context(context_name=<code>)]',
    ]
    shown = 0
    for entry in domain_entries:
        code = (entry.get('code') or '').strip()
        if not code:
            continue
        triggers = [
            str(t).strip() for t in (entry.get('triggers') or []) if str(t).strip()
        ][:6]
        trig_txt = ', '.join(triggers) if triggers else '—'
        lines.append('- %s: %s' % (code, trig_txt))
        shown += 1
        if shown >= max_entries:
            lines.append('… (%s more packs in index)' % (len(domain_entries) - shown))
            break
    return '\n'.join(lines)


# Identity tokens that are protocol noise, not spoken vocabulary.
_IDENTITY_STOP = frozenset({
    'api', 'server', 'http', 'https', 'www', 'mcp', 'openapi', 'swagger',
    'json', 'the', 'and', 'for', 'of',
})
DETECTION_TRIGGER_CAP = 24
DETECTION_TRIGGER_SCHEMA = {
    'triggers': {
        'type': 'array',
        'desc': (
            'Short spoken words or phrases a user would say to name this '
            'external service or its typical tasks. Locale-specific. '
            'No secrets, no URLs, no invented server codes.'
        ),
    },
}


def identity_detection_triggers(code: str, name: str) -> List[str]:
    """Zero-cost tokens from server code + name (same idea as skill key=value)."""
    raw: List[str] = []
    code = (code or '').strip()
    name = (name or '').strip()
    if code:
        raw.append(code)
        raw.extend(re.split(r'[^0-9A-Za-z]+', code))
    if name:
        raw.extend(re.split(r'[\s,/;|]+', name))
    return merge_trigger_lists(raw)


def merge_trigger_lists(*groups: Sequence[Any]) -> List[str]:
    """Dedupe by accent-folded key; keep first spelling; cap each list.

    The cap is per group, not per result: a generic list and a locale list
    each keep up to ``DETECTION_TRIGGER_CAP`` of their own words, so a long
    generic list never pushes the locale words out.
    """
    out: List[str] = []
    seen = set()
    for group in groups:
        taken = 0
        for item in group or []:
            text = str(item).strip()
            if len(text) < 2:
                continue
            key = normalize_text(text)
            if not key or key in seen or key in _IDENTITY_STOP:
                continue
            seen.add(key)
            out.append(text)
            taken += 1
            if taken >= DETECTION_TRIGGER_CAP:
                break
    return out


def build_detection_triggers_prompt(
    *,
    locale: str,
    code: str,
    name: str,
    usage_guide: str,
    already: Sequence[str],
) -> Tuple[str, str]:
    """Short JSON extraction prompt — same family as skill ``param_schema``.

    No tools, no ReAct. The model only fills the ``triggers`` array.
    """
    locale = (locale or '').strip()
    already_txt = ', '.join(already) if already else '—'
    guide = (usage_guide or '').strip()
    if len(guide) > 1500:
        guide = guide[:1500] + '…'
    system = (
        'You are a parameter-extraction function. Return EXCLUSIVELY a valid '
        'JSON object (no prose, no markdown fences) with EXACTLY the key '
        '"triggers" (array of short strings).\n'
        'Locale: %s.\n'
        'Rules: do NOT invent a different server code; do NOT copy secrets, '
        'tokens, URLs or header names; prefer spoken vocabulary for this '
        'locale; keep items short; do NOT add payroll, salary, wage, invoice, '
        'or map words — only tasks the usage guide describes; if the guide is '
        'empty or nothing useful remains beyond the already-extracted tokens, '
        'return {"triggers": []}. Reply with JSON only.'
        % (locale or 'neutral')
    )
    user = (
        'Server code: %s\n'
        'Server name: %s\n'
        'Usage guide:\n%s\n'
        'Already extracted (keep these, add locale synonyms only):\n%s\n'
        % (code or '', name or code or '', guide or '—', already_txt)
    )
    return system, user


# Decision-model Choice (closed pack list). Not a chat completion.
NONE_PACK_CHOICE = 'none'
CHOICE_CARDINALITY = 255
PACK_CHOICE_INSTRUCTIONS = (
    'Which domain pack does this message ask for? '
    'Pick none if it does not ask for any of these packs.'
)
NONE_PACK_TEXT = 'The message does not ask about any of these packs.'
# Fixed option next to the packs: the user asks what the assistant itself
# knows. The decision model reads this text in any language; no word list.
CATALOG_PACK_CHOICE = 'catalog'
CATALOG_PACK_TEXT = (
    'The message asks what the assistant itself knows: which knowledge '
    'packs, contexts, company terms or rules it has. Not a question about '
    'business data.'
)
CATALOG_HEADER = (
    '\n\n---\n[KNOWLEDGE_CATALOGUE] The user asks what you know. These are '
    'the packs you load on demand (code: what each one covers). Your '
    'standing knowledge (company terms, rules) comes with this list or is '
    'already in your prompt. '
    'Answer from both; do not invent packs.\n'
)
# The words shortlist services; the decision provider confirms one.
SERVICE_CHOICE_INSTRUCTIONS = (
    'Which external service does this message ask to use? '
    'Pick none if it does not ask to use any of them.'
)
SERVICE_CHOICE_TEXT = 'The message asks to use the external service %s (%s).'
NONE_SERVICE_TEXT = 'The message does not ask to use any of these services.'
TOPIC_SAME_CHOICE = 'yes'
TOPIC_CHOICE_INSTRUCTIONS = (
    'Does this message continue the subject of the previous message? '
    'Pick yes only if it refines, reorders, restyles or asks more about '
    'the same subject. Pick none if it asks for something else.'
)
TOPIC_CHOICE_CRITERIA = {
    TOPIC_SAME_CHOICE: 'The message continues the previous subject.',
    NONE_PACK_CHOICE: 'The message is a new subject.',
}


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [
            str(part.get('text') or '') for part in content
            if isinstance(part, dict) and part.get('type') == 'text'
        ]
        return '\n'.join(p for p in parts if p).strip()
    return ''


def topic_choice_text(message: str, history: Optional[Sequence[Any]] = None) -> str:
    """What the topic Choice reads: the previous user message, then this one.

    Asked alone, «add three filter buttons» looks like a new subject. The
    question is about the previous subject, so it has to see it.
    """
    previous = ''
    for item in reversed(list(history or [])):
        if isinstance(item, dict) and item.get('role') == 'user':
            previous = _message_text(item.get('content'))
            if previous:
                break
    message = (message or '').strip()
    if not previous:
        return message
    return 'Previous message:\n%s\n\nThis message:\n%s' % (previous, message)


def needs_topic_continuity(
    matched: Optional[Sequence[str]] = None,
    prior_codes: Optional[Any] = None,
    has_prior_query: bool = False,
) -> bool:
    """True when this sentence hit no pack and the previous turn left state.

    A miss is either a refine («sort it») or a new subject. The word list
    cannot tell them apart. The caller asks a yes/none Choice.
    """
    if parse_domain_codes(matched):
        return False
    return bool(parse_domain_codes(prior_codes)) or bool(has_prior_query)


def needs_topic_switch_check(
    matched: Optional[Sequence[str]] = None,
    prior_codes: Optional[Any] = None,
    has_prior_query: bool = False,
) -> bool:
    """True when this sentence names packs, none of the previous turn's, and rows are left.

    Another pack is often a new subject, and sometimes the same rows in
    another shape («now put it in a page»). The word list cannot tell
    them apart. The caller asks the same yes/none Choice as for a miss.
    """
    named = set(parse_domain_codes(matched))
    prior = set(parse_domain_codes(prior_codes))
    return bool(named) and bool(prior) and not (named & prior) and bool(
        has_prior_query
    )


def accept_topic_same(answer: Optional[Dict[str, Any]], min_confidence: Any) -> bool:
    """True only on an accepted yes. None, a miss, or a low bar is no."""
    if not answer:
        return False
    choice = str(answer.get('choice') or '').strip()
    if choice != TOPIC_SAME_CHOICE:
        return False
    try:
        confidence = float(answer.get('confidence'))
    except (TypeError, ValueError):
        return False
    try:
        floor = float(min_confidence)
    except (TypeError, ValueError):
        floor = 0.7
    return confidence >= floor


def build_pack_choice_criteria(
    entries: Sequence[Dict[str, Any]],
    descriptions: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, str]]:
    """Option map for one Choice. ``None`` when the live index exceeds 253 packs.

    Keys are discovery targets. Text is the target context description, or
    the code when that description is empty. ``catalog`` (the user asks what
    the assistant knows) and ``none`` are always last.
    """
    labels = descriptions or {}
    criteria: Dict[str, str] = {}
    reserved = (NONE_PACK_CHOICE, CATALOG_PACK_CHOICE)
    for entry in entries or []:
        code = str(entry.get('code') or '').strip()
        if not code or code in reserved or code in criteria:
            continue
        text = str(labels.get(code) or '').strip() or code
        if len(criteria) >= CHOICE_CARDINALITY - len(reserved):
            return None
        criteria[code] = text
    if not criteria:
        return None
    criteria[CATALOG_PACK_CHOICE] = CATALOG_PACK_TEXT
    criteria[NONE_PACK_CHOICE] = NONE_PACK_TEXT
    return criteria


def format_pack_catalog(
    entries: Sequence[Dict[str, Any]],
    descriptions: Optional[Dict[str, str]] = None,
) -> str:
    """What the assistant knows: each domain pack's code and description.

    Descriptions only, never bodies. Service rows are not packs.
    """
    labels = descriptions or {}
    lines = []
    seen = set()
    for entry in filter_entries_by_kind(entries, TARGET_KIND_DOMAIN):
        code = str(entry.get('code') or '').strip()
        if not code or code in seen:
            continue
        seen.add(code)
        text = str(labels.get(code) or '').strip()
        lines.append('- %s: %s' % (code, text) if text else '- %s' % code)
    if not lines:
        return ''
    return CATALOG_HEADER + '\n'.join(lines) + '\n'


def accept_pack_choice(
    answer: Optional[Dict[str, Any]],
    criteria: Optional[Dict[str, str]],
    min_confidence: Any,
) -> Optional[str]:
    """Pack code to inject, or ``None`` when the Choice must be ignored."""
    if not answer or not criteria:
        return None
    choice = str(answer.get('choice') or '').strip()
    if not choice or choice == NONE_PACK_CHOICE or choice not in criteria:
        return None
    try:
        confidence = float(answer.get('confidence'))
    except (TypeError, ValueError):
        return None
    try:
        floor = float(min_confidence)
    except (TypeError, ValueError):
        floor = 0.7
    if confidence < floor:
        return None
    return choice


def codes_for_pack_choice(
    entries: Sequence[Dict[str, Any]],
    code: str,
) -> List[str]:
    """Chosen target plus its ``soft_depends``."""
    want = (code or '').strip()
    if not want:
        return []
    for entry in entries or []:
        if str(entry.get('code') or '').strip() != want:
            continue
        out = [want]
        for dep in entry.get('soft_depends') or []:
            dep_c = str(dep).strip()
            if dep_c and dep_c not in out:
                out.append(dep_c)
        return out
    return []


def discovery_step_summary(
    route: str,
    domain_part: str,
    elapsed_ms: float,
    *,
    choice: Optional[str] = None,
    confidence: Any = None,
    declined: bool = False,
) -> str:
    """Visible Historial IA line for the discovery step."""
    if route == 'topic':
        head = 'topic · new' if declined else 'topic · same'
    elif route == 'decision' and not declined:
        conf = ''
        if confidence is not None:
            try:
                conf = ' confidence=%.2f' % float(confidence)
            except (TypeError, ValueError):
                conf = ''
        head = 'decision · choice=%s%s' % (choice or '', conf)
    elif route == 'decision' and declined:
        head = 'decision · declined'
    else:
        head = 'words'
    return '%s · %s · %.2f ms' % (head, domain_part, float(elapsed_ms or 0.0))
