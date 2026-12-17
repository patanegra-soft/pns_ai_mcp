# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Contexts are the company's rules: only an AI administrator writes them."""
import uuid

from odoo.exceptions import AccessError
from odoo.tests import tagged, TransactionCase

from odoo.addons.pns_ai_mcp.tests._helpers import create_test_user
from odoo.addons.pns_ai_mcp.utils.compat import user_add_group, user_has_group_direct


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestContextAuthors(TransactionCase):

    def setUp(self):
        super().setUp()
        self.admin_group = self.env.ref('pns_ai_mcp.group_ai_admin')
        self.writer_group = self.env.ref('pns_ai_mcp.group_ai_writer')
        self.admin_user = self.env.ref('base.user_admin')
        if not user_has_group_direct(self.admin_user, self.admin_group):
            user_add_group(self.admin_user, self.admin_group)
        self.writer = create_test_user(
            self.env, prefix='pns_ctx_author_writer',
            groups=[self.env.ref('base.group_user').id, self.writer_group.id],
        )
        self._uid = uuid.uuid4().hex[:8]

    def _vals(self, base):
        code = '%s_%s' % (base, self._uid)
        return {
            'code': code,
            'description': code,
            'context_type': 'domain',
            'content': '<context><body>%s</body></context>' % code,
        }

    def test_a_writer_cannot_create_a_context(self):
        with self.assertRaises(AccessError):
            self.env['ai.context'].with_user(self.writer).create(
                self._vals('ctx_author_writer_create'),
            )

    def test_a_writer_cannot_edit_a_context_given_to_him(self):
        vals = dict(self._vals('ctx_author_writer_edit'), owner_id=self.writer.id)
        ctx = self.env['ai.context'].with_user(self.admin_user).create(vals)
        with self.assertRaises(AccessError):
            ctx.with_user(self.writer).write({'description': 'mine now'})

    def test_a_context_by_an_ai_administrator_belongs_to_the_company(self):
        ctx = self.env['ai.context'].with_user(self.admin_user).create(
            self._vals('ctx_author_admin'),
        )
        self.assertFalse(ctx.owner_id)

    def test_server_detection_by_an_ai_administrator_reaches_everyone(self):
        server = self.env['ai.api.server'].with_user(self.admin_user).create({
            'name': 'Example Desk',
            'code': 'example-desk-%s' % self._uid,
            'api_type': 'mcp',
            'server_type': 'stdio',
        })
        rows = self.env['ai.context'].with_context(active_test=False).search([
            ('api_server_id', '=', server.id),
        ])
        self.assertTrue(rows)
        self.assertFalse(rows.mapped('owner_id'))

    def _server_rows_like_a_retired_pack_file(self, base):
        server = self.env['ai.api.server'].create({
            'name': 'Example Mail',
            'code': '%s-%s' % (base, self._uid),
            'api_type': 'mcp',
            'server_type': 'stdio',
        })
        Context = self.env['ai.context'].with_context(active_test=False)
        rows = Context.search([('api_server_id', '=', server.id)])
        rows.sudo().with_context(skip_hardcoded_restrictions=True).write({
            'owner_id': self.writer.id,
            'source_module': 'pns_ai_mcp',
            'rel_path': 'contexts/discovery/%s.json' % rows[:1].code,
        })
        return rows

    def test_server_detection_goes_back_to_its_server(self):
        rows = self._server_rows_like_a_retired_pack_file('example-mail')
        self.env['ai.context']._release_server_detection()
        self.assertFalse(rows.mapped('owner_id'))
        self.assertFalse(any(rows.mapped('source_module')))
        self.assertFalse(any(rows.mapped('rel_path')))

    def test_the_retired_file_sweep_leaves_server_rows_alone(self):
        rows = self._server_rows_like_a_retired_pack_file('example-sweep')
        rows.sudo().with_context(skip_hardcoded_restrictions=True).write({
            'owner_id': False,
        })
        self.env['ai.context']._unlink_retired_from_module(
            'pns_ai_mcp', {'some_other_code'},
        )
        self.assertTrue(rows.exists())
