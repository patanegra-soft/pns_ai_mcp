# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""An authorization read by a person: the plan as cards, the result as a table.

Everything painted here comes from the two stored JSON (``changes_info`` and
``result_info``); those stay untouched as the witness of the request. No Odoo
import: the model passes the translated words and the label/link readers.
"""
from __future__ import annotations

import html
import json

# The plan lines already carry the traffic light the describer chose.
_TONES = {
    '🟢': ('#28a745', 'rgba(40,167,69,.08)'),
    '🟡': ('#d39e00', 'rgba(255,193,7,.12)'),
    '🔴': ('#dc3545', 'rgba(220,53,69,.08)'),
}
_NEUTRAL = ('#adb5bd', 'rgba(127,127,127,.06)')
_GOOD = ('#28a745', 'rgba(40,167,69,.10)')
_WARN = ('#d39e00', 'rgba(255,193,7,.14)')
_BAD = ('#dc3545', 'rgba(220,53,69,.10)')

_DETAIL_MARK = '·'
_REFS_MAX = 10


def _esc(value):
    return html.escape('' if value is None else str(value), quote=True)


def _loads(raw):
    if not raw:
        return None
    if not isinstance(raw, str):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


def plan_cards(changes_info):
    """``[{'mark', 'head', 'details'}]`` from the plan lines, in order.

    A line that starts with ``·`` belongs to the card above it.
    """
    data = _loads(changes_info)
    plan = data.get('plan') if isinstance(data, dict) else None
    if isinstance(plan, str):
        plan = [plan]
    if not isinstance(plan, list):
        return []
    cards = []
    for raw in plan:
        line = str(raw if raw is not None else '').strip()
        if not line:
            continue
        if line.startswith(_DETAIL_MARK) and cards:
            cards[-1]['details'].append(line[len(_DETAIL_MARK):].strip())
            continue
        mark = next((m for m in _TONES if line.startswith(m)), '')
        cards.append({'mark': mark, 'head': line, 'details': []})
    return cards


def plan_summary(changes_info):
    """The card heads on one line, for the list."""
    return ' · '.join(card['head'] for card in plan_cards(changes_info))


def plan_html(changes_info):
    cards = plan_cards(changes_info)
    if not cards:
        if changes_info and _loads(changes_info) is None:
            return witness_html(changes_info)
        return ''
    out = ['<div style="display:flex;flex-direction:column;gap:8px;">']
    for card in cards:
        edge, fill = _TONES.get(card['mark'], _NEUTRAL)
        out.append(
            '<div style="border-left:4px solid %s;background:%s;'
            'border-radius:6px;padding:8px 12px;">' % (edge, fill)
        )
        out.append('<div style="font-weight:600;">%s</div>' % _esc(card['head']))
        if card['details']:
            out.append('<ul style="margin:4px 0 0 0;padding-left:20px;">')
            for detail in card['details']:
                out.append('<li>%s</li>' % _esc(detail))
            out.append('</ul>')
        out.append('</div>')
    out.append('</div>')
    return ''.join(out)


def _badge(text, tone):
    edge, fill = tone
    return (
        '<span style="display:inline-block;padding:1px 8px;border-radius:10px;'
        'border:1px solid %s;background:%s;white-space:nowrap;">%s</span>'
        % (edge, fill, _esc(text))
    )


def _box(text, detail, tone):
    edge, fill = tone
    body = '<div style="font-weight:600;">%s</div>' % _esc(text)
    if detail:
        body += '<div>%s</div>' % _esc(detail)
    return (
        '<div style="border-left:4px solid %s;background:%s;border-radius:6px;'
        'padding:8px 12px;">%s</div>' % (edge, fill, body)
    )


def _row_refs(row):
    """``(ids, names)`` the row says it touched."""
    op = row.get('op')
    if op == 'create' and row.get('id'):
        return [row['id']], {row['id']: row.get('name')}
    if op == 'copy' and row.get('new_id'):
        return [row['new_id']], {row['new_id']: row.get('name')}
    ids = row.get('ids')
    if isinstance(ids, list):
        return [i for i in ids if isinstance(i, int)], {}
    return [], {}


def _row_target(row, model_label):
    model = row.get('model')
    if model:
        label = model_label(model)
        if row.get('field'):
            label = '%s · %s' % (label, row['field'])
        return label
    if row.get('url'):
        return row['url']
    if row.get('server') or row.get('tool'):
        return '%s → %s' % (row.get('server') or '?', row.get('tool') or '?')
    return row.get('action_code') or ''


def _row_outcome(row, words, beside=''):
    """The chip, then *beside* on the same line, then the notes under it."""
    if row.get('success') is False or row.get('error'):
        out = _badge(words['failed'], _BAD) + beside
        if row.get('error'):
            out += '<div style="margin-top:2px;">%s</div>' % _esc(row['error'])
        return out
    if row.get('op') == 'unlink':
        if row.get('quarantine'):
            out = _badge(words['trash'], _WARN)
        else:
            out = _badge(words['deleted'], _BAD)
    else:
        out = _badge(words['applied'], _GOOD)
    out += beside
    pending = row.get('pending')
    if isinstance(pending, list) and pending:
        out += '<div style="margin-top:2px;">%s</div>' % _esc(
            words['pending'] % ', '.join(str(p) for p in pending)
        )
    return out


def _link(href, text):
    """The class lets the form open it as an action, so the breadcrumb stays."""
    return '<a class="o_ai_record_link" href="%s">%s</a>' % (_esc(href), _esc(text))


def _refs_html(row, record_refs):
    ids, names = _row_refs(row)
    if not ids:
        return ''
    alive = not (row.get('op') == 'unlink' and not row.get('quarantine'))
    shown = ids[:_REFS_MAX]
    parts = []
    for rid, text, href in record_refs(row.get('model'), shown, names, alive):
        if href:
            parts.append(_link(href, text))
        else:
            parts.append(_esc(text))
    if len(ids) > len(shown):
        parts.append('+%d' % (len(ids) - len(shown)))
    return ', '.join(parts)


def result_html(result_info, words, op_label, model_label, record_refs):
    """The execution result as a table, one row per step that ran.

    ``words``: translated ``operation``, ``target``, ``records``, ``outcome``,
    ``applied``, ``failed``, ``trash``, ``deleted``, ``running``, ``pending``.
    ``op_label(row)``, ``model_label(model)`` and
    ``record_refs(model, ids, names, alive) -> [(id, text, href)]`` read Odoo.
    """
    if not result_info:
        return ''
    data = _loads(result_info)
    if data is None:
        return witness_html(result_info)
    if isinstance(data, dict):
        if data.get('_executing'):
            return _box(words['running'], '', _NEUTRAL)
        if data.get('error'):
            return _box(data['error'], data.get('detail'), _BAD)
        data = [data]
    if not isinstance(data, list):
        return witness_html(result_info)
    cell = 'padding:4px 8px;border-bottom:1px solid rgba(127,127,127,.2);vertical-align:top;'
    head = 'padding:4px 8px;border-bottom:1px solid rgba(127,127,127,.4);text-align:left;'
    out = [
        '<table style="width:100%;border-collapse:collapse;"><thead><tr>',
        ''.join(
            '<th style="%s">%s</th>' % (head, _esc(words[key]))
            for key in ('operation', 'target', 'records', 'outcome')
        ),
        '</tr></thead><tbody>',
    ]
    for row in data:
        if not isinstance(row, dict):
            out.append('<tr><td colspan="4" style="%s">%s</td></tr>' % (cell, _esc(row)))
            continue
        out.append('<tr>')
        out.append('<td style="%s">%s</td>' % (cell, _esc(op_label(row))))
        out.append('<td style="%s">%s</td>' % (cell, _esc(_row_target(row, model_label))))
        out.append('<td style="%s">%s</td>' % (cell, _refs_html(row, record_refs)))
        out.append('<td style="%s">%s</td>' % (cell, _row_outcome(row, words)))
        out.append('</tr>')
    out.append('</tbody></table>')
    return ''.join(out)


STEPS_MAX = 200

_DANGER_TONE = {
    'low': _TONES['🟢'],
    'medium': _TONES['🟡'],
    'high': _TONES['🔴'],
}


def _links_html(pairs):
    """``[(text, href)]`` → text joined by commas, linked where there is an href."""
    if isinstance(pairs, str):
        return _esc(pairs)
    parts = []
    for text, href in pairs or ():
        if href:
            parts.append(_link(href, text))
        else:
            parts.append(_esc(text))
    return ', '.join(parts)


def steps_html(rows, words, record_refs=None):
    """Every step of the plan, one row each, with the values it carries.

    ``rows``: ``{'tone', 'operation', 'target', 'records': [(text, href)],
    'values': [str], 'result': {...}}`` (``result`` once the plan ran), or
    ``{'more': n}`` for the steps past the cap.
    ``words``: translated ``operation``, ``target``, ``records``, ``values``,
    ``more``, ``journal`` and the outcome words of :func:`result_html`.
    ``journal`` on a row: href of the Applied changes row of a delete.
    ``record_refs``: as in :func:`result_html`, for the records a result touched.
    """
    if not rows:
        return ''
    cell = 'padding:4px 8px;border-bottom:1px solid rgba(127,127,127,.2);vertical-align:top;'
    joined = 'padding:4px 8px;vertical-align:top;'
    head = 'padding:4px 8px;border-bottom:1px solid rgba(127,127,127,.4);text-align:left;'
    out = [
        '<table style="width:100%;border-collapse:collapse;"><thead><tr>',
        '<th style="%s">#</th>' % head,
        ''.join(
            '<th style="%s">%s</th>' % (head, _esc(words[key]))
            for key in ('operation', 'target', 'records', 'values')
        ),
        '</tr></thead><tbody>',
    ]
    number = 0
    for row in rows:
        if 'more' in row:
            out.append('<tr><td colspan="5" style="%s">%s</td></tr>' % (
                cell, _esc(words['more'] % row['more'])))
            continue
        number += 1
        edge, fill = _DANGER_TONE.get(row.get('tone'), _NEUTRAL)
        values = row.get('values') or []
        listed = ''
        if values:
            listed = '<ul style="margin:0;padding-left:18px;">%s</ul>' % ''.join(
                '<li>%s</li>' % _esc(v) for v in values
            )
        result = row.get('result')
        top = joined if result else cell
        out.append(
            '<tr style="background:%s;">'
            '<td style="%sborder-left:4px solid %s;">%d</td>' % (fill, top, edge, number)
        )
        out.append('<td style="%s">%s</td>' % (top, _esc(row.get('operation'))))
        out.append('<td style="%s">%s</td>' % (top, _esc(row.get('target'))))
        out.append('<td style="%s">%s</td>' % (top, _links_html(row.get('records'))))
        out.append('<td style="%s">%s</td>' % (top, listed))
        out.append('</tr>')
        if result:
            refs = _refs_html(result, record_refs) if record_refs else ''
            if row.get('journal'):
                journal = _link(row['journal'], words['journal'])
                refs = '%s · %s' % (refs, journal) if refs else journal
            out.append(
                '<tr style="background:%s;">'
                '<td style="%sborder-left:4px solid %s;"></td>'
                '<td colspan="4" style="%s">→ %s</td></tr>' % (
                    fill, cell, edge, cell,
                    _row_outcome(result, words, (' ' + refs) if refs else ''),
                )
            )
    out.append('</tbody></table>')
    return ''.join(out)


def witness_html(raw):
    """Stored JSON (text or already read), indented. The value itself is not changed."""
    if not raw:
        return ''
    data = _loads(raw)
    text = raw if data is None else json.dumps(data, indent=2, ensure_ascii=False)
    return (
        '<pre style="white-space:pre-wrap;word-break:break-word;margin:0;'
        'padding:8px 12px;border-radius:6px;background:rgba(127,127,127,.08);'
        'font-size:12px;">%s</pre>' % _esc(text)
    )
