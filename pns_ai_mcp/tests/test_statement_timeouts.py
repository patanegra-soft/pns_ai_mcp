# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""PostgreSQL stops a statement that runs too long, in the sandbox and on apply.

Box A takes its limit from a system parameter; the Safe Plan apply has its
own fixed limits. A Python loop with no SQL is not stopped by either.
"""
from unittest.mock import patch

from odoo.tests import tagged, TransactionCase
from odoo.tools import mute_logger

from odoo.addons.pns_ai_mcp.controllers.controller_helpers import open_readonly_env
from odoo.addons.pns_ai_mcp.tests._helpers import one_cursor
from odoo.addons.pns_ai_mcp.utils.sandbox_timeout import (
    STATEMENT_TIMEOUT_PARAM,
    is_statement_timeout,
)


def _show(cr, name):
    cr.execute('SHOW %s' % name)
    return cr.fetchone()[0]


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestStatementTimeouts(TransactionCase):

    def _box_a(self):
        env, cr = open_readonly_env(self.env)
        self.addCleanup(cr.close)
        self.addCleanup(cr.rollback)
        return env

    @mute_logger('odoo.sql_db')
    def test_box_a_stops_a_long_statement(self):
        self.env['ir.config_parameter'].sudo().set_param(STATEMENT_TIMEOUT_PARAM, '0.3')
        env = self._box_a()
        self.assertEqual(_show(env.cr, 'statement_timeout'), '300ms')
        with self.assertRaises(Exception) as caught:
            env.cr.execute('SELECT pg_sleep(2)')
        self.assertTrue(is_statement_timeout(caught.exception), caught.exception)

    def test_zero_turns_the_limit_off(self):
        self.env['ir.config_parameter'].sudo().set_param(STATEMENT_TIMEOUT_PARAM, '0')
        env = self._box_a()
        self.assertIn(_show(env.cr, 'statement_timeout'), ('0', '0ms'))

    def test_default_when_unset(self):
        self.env['ir.config_parameter'].sudo().search(
            [('key', '=', STATEMENT_TIMEOUT_PARAM)]).unlink()
        env = self._box_a()
        self.assertEqual(_show(env.cr, 'statement_timeout'), '1min')

    def _operation(self):
        return self.env['ai.safe.operation'].sudo().create_verification(
            operation_type='create',
            model_name='res.partner',
            records_count=1,
            changes_info={'plan': ['create'], 'danger_level': 'low'},
            user_id=self.env.uid,
            tool_name='test_statement_timeouts',
            operation_data={
                'plan_steps': [{
                    'op': 'create', 'model': 'res.partner',
                    'values': {'name': 'ACME'},
                }],
                'title': 'timeouts', 'plan': ['create'], 'danger_level': 'low',
            },
        )

    def test_apply_runs_with_its_limits(self):
        op = self._operation()
        seen = {}

        def _execute(record):
            seen['statement'] = _show(record.env.cr, 'statement_timeout')
            seen['lock'] = _show(record.env.cr, 'lock_timeout')
            return None

        with one_cursor(self), patch.object(
                type(op), 'execute_plan_now', _execute):
            res = op._execute_plan_with_timeouts(
                op.id, self.env.uid, {}, op.verification_id, 'timeouts')
        self.assertEqual(seen, {'statement': '15s', 'lock': '5s'})
        self.assertTrue(res.get('success'), res)

    @mute_logger('odoo.addons.pns_ai_mcp.models.safe_operation')
    def test_apply_cut_by_the_database_says_so(self):
        op = self._operation()

        def _execute(record):
            raise Exception('canceling statement due to statement timeout')

        with one_cursor(self), patch.object(
                type(op), 'execute_plan_now', _execute):
            res = op._execute_plan_with_timeouts(
                op.id, self.env.uid, {}, op.verification_id, 'timeouts')
        self.assertFalse(res.get('success'))
        self.assertTrue(res['error'].startswith('timeout_or_lock'), res['error'])
