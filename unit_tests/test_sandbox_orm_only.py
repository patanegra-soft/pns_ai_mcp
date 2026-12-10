# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A record in the sandbox answers Odoo's ORM, not the methods a module adds."""
from __future__ import annotations

from pathlib import Path

from _load_addon import load_module

cb = load_module('context_builder', 'controllers', 'context_builder.py')
_SRC = (Path(__file__).resolve().parents[1] / 'common' / 'controllers'
        / 'context_builder.py').read_text(encoding='utf-8')


class _Base(object):
    """Stands for Odoo's BaseModel."""

    def search(self):
        return 'orm'

    def _private(self):
        return 'x'


class _Partner(_Base):
    """A model a module extended."""

    name = 'ACME'

    def search(self):
        return 'overridden orm'

    def compute_report(self):
        return 'business'


def test_the_verbs_are_the_public_methods_of_the_base():
    assert cb.orm_verbs(_Base) == frozenset({'search'})
    assert cb.orm_verbs(None) == frozenset()


def test_a_module_method_on_a_record_is_business():
    rec = _Partner()
    verbs = cb.orm_verbs(_Base)
    check = lambda name: cb.is_business_method(
        rec, name, getattr(rec, name), base=_Base, verbs=verbs)
    assert check('compute_report')
    assert not check('search')
    assert not check('name')


def test_only_records_are_checked():
    class _Other(object):
        def compute_report(self):
            return 1

    other = _Other()
    assert not cb.is_business_method(
        other, 'compute_report', other.compute_report, base=_Base, verbs=frozenset())
    assert not cb.is_business_method(
        'abc', 'upper', 'abc'.upper, base=_Base, verbs=frozenset())


def test_every_read_goes_through_the_check():
    read = _SRC.split('def _read_attr(', 1)[1].split('\ndef ', 1)[0]
    assert 'is_business_method(obj, name, value)' in read
    assert "from odoo.models import BaseModel as _OdooBaseModel" in _SRC
    for road in ('def guarded_getattr(', 'def sandbox_attr(', 'def guarded_methodcaller('):
        body = _SRC.split(road, 1)[1].split('\ndef ', 1)[0]
        assert '_read_attr(' in body or 'guarded_getattr(' in body, road
