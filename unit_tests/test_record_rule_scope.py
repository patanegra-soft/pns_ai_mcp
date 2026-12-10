# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The filter Odoo computes for the user says whether rows may be missing.

The company rule does not count; group rules that add up to every row do
not either. Nothing is counted: only the shape of the filter is read.
"""
from __future__ import annotations

from pathlib import Path

from _load_addon import load_module

scope = load_module('record_rule_scope', 'utils', 'record_rule_scope.py')

_COMPANY = ['|', ('company_id', '=', False), ('company_id', 'in', [1, 2])]
_TRUE = [(1, '=', 1)]
_INVOICES = [('move_id.move_type', 'in', ('out_invoice', 'in_invoice'))]
_OWN = ['|', ('move_id.invoice_user_id', '=', 7), ('move_id.invoice_user_id', '=', False)]


def _and(*domains):
    out = []
    for d in domains:
        out = d if not out else ['&'] + out + d
    return out


def _or(*domains):
    out = []
    for d in domains:
        out = d if not out else ['|'] + out + d
    return out


def test_no_rule_is_everything():
    assert not scope.domain_hides_rows(None)
    assert not scope.domain_hides_rows([])


def test_the_company_rule_alone_is_everything():
    assert not scope.domain_hides_rows(_COMPANY)


def test_a_group_rule_beyond_the_company_hides_rows():
    assert scope.domain_hides_rows(_and(_COMPANY, _or(_INVOICES, _OWN)))


def test_one_open_group_rule_opens_the_model():
    assert not scope.domain_hides_rows(_and(_COMPANY, _or(_INVOICES, _TRUE)))


def test_group_rules_that_add_up_to_every_row_are_everything():
    private_out = ['|', ('type', '!=', 'private'), ('type', '=', False)]
    private_in = [('type', '=', 'private')]
    assert not scope.domain_hides_rows(_and(_COMPANY, _or(private_out, private_in)))
    assert scope.domain_hides_rows(_and(_COMPANY, private_out))


def test_a_rule_that_only_adds_rows_to_the_companies_is_everything():
    contacts = ['|', '|', ('partner_share', '=', False),
                ('company_id', 'parent_of', [1]), ('company_id', '=', False)]
    users = ['|', ('share', '=', False), ('company_ids', 'in', [1])]
    assert not scope.domain_hides_rows(contacts)
    assert not scope.domain_hides_rows(users)


def test_a_rule_that_also_asks_more_than_the_company_hides_rows():
    assert scope.domain_hides_rows(
        ['|', ('company_id', 'in', [1]), ('user_id', '=', 7), ('active', '=', True)]
    )
    assert scope.domain_hides_rows(
        ['&', ('company_id', 'in', [1]), ('user_id', '=', 7)]
    )


def test_the_parent_model_rule_is_read_inside_any():
    assert not scope.domain_hides_rows([('product_tmpl_id', 'any', _COMPANY)])
    assert scope.domain_hides_rows([('product_tmpl_id', 'any', _OWN)])


class _Domain:
    """Odoo 19+ returns an object that iterates as the prefix list."""

    def __init__(self, items):
        self._items = items

    def __iter__(self):
        return iter(self._items)


def test_a_domain_object_reads_like_the_list():
    assert not scope.domain_hides_rows(_Domain(_COMPANY))
    assert scope.domain_hides_rows(_Domain(_and(_COMPANY, _OWN)))
    assert scope.domain_hides_rows(_Domain([(0, '=', 1)]))


def test_nothing_is_counted_and_nothing_is_elevated():
    src = (Path(scope.__file__)).read_text(encoding='utf-8')
    assert 'sudo' not in src
    assert 'search_count' not in src
    assert "_access_domain('read')" in src
    assert "_compute_domain(model, 'read')" in src


def test_the_records_handed_to_the_code_do_not_count_as_read():
    root = Path(__file__).resolve().parents[1] / 'common' / 'controllers'
    builder = (root / 'context_builder.py').read_text(encoding='utf-8')
    outcome = (root / 'relaxaicode_outcome.py').read_text(encoding='utf-8')
    assert "safe_context['__preloaded__']" in builder
    assert "preloaded.get(key) is not val" in outcome
