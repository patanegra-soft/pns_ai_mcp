# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""A relaxaicode statement has a time limit of its own, set by a system parameter."""

from __future__ import annotations

import unittest

from _load_addon import addon_file, load_module

mod = load_module('pns_ai_mcp_sandbox_timeout', 'utils', 'sandbox_timeout.py')


class _Cancelled(Exception):
    pgcode = '57014'


class TestSandboxTimeout(unittest.TestCase):

    def test_parameter_value(self):
        default = mod.DEFAULT_STATEMENT_TIMEOUT * 1000
        self.assertEqual(mod.statement_timeout_ms(False), default)
        self.assertEqual(mod.statement_timeout_ms(''), default)
        self.assertEqual(mod.statement_timeout_ms('nonsense'), default)
        self.assertEqual(mod.statement_timeout_ms('20'), 20000)
        self.assertEqual(mod.statement_timeout_ms('0.5'), 500)
        self.assertEqual(mod.statement_timeout_ms('0'), 0)
        self.assertEqual(mod.statement_timeout_ms('-3'), 0)

    def test_cancelled_statement(self):
        self.assertTrue(mod.is_statement_timeout(_Cancelled()))
        self.assertFalse(mod.is_statement_timeout(ValueError('x')))

    def test_box_a_sets_it_and_the_failure_teaches(self):
        helpers = addon_file('controllers', 'controller_helpers.py').read_text(
            encoding='utf-8')
        body = helpers.split('def open_readonly_env(', 1)[1]
        self.assertLess(
            body.index("SET TRANSACTION READ ONLY"),
            body.index("SET LOCAL statement_timeout"),
        )
        failures = addon_file('controllers', 'relaxaicode_failures.py').read_text(
            encoding='utf-8')
        self.assertIn('is_statement_timeout(exec_error)', failures)
        self.assertIn('read_group', mod.STATEMENT_TIMEOUT_HINT)


if __name__ == '__main__':
    unittest.main()
