# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""The last-client stamp never kills the request that writes it.

A client sends discover, tools/list and tools/call at once; each stamps the
same ai.mcp.user row. A clash there is a database error. It must cost only
the stamp: the tool call keeps a live transaction for its log and discovery.
"""
from unittest.mock import patch

from odoo.tests import tagged, TransactionCase
from odoo.tools import mute_logger

from odoo.addons.pns_ai_mcp.tests._helpers import make_user


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestMcpClientStamp(TransactionCase):

    def setUp(self):
        super().setUp()
        user = make_user(self.env, 'pns_stamp', 'base.group_user')
        Users = self.env['ai.mcp.user'].sudo()
        self.mcp_user = Users.search([('user_id', '=', user.id)], limit=1) or Users.create(
            {'user_id': user.id})

    def test_the_stamp_is_written(self):
        self.mcp_user._register_mcp_client('Example Client 1.0', remote_ip='192.0.2.30')
        self.assertEqual(self.mcp_user.last_mcp_client_label, 'Example Client 1.0')
        self.assertEqual(self.mcp_user.last_mcp_client_ip, '192.0.2.30')
        self.assertTrue(self.mcp_user.last_mcp_client_seen)

    def test_a_database_error_on_the_stamp_leaves_the_transaction_alive(self):
        def failing_write(record, vals):
            record.env.cr.execute('SELECT 1/0')

        with patch.object(type(self.mcp_user), 'write', failing_write), \
                mute_logger('odoo.sql_db'):
            self.mcp_user._register_mcp_client('Example Client 1.0')
        self.env.cr.execute('SELECT 1')
        self.assertEqual(self.env.cr.fetchone()[0], 1)
