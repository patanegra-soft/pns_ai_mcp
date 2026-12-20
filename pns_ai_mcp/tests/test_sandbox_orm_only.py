# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A record in the sandbox answers Odoo's ORM, not the methods a module adds.

The verbs come from the installed Odoo, so each series is checked against
its own. An internal user who is not an admin still reads as on screen.
"""
from odoo.tests import tagged, TransactionCase

from odoo.addons.pns_ai_mcp.controllers import context_builder
from odoo.addons.pns_ai_mcp.controllers.tools_relaxaicode import (
    tool_relaxaicode,
)
from odoo.addons.pns_ai_mcp.tests._helpers import create_test_user
from odoo.addons.pns_ai_mcp.tests.test_sandbox_live_handles import (
    _SameCursorController,
    result_text,
)


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestSandboxOrmOnly(TransactionCase):

    def setUp(self):
        super().setUp()
        self.user = create_test_user(self.env, prefix='pns_orm_only')

    def _run(self, code):
        resp = tool_relaxaicode(
            _SameCursorController(self.env(user=self.user)),
            {'code': code, 'question': 'Read records with the ORM',
             'return_mode': 'inspect_result'},
        )
        # The first item is the result; the knowledge for the question comes
        # after it and quotes the protocol, which itself names "ERROR (" and
        # the ORM rule.
        return result_text(resp)

    def test_the_verbs_are_read_from_this_odoo(self):
        verbs = context_builder._ORM_VERBS
        for name in ('search', 'search_read', 'read', 'mapped', 'filtered',
                     'sorted', 'with_context', 'fields_get', 'exists'):
            self.assertIn(name, verbs)
        for name in ('has_group', 'get_param', 'message_post'):
            self.assertNotIn(name, verbs)

    def test_an_internal_user_reads_with_the_orm(self):
        text = self._run(
            "rows = env['res.partner'].search_read([], ['name'], limit=1)\n"
            "result = [{'n': len(rows), 'me': env.user.name}]"
        )
        self.assertNotIn('ERROR (', text, text[:400])
        self.assertIn(self.user.name, text)

    def test_a_module_method_is_refused_by_every_road(self):
        for code in (
            "result = env.user.has_group('base.group_user')",
            "result = getattr(env.user, 'has_group')('base.group_user')",
            "import operator\n"
            "result = operator.methodcaller('has_group', 'base.group_user')(env.user)",
            "result = env['ir.config_parameter'].get_param('web.base.url')",
        ):
            text = self._run(code)
            self.assertIn("Odoo's ORM only", text, code)
