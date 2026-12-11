# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""The same plan, proposed again in the same session, reuses the pending one."""

from __future__ import annotations

import unittest

from _load_addon import addon_file, load_module

mod = load_module('pns_ai_mcp_pending_twin', 'utils', 'pending_twin.py')

STEPS = [{'op': 'write', 'model': 'res.partner', 'ids': [7],
          'values': {'name': 'ACME'}}]


class _Op:
    def __init__(self, vid, data):
        self.verification_id = vid
        self._data = data

    def get_operation_data(self):
        return self._data


class _Model:
    def __init__(self, rows):
        self.rows = rows
        self.domain = None

    def sudo(self):
        return self

    def search(self, domain, order=None, limit=None):
        self.domain = domain
        return self.rows[:limit]


class _Env(dict):
    uid = 2


def _env(*rows):
    env = _Env()
    env['ai.safe.operation'] = _Model(list(rows))
    return env


class TestPendingTwin(unittest.TestCase):

    def test_same_steps_same_session_is_the_twin(self):
        same = [dict(STEPS[0], values={'name': 'ACME'})]
        env = _env(_Op('v1', {'plan_steps': same, 'ai_session_ref': 9}))
        twin, data = mod.pending_twin(env, STEPS, '9', 'now')
        self.assertEqual(twin.verification_id, 'v1')
        self.assertEqual(data['ai_session_ref'], 9)
        domain = env['ai.safe.operation'].domain
        self.assertIn(('user_id', '=', 2), domain)
        self.assertIn(('status', '=', 'pending'), domain)
        self.assertIn(('expires_at', '>', 'now'), domain)

    def test_other_steps_is_not(self):
        other = [dict(STEPS[0], values={'name': 'Ejemplo'})]
        env = _env(_Op('v1', {'plan_steps': other, 'ai_session_ref': 9}))
        self.assertEqual(mod.pending_twin(env, STEPS, 9, 'now'), (None, None))

    def test_other_session_is_not(self):
        env = _env(_Op('v1', {'plan_steps': STEPS, 'ai_session_ref': 4}))
        self.assertEqual(mod.pending_twin(env, STEPS, 9, 'now'), (None, None))
        self.assertEqual(mod.pending_twin(env, STEPS, None, 'now'), (None, None))

    def test_no_session_matches_no_session(self):
        env = _env(_Op('v1', {'plan_steps': STEPS}))
        twin, _data = mod.pending_twin(env, STEPS, None, 'now')
        self.assertEqual(twin.verification_id, 'v1')

    def test_propose_returns_the_twin(self):
        source = addon_file('controllers', 'safe_plan.py').read_text(
            encoding='utf-8')
        self.assertIn('pending_twin(', source)
        self.assertIn("'reused_pending': True", source)
        self.assertIn("pending.get('reused_pending')", source)


if __name__ == '__main__':
    unittest.main()
