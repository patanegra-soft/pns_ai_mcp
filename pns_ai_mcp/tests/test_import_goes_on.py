# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A row the database refuses does not take the others with it."""
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger

from odoo.addons.pns_ai_mcp.utils.config_backup import import_config


@tagged('post_install', '-at_install')
class TestImportGoesOn(TransactionCase):

    @mute_logger('odoo.sql_db')
    def test_a_refused_row_leaves_the_others_in(self):
        report = import_config(self.env, {
            'contexts': [
                {'code': 'import_goes_on_a', 'name': 'A', 'content': 'A', 'field_of_tomorrow': 1},
                # Does not fit the column: PostgreSQL itself refuses it.
                {'code': 'import_goes_on_bad', 'name': 'Bad', 'content': 'B', 'discovery_priority': 10 ** 12},
                {'code': 'import_goes_on_b', 'name': 'B', 'content': 'B'},
                'not a record',
            ],
        })
        codes = self.env['ai.context'].with_context(active_test=False).search([
            ('code', 'like', 'import_goes_on_'),
        ]).mapped('code')
        self.assertEqual(sorted(codes), ['import_goes_on_a', 'import_goes_on_b'])
        self.assertEqual(report['sections']['contexts']['created'], len(codes))
        self.assertEqual(len(report['errors']), 1, report['errors'])
        self.assertIn('import_goes_on_bad', report['errors'][0])
        self.assertTrue(any('field_of_tomorrow' in w for w in report['warnings']))
