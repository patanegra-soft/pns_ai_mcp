# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""PAAP I7 (cusp protection): reading many2many commands and user group fields."""
from __future__ import annotations

from _load_addon import addon_file, load_module, safe_plan_source

cusp = load_module('privilege_cusp', 'utils', 'privilege_cusp.py')


class _Field:
    def __init__(self, comodel=None):
        self.comodel_name = comodel


def test_command_codes_are_not_ids():
    assert cusp.ids_in([(4, 7)]) == {7}
    assert cusp.ids_in([[4, 7], [3, 9]]) == {7, 9}
    assert cusp.ids_in([(6, 0, [2, 3])]) == {2, 3}
    assert cusp.ids_in([(0, 0, {'name': 'x'})]) == set()
    assert cusp.ids_in([(5,)]) == set()
    assert cusp.ids_in([5, 8]) == {5, 8}
    assert cusp.ids_in(12) == {12}
    assert cusp.ids_in(True) == set()


def test_user_group_fields_are_found_by_comodel_and_odoo_form_names():
    fields = {
        'name': _Field(),
        'groups_id': _Field('res.groups'),
        'company_ids': _Field('res.company'),
    }
    assert cusp.writes_user_groups(fields, {'name': 'A'}) == []
    assert cusp.writes_user_groups(fields, {'groups_id': [(4, 1)]}) == ['groups_id']
    assert cusp.writes_user_groups(fields, {'in_group_3': True}) == ['in_group_3']
    assert cusp.writes_user_groups(fields, {'sel_groups_1_2': 2}) == ['sel_groups_1_2']
    assert cusp.writes_user_groups(fields, {'company_ids': [(4, 1)]}) == []


class _Rs:
    def __init__(self, ids, held=None):
        self.ids = sorted(set(ids))
        self._held = held or {}

    def __and__(self, other):
        return _Rs(set(self.ids) & set(other.ids))

    def __bool__(self):
        return bool(self.ids)

    def __iter__(self):
        for rid in self.ids:
            yield _Rs([rid], self._held)

    def sudo(self):
        return self

    def mapped(self, name):
        return _Rs(self._held.get(name, ()))


class _StoredField(_Field):
    store = True


class _Env(dict):
    pass


def _role_env():
    env = _Env()
    env['acl.role'] = type('M', (), {'_fields': {
        'name': _StoredField(),
        'group_ids': _StoredField('res.groups'),
    }})()
    return env


def test_any_model_that_links_groups_keeps_the_cusp_out(monkeypatch):
    """A role hands its groups to users later: the cusp rule covers it too."""
    monkeypatch.setattr(cusp, 'cusp_groups', lambda env: _Rs([2]))
    env = _role_env()
    holds_cusp = _Rs([27], {'group_ids': [2, 55]})
    plain = _Rs([28], {'group_ids': [55]})
    err = cusp.crud_cusp_error(
        env, 'acl.role', 'write', {'values': {'group_ids': [(4, 2)]}}, records=plain,
    )
    assert 'maximum-privilege' in err
    err = cusp.crud_cusp_error(
        env, 'acl.role', 'write', {'values': {'group_ids': [(3, 2)]}}, records=holds_cusp,
    )
    assert 'maximum-privilege' in err
    err = cusp.crud_cusp_error(
        env, 'acl.role', 'write', {'values': {'group_ids': [(6, 0, [55])]}}, records=holds_cusp,
    )
    assert 'maximum-privilege' in err
    assert 'maximum-privilege' in cusp.crud_cusp_error(
        env, 'acl.role', 'unlink', {}, records=holds_cusp,
    )
    assert 'maximum-privilege' in cusp.crud_cusp_error(
        env, 'acl.role', 'create', {'values': {'group_ids': [(6, 0, [2])]}},
    )
    assert cusp.crud_cusp_error(
        env, 'acl.role', 'write', {'values': {'group_ids': [(3, 55), (4, 54)]}}, records=plain,
    ) is None
    # The role keeps the cusp group it already had: nothing moves.
    assert cusp.crud_cusp_error(
        env, 'acl.role', 'write', {'values': {'group_ids': [(3, 55), (4, 54)]}},
        records=holds_cusp,
    ) is None
    assert cusp.crud_cusp_error(
        env, 'acl.role', 'write', {'values': {'group_ids': [(6, 0, [2, 54])]}},
        records=holds_cusp,
    ) is None
    assert cusp.crud_cusp_error(
        env, 'acl.role', 'write', {'values': {'name': 'x'}}, records=holds_cusp,
    ) is None
    assert cusp.crud_cusp_error(env, 'acl.role', 'unlink', {}, records=plain) is None


def test_ids_after_applies_odoo_commands():
    assert cusp.ids_after([2, 55], [(3, 55), (4, 54)]) == {2, 54}
    assert cusp.ids_after([2, 55], [(6, 0, [54])]) == {54}
    assert cusp.ids_after([2, 55], [(5,)]) == set()
    assert cusp.ids_after([2], [(2, 2)]) == set()
    assert cusp.ids_after([2], 7) == {7}
    assert cusp.ids_after([2], False) == set()


def test_a_plan_is_undone_if_who_holds_the_cusp_changed():
    """A role line or an automation can hand the group without naming it."""
    plan = safe_plan_source()
    execute = plan[plan.index('def execute_safe_plan'):plan.index('def _run_steps')]
    before = execute.index('cusp_before = cusp_holders(env)')
    run = execute.index('results = _run_steps(env, steps, labels)')
    after = execute.index('if cusp_holders(env) != cusp_before:')
    assert before < run < after
    assert 'raise PermissionError' in execute[after:]


def test_cusp_is_checked_when_proposing_and_when_executing():
    plan = safe_plan_source()
    validate = plan[plan.index('def validate_safe_plan'):plan.index('def compute_danger_level')]
    execute = plan[plan.index('def execute_safe_plan'):plan.index('def _journal_snapshot')]
    assert 'crud_cusp_error' in validate
    assert execute.count('crud_cusp_error(') == 4
    action = addon_file('models', 'ai_system_action.py').read_text(encoding='utf-8')
    assert action.count('self._resolve_group_below_cusp(group)') == 4
