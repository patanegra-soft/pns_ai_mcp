# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""A bare id list on a many2many / one2many is refused with the commands."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from _load_addon import addon_file, load_module

mod = load_module('pns_ai_mcp_x2many_commands', 'utils', 'x2many_commands.py')

FIELDS = {
    'name': SimpleNamespace(type='char'),
    'category_id': SimpleNamespace(type='many2many'),
    'child_ids': SimpleNamespace(type='one2many'),
    'parent_id': SimpleNamespace(type='many2one'),
}
X2MANY = mod.x2many_names(FIELDS)


class TestX2manyCommands(unittest.TestCase):

    def test_names(self):
        self.assertEqual(X2MANY, {'category_id', 'child_ids'})

    def test_bare_list_refused_with_commands(self):
        msg = mod.bare_x2many_error({'category_id': [5]}, X2MANY)
        self.assertIn('category_id', msg)
        self.assertIn('REPLACES', msg)
        for command in ('[[4, id]]', '[[6, 0, [ids]]]', '[[5, 0, 0]]'):
            self.assertIn(command, msg)

    def test_empty_list_refused(self):
        self.assertIsNotNone(mod.bare_x2many_error({'child_ids': []}, X2MANY))

    def test_mixed_list_refused(self):
        self.assertIsNotNone(
            mod.bare_x2many_error({'category_id': [[4, 1], 7]}, X2MANY))

    def test_commands_pass(self):
        for value in (
            [[4, 5]],
            [[6, 0, [1, 2]]],
            [[5, 0, 0]],
            [[0, 0, {'name': 'Ejemplo'}]],
            [[4, '$contacto']],
        ):
            self.assertIsNone(
                mod.bare_x2many_error({'category_id': value}, X2MANY), value)

    def test_other_fields_untouched(self):
        self.assertIsNone(mod.bare_x2many_error(
            {'name': ['ACME'], 'parent_id': 3}, X2MANY))
        self.assertIsNone(mod.bare_x2many_error(None, X2MANY))

    def test_validator_calls_it_for_values_and_overrides(self):
        source = addon_file('controllers', 'safe_plan_validate.py').read_text(
            encoding='utf-8')
        self.assertIn('bare_x2many_error(', source)
        self.assertIn("step.get('overrides') if op == 'copy'", source)


if __name__ == '__main__':
    unittest.main()
