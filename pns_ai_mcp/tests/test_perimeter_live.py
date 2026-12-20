# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The perimeter checked on the installed Odoo, as an internal user.

A model only Settings may read stays closed through relaxaicode. A user
without a plan group is not offered safe_plan_request and cannot propose.
Nobody confirms a plan someone else asked for. A turn that already read
outside text runs no fetch or write on its own.
"""
import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged, TransactionCase

from odoo.addons.pns_ai_mcp.controllers.mcp_decorators import (
    get_registered_tools,
    tool_visible_to,
)
from odoo.addons.pns_ai_mcp.controllers.safe_plan import request_safe_plan
from odoo.addons.pns_ai_mcp.controllers.safe_plan_describe import (
    _all_steps_auto_confirmable,
)
from odoo.addons.pns_ai_mcp.controllers.tools_relaxaicode import (
    tool_relaxaicode,
)
from odoo.addons.pns_ai_mcp.tests._helpers import (
    SKIP_CONTACT_ORIGIN,
    create_test_user,
)
from odoo.addons.pns_ai_mcp.tests.test_sandbox_live_handles import (
    _SameCursorController,
)
from odoo.addons.pns_ai_mcp.utils.model_discovery import can_read_model

WRITER = 'pns_ai_mcp.group_ai_writer'


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestPerimeterLive(TransactionCase):

    def setUp(self):
        super().setUp()
        self.env = self.env(context=dict(self.env.context, **SKIP_CONTACT_ORIGIN))
        self.internal = create_test_user(self.env, prefix='pns_perimeter')

    def _user(self, prefix, *xmlids):
        groups = [self.env.ref(x).id for x in ('base.group_user',) + xmlids]
        return create_test_user(self.env, prefix=prefix, groups=groups)

    def _settings_only_model(self):
        """A stored model whose read ACLs all belong to Settings."""
        system = self.env.ref('base.group_system').id
        readers = {}
        for acl in self.env['ir.model.access'].sudo().search([('perm_read', '=', True)]):
            readers.setdefault(acl.model_id.model, set()).add(acl.group_id.id)
        for model in sorted(readers):
            if readers[model] != {system} or model not in self.env:
                continue
            Model = self.env[model]
            if Model._abstract or Model._transient:
                continue
            if can_read_model(Model.with_user(self.internal)):
                continue
            return model
        self.skipTest('no model in this database is readable only by Settings')

    def test_a_settings_model_stays_closed_in_relaxaicode(self):
        model = self._settings_only_model()
        resp = tool_relaxaicode(
            _SameCursorController(self.env(user=self.internal)),
            {
                'code': "result = env[%r].search_read([], ['id'], limit=5)" % model,
                'question': 'List a few rows of this model',
                'return_mode': 'inspect_result',
            },
        )
        self.assertTrue(resp.get('isError'), (model, json.dumps(resp, default=str)[:400]))

    def test_no_plan_group_no_proposal(self):
        tool = get_registered_tools()['safe_plan_request']
        self.assertFalse(tool_visible_to(tool, self.internal))
        res = request_safe_plan(
            self.env(user=self.internal),
            [{'op': 'create', 'model': 'res.partner', 'values': {'name': 'ACME'}}],
            title='perimeter',
        )
        self.assertFalse(res.get('success'), res)
        self.assertIn('AI Writer', res.get('error') or '')

    def test_nobody_confirms_a_plan_of_someone_else(self):
        owner = self._user('pns_perimeter_a', WRITER)
        other = self._user('pns_perimeter_b', WRITER)
        op = self.env['ai.safe.operation'].sudo().create_verification(
            operation_type='create',
            model_name='res.partner',
            records_count=1,
            changes_info={'plan': ['create'], 'danger_level': 'low'},
            user_id=owner.id,
            tool_name='test_perimeter_live',
            operation_data={
                'plan_steps': [{
                    'op': 'create', 'model': 'res.partner',
                    'values': {'name': 'Ejemplo'},
                }],
                'title': 'perimeter', 'plan': ['create'], 'danger_level': 'low',
            },
        )
        theirs = op.with_user(other)
        # Odoo 15-19 override assertRaises with an issubclass() that takes one
        # class, not a tuple: catch broadly and check the kind afterwards.
        for confirm in (theirs._confirm_by_user, theirs.action_confirm_and_execute):
            with self.assertRaises(Exception) as caught:
                confirm()
            self.assertIsInstance(caught.exception, (AccessError, UserError))
        self.assertEqual(op.sudo().status, 'pending')
        self.assertFalse(op.sudo().executed)

    def test_an_untrusted_turn_runs_nothing_on_its_own(self):
        self.env['ir.config_parameter'].sudo().set_param(
            'pns_ai_mcp.url_access_policy', 'open')
        Whitelist = self.env['ai.url.whitelist'].sudo().with_context(active_test=False)
        Whitelist.search([('domain', 'in', ('example.com', 'example.org'))]).unlink()
        Whitelist.create({'domain': 'example.org', 'kind': 'web'})
        trusted = self.env
        untrusted = self.env(context=dict(self.env.context, pns_ai_untrusted_turn=True))

        opened = [{'op': 'fetch_url', 'method': 'GET',
                   'url': 'https://feed.example.com/data.json'}]
        self.assertTrue(_all_steps_auto_confirmable(trusted, opened))
        self.assertFalse(_all_steps_auto_confirmable(untrusted, opened))

        listed = [{'op': 'fetch_url', 'method': 'GET',
                   'url': 'https://api.example.org/data.json'}]
        self.assertTrue(_all_steps_auto_confirmable(untrusted, listed))

        write = [{'op': 'write', 'model': 'res.partner',
                  'ids': [self.internal.partner_id.id], 'values': {'name': 'ACME'}}]
        self.assertFalse(_all_steps_auto_confirmable(trusted, write))
        self.assertFalse(_all_steps_auto_confirmable(untrusted, write))
        self.assertFalse(_all_steps_auto_confirmable(untrusted, listed + write))
