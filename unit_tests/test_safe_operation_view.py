# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""An authorization reads as cards and a table; the stored JSON is the witness, untouched."""
import json
import re

from _load_addon import addon_file, load_module

view = load_module('safe_operation_view', 'utils', 'safe_operation_view.py')

_PLAN = json.dumps({
    'plan': [
        '🟢 Create 1 record in «Partner Tags»',
        '   · Tag Name: ACME <b>',
        '🔴 Move to trash 1 record in «Partner Tags»',
        '   · Can be restored from Applied changes until the trash is emptied.',
        "   · on «[['name', '=', 'EJEMPLO']]»",
    ],
    'danger_level': 'high',
})

_RESULT = json.dumps([
    {'op': 'create', 'model': 'res.partner.category', 'id': 67, 'name': 'ACME'},
    {'op': 'unlink', 'model': 'res.partner.category', 'ids': [65], 'count': 1,
     'quarantine': True},
])

_WORDS = {
    'operation': 'Operation', 'target': 'Target', 'records': 'Records',
    'outcome': 'Outcome', 'applied': 'Applied', 'failed': 'Failed',
    'trash': 'Moved to the trash', 'deleted': 'Deleted for good',
    'running': 'Running', 'pending': 'Still to fill in: %s',
}


def _refs(model, ids, names, alive):
    return [
        (rid, names.get(rid) or '#%d' % rid,
         '/web#id=%d&model=%s' % (rid, model) if alive else None)
        for rid in ids
    ]


def _result(raw):
    return view.result_html(
        raw, _WORDS, lambda row: row.get('op'), lambda model: 'Partner Tags', _refs,
    )


def test_each_plan_head_is_a_card_with_its_details_under_it():
    cards = view.plan_cards(_PLAN)
    assert [c['mark'] for c in cards] == ['🟢', '🔴']
    assert cards[0]['details'] == ['Tag Name: ACME <b>']
    assert len(cards[1]['details']) == 2


def test_plan_text_is_escaped_and_coloured_by_its_own_light():
    out = view.plan_html(_PLAN)
    assert 'ACME &lt;b&gt;' in out
    assert '<b>' not in out
    assert '#28a745' in out and '#dc3545' in out


def test_the_list_summary_is_the_heads_only():
    assert view.plan_summary(_PLAN) == (
        '🟢 Create 1 record in «Partner Tags» · 🔴 Move to trash 1 record in «Partner Tags»'
    )


def test_a_plan_line_without_a_light_is_a_plain_card():
    raw = json.dumps({'plan': ['write partner'], 'danger_level': 'medium'})
    assert view.plan_cards(raw) == [{'mark': '', 'head': 'write partner', 'details': []}]


def test_the_result_links_what_it_touched():
    out = _result(_RESULT)
    assert '<a class="o_ai_record_link" href="/web#id=67&amp;model=res.partner.category">ACME</a>' in out
    assert '/web#id=65' in out
    assert 'Moved to the trash' in out and 'Applied' in out


def test_a_record_deleted_for_good_has_no_link():
    raw = json.dumps([{'op': 'unlink', 'model': 'x.y', 'ids': [3], 'quarantine': False}])
    out = _result(raw)
    assert '#3' in out and '/web#id=3' not in out
    assert 'Deleted for good' in out


def test_a_failed_step_says_why():
    raw = json.dumps([{'op': 'fetch_url', 'url': 'https://example.com', 'success': False,
                       'error': 'timeout <x>'}])
    out = _result(raw)
    assert 'Failed' in out and 'timeout &lt;x&gt;' in out
    assert 'https://example.com' in out


def test_an_error_object_is_a_red_box_and_running_is_neutral():
    assert 'stuck' in _result(json.dumps({'error': 'stuck', 'detail': 'more'}))
    assert 'Running' in _result(json.dumps({'_executing': True}))


def test_the_witness_is_the_same_json_indented():
    out = view.witness_html(_PLAN)
    assert out.startswith('<pre')
    assert '\n  &quot;plan&quot;: [' in out
    assert '«Partner Tags»' in out


