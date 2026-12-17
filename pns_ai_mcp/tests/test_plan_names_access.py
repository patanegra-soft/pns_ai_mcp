# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The words of a plan name only what the person who reads them may read."""
from odoo.tests import tagged, TransactionCase

from odoo.addons.pns_ai_mcp.controllers.safe_plan_describe import _names_for
from odoo.addons.pns_ai_mcp.tests._helpers import create_test_user


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestPlanNamesAccess(TransactionCase):

    def setUp(self):
        super().setUp()
        self.internal = create_test_user(self.env, prefix='pns_plan_names')
        self.param = self.env['ir.config_parameter'].sudo().create({
            'key': 'pns_ai_mcp.test_plan_names_secret',
            'value': 'x',
        })
        self.partner = self.env['res.partner'].create({'name': 'ACME Plan Names'})

    def test_a_record_the_caller_cannot_read_shows_its_id(self):
        env = self.env(user=self.internal)
        self.assertEqual(
            _names_for(env, 'ir.config_parameter', [self.param.id]),
            '#%d' % self.param.id,
        )

    def test_a_record_the_caller_reads_shows_its_name(self):
        env = self.env(user=self.internal)
        self.assertEqual(
            _names_for(env, 'res.partner', [self.partner.id]), self.partner.display_name,
        )

    def test_an_administrator_reads_the_name(self):
        self.assertEqual(
            _names_for(self.env, 'ir.config_parameter', [self.param.id]),
            'pns_ai_mcp.test_plan_names_secret',
        )
