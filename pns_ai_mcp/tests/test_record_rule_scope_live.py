# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A plain internal user's read filter, as Odoo computes it, in every series.

From Odoo 20 the rules live in ir.access and the filter is
``Model._access_domain``; before, ``ir.rule._compute_domain``.
"""

from odoo.tests import TransactionCase, tagged

from odoo.addons.pns_ai_mcp.tests._helpers import create_test_user
from odoo.addons.pns_ai_mcp.utils.record_rule_scope import (
    hides_rows,
    partial_models,
    user_filter,
)


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestRecordRuleScopeLive(TransactionCase):

    def setUp(self):
        super().setUp()
        self.user = create_test_user(self.env, prefix='pns_rule_scope')
        self.assertFalse(self.user.has_group('base.group_system'))
        self.uenv = self.env(user=self.user)

    def test_the_filter_is_read_without_error(self):
        for model in ('res.partner', 'res.users', 'res.country'):
            user_filter(self.uenv, model)

    def test_a_model_without_rules_shows_every_row(self):
        self.assertFalse(hides_rows(self.uenv, 'res.country'))

    def test_the_superuser_is_never_partial(self):
        self.assertEqual(partial_models(self.env(su=True), ['res.country']), [])

    def test_a_rule_beyond_the_company_is_partial(self):
        model_id = self.env['ir.model']._get_id('res.country')
        domain = "[('code', '=', 'ZZ')]"
        if hasattr(type(self.env['res.country']), '_access_domain'):
            # A group's access with a domain adds rows; only one without a group takes them away.
            self.env['ir.access'].create({
                'name': 'pns rule scope test',
                'model_id': model_id,
                'operation': 'r',
                'domain': domain,
            })
        else:
            self.env['ir.rule'].create({
                'name': 'pns rule scope test',
                'model_id': model_id,
                'groups': [(6, 0, [self.env.ref('base.group_user').id])],
                'domain_force': domain,
                'perm_read': True,
            })
        self.assertEqual(partial_models(self.uenv, ['res.country']), ['res.country'])