def test_every_step_is_a_row_with_its_values_even_past_the_card_limit():
    rows = [
        {'tone': 'medium', 'operation': 'Modify', 'target': 'Lead/Opportunity',
         'records': 'ACME <x>', 'values': ['Stage: «Won»', 'Salesperson: «Juan Pérez»']}
        for _ in range(8)
    ] + [{'more': 3}]
    words = {'operation': 'Operation', 'target': 'Target', 'records': 'Records',
             'values': 'Values', 'more': 'and %s more steps'}
    out = view.steps_html(rows, words)
    assert out.count('<li>Stage: «Won»</li>') == 8
    assert '>8</td>' in out
    assert 'ACME &lt;x&gt;' in out
    assert 'and 3 more steps' in out
    assert view.steps_html([], words) == ''


def test_a_step_links_its_records_and_carries_its_result_under_it():
    words = {'operation': 'Operation', 'target': 'Target', 'records': 'Records',
             'values': 'Values', 'more': 'and %s more steps', 'journal': 'Applied changes',
             **_WORDS}
    rows = [
        {'tone': 'medium', 'operation': 'Modify', 'target': 'Contact',
         'records': [('ACME', '/web#id=7&model=res.partner'), ('#8', None)],
         'values': ['Phone: 600000000'],
         'result': {'op': 'write', 'model': 'res.partner', 'ids': [7], 'count': 1}},
        {'tone': 'high', 'operation': 'Delete', 'target': 'Contact',
         'records': [('Ejemplo', None)], 'values': [],
         'result': {'op': 'unlink', 'model': 'res.partner', 'ids': [9], 'quarantine': False},
         'journal': '/web#id=4&model=ai.change.journal&view_type=form'},
        {'tone': 'low', 'operation': 'Create', 'target': 'Contact', 'records': [],
         'values': ['Name: Juan Pérez'],
         'result': {'op': 'create', 'model': 'res.partner', 'id': 10, 'name': 'Juan Pérez',
                    'pending': ['Email']}},
    ]
    out = view.steps_html(rows, words, _refs)
    assert '<a class="o_ai_record_link" href="/web#id=7&amp;model=res.partner">ACME</a>, #8' in out
    assert out.count('→ ') == 3
    assert 'Applied' in out and 'Deleted for good' in out
    assert '/web#id=9' not in out
    assert '#9 · <a class="o_ai_record_link" href="/web#id=4&amp;model=ai.change.journal&amp;view_type=form">Applied changes</a>' in out
    assert '<a class="o_ai_record_link" href="/web#id=10&amp;model=res.partner">Juan Pérez</a>' in out
    assert out.index('Juan Pérez</a>') < out.index('Still to fill in: Email')


def test_confirm_shows_the_request_before_it_runs():
    """List and form Confirm open the review; only the review approves."""
    xml = addon_file('views', 'safe_operation_views.xml').read_text(encoding='utf-8')
    records = re.findall(r'<record id="(\w+)" model="ir.ui.view">(.*?)</record>', xml, re.S)
    for rid, body in records:
        if 'action_confirm_and_execute' in body:
            assert rid == 'view_ai_safe_operation_review_form'
            assert 'name="plan_html"' in body
    assert sum('action_review' in body for _rid, body in records) == 2


def test_a_record_link_opens_as_an_action_so_the_breadcrumb_stays():
    """An href alone reloads the page and drops the breadcrumb."""
    stacks = addon_file('__manifest__.py').parents[2]
    owl1 = stacks / 'owl1' / 'pns_ai_mcp'
    assert 'record_link_v14.js' in (owl1 / 'views' / 'assets.xml').read_text(encoding='utf-8')
    assert 'record_link_v14.js' in (owl1 / '__manifest_o15__.py').read_text(encoding='utf-8')
    v14 = (owl1 / 'static' / 'src' / 'js' / 'record_link_v14.js').read_text(encoding='utf-8')
    assert "'click a.o_ai_record_link'" in v14
    for stack in ('owl2', 'owl3'):
        root = stacks / stack / 'pns_ai_mcp'
        assert 'record_link.js' in (root / '__manifest__.py').read_text(encoding='utf-8')
        js = (root / 'static' / 'src' / 'js' / 'record_link.js').read_text(encoding='utf-8')
        assert 'a.o_ai_record_link' in js and 'action.doAction(' in js


def test_text_that_is_not_json_is_shown_as_it_is():
    assert 'not json &amp; more' in view.witness_html('not json & more')
    assert 'not json' in view.plan_html('not json')
    assert view.plan_html('') == '' and _result('') == ''
