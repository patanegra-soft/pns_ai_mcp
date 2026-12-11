# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""A rule taken out of the system prompt is kept by the server, and its error teaches.

Decision: ``docs/decisions/prompt_invariantes.md``. Each row: the long text
that left the prompt, the file that refuses the mistake, and the words of the
refusal that say what to do instead.
"""

from __future__ import annotations

import pytest

from _load_addon import addon_file

PROMPT = addon_file('ai', 'contexts', 'core', 'system_prompt.xml').read_text(
    encoding='utf-8')

KEPT_BY_SERVER = [
    ('most common destructive mistake',
     ('utils', 'x2many_commands.py'), ('[[4, id]]', '[[6, 0, [ids]]]')),
    ('do not propose a duplicate',
     ('utils', 'pending_twin.py'), ('steps_fingerprint',)),
    ('Relaxaicode on ai.api.server is rejected',
     ('controllers', 'validators_base.py'), ("op='api_call'",)),
    ('Relaxaicode on ai.context is rejected',
     ('controllers', 'validators_base.py'), ('contexts_index_core',)),
    ('Relaxaicode on ai.trusted.action is rejected',
     ('controllers', 'validators_base.py'), ('closed action_code list',)),
    ('Do NOT inspect ai.skill via relaxaicode',
     ('controllers', 'validators_base.py'), ('copy another skill', 'query the business models')),
    ('NEVER use dir()/locals()',
     ('controllers', 'validators_checks.py'), ('sorted(Model._fields)',)),
    ('NEVER access env.registry',
     ('controllers', 'validators_checks.py'), ("find_models('<word>')",)),
    ('NEVER import os, sys, inspect',
     ('controllers', 'validators_base.py'), ('Allowed modules',)),
    ('Prefer operator.itemgetter or simple accessor lambdas',
     ('controllers', 'validators_sort.py'), ("operator.itemgetter('field')",)),
    ('NEVER write ir.model.fields or ir.ui.view',
     ('controllers', 'safe_plan_validate.py'),
     ('Do not create, write or delete ir.ui.view',)),
    ('NEVER write groups_id / group_ids on res.users',
     ('utils', 'privilege_cusp.py'), ('user.add_group',)),
    ('must be that step only, once',
     ('utils', 'module_update_heal.py'), ('only, once',)),
]


@pytest.mark.parametrize('gone,where,teaches', KEPT_BY_SERVER)
def test_rule_left_the_prompt_and_the_server_teaches(gone, where, teaches):
    assert gone not in PROMPT
    source = addon_file(*where).read_text(encoding='utf-8')
    for words in teaches:
        assert words in source, (where, words)


def test_validator_wires_the_new_checks():
    validate = addon_file('controllers', 'safe_plan_validate.py').read_text(
        encoding='utf-8')
    assert 'bare_x2many_error(' in validate
    assert 'module_update_alone_error(steps)' in validate
    assert 'crud_cusp_error(' in validate
    assert 'missing_required_fields(' in validate
    propose = addon_file('controllers', 'safe_plan.py').read_text(
        encoding='utf-8')
    assert 'pending_twin(' in propose


def test_criteria_stay_in_the_prompt():
    assert "'_tfoot': True" in PROMPT
    assert "NEVER send the placeholder ('/', 'New')" in PROMPT
    assert '[[4, id]]' in PROMPT
