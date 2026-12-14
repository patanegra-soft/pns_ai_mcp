# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Accreditations: the state is the system's and the secret is not readable."""
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_MODEL = (_ROOT / 'common' / 'models' / 'ai_grant.py').read_text(encoding='utf-8')


def _method(name):
    match = re.search(r'\n    def %s\(.*?(?=\n    def |\Z)' % name, _MODEL, re.S)
    assert match, name
    return match.group(0)


def test_no_method_takes_the_name_of_a_registry_flag():
    """The registry sets ``_register = False`` on the built class: a method of that name is a bool."""
    assert 'def _register(' not in _MODEL


def test_the_open_mode_chip_asks_for_read_access_first():
    body = _method('open_mode_state')
    assert body.index("check_access(self, 'read')") < body.index('open_mode_on(')
    # Odoo 20 has no check_access_rights: the pns_base helper picks the one there is.
    assert 'check_access_rights' not in _MODEL
    assert 'from odoo.addons.pns_base.utils.compat import check_access' in _MODEL


def test_a_revoked_holder_is_not_let_in_by_promiscuous_mode():
    assert "not g.after_revoke" in _method('_admit_while_open')


def test_rows_are_opened_and_changed_by_the_system():
    assert 'if not self.env.su:' in _method('create')
    assert 'if not self.env.su and vals:' in _method('write')


def test_nobody_writes_or_creates_through_the_acl():
    csv = (_ROOT / 'common' / 'security' / 'ir.model.access.csv').read_text(encoding='utf-8')
    rows = [line.split(',') for line in csv.splitlines() if ',model_ai_grant,' in line]
    assert rows
    for row in rows:
        assert row[5:7] == ['0', '0'], row


def test_the_secret_hash_is_for_the_system_group_only():
    field = re.search(r'secret_hash = fields\.Char\((.*?)\)', _MODEL, re.S).group(1)
    assert "groups='base.group_system'" in field


def test_accrediting_checks_the_caller_before_sudo():
    body = _method('action_accredit')
    assert body.index('_ensure_ai_admin()') < body.index('sudo()')
    body = _method('action_mark_reviewed')
    assert body.index('_ensure_ai_admin()') < body.index('sudo()')


def test_the_tools_check_the_caller_before_switching_promiscuous_mode():
    tools = (_ROOT / 'common' / 'wizard' / 'ai_grant_tools_wizard.py').read_text(encoding='utf-8')
    body = re.search(r'\n    def _set_open_mode\(.*?(?=\n    def |\Z)', tools, re.S).group(0)
    assert body.index('_ensure_ai_admin()') < body.index('sudo()')


def test_no_engine_door_accredits():
    for path in (_ROOT / 'common' / 'controllers').rglob('*.py'):
        text = path.read_text(encoding='utf-8')
        assert 'action_accredit' not in text, path
        assert "origin='pin'" not in text, path
