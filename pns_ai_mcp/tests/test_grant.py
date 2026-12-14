# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Accreditations: a phone asks, a person accredits, the phone accepts.

Nobody accredits by asking. The secret lives on the holder; here only its
hash. Promiscuous mode lets a holder in and leaves it to review.
"""
import re

from odoo.exceptions import AccessError
from odoo.tests import tagged, TransactionCase

from odoo.addons.pns_ai_mcp.models.ai_grant import ICP_OPEN_MODE, hash_grant_secret, open_mode_on
from odoo.addons.pns_ai_mcp.tests._helpers import make_user


def _pending_plan(env, user_id):
    return env['ai.safe.operation'].create_verification(
        operation_type='write',
        model_name='res.partner',
        records_count=1,
        changes_info={'plan': ['write partner'], 'danger_level': 'medium'},
        user_id=user_id,
        tool_name='test_grant',
        operation_data={
            'plan_steps': [{
                'op': 'write', 'model': 'res.partner',
                'ids': [1], 'values': {'comment': 'ACME'},
            }],
            'title': 'grant test',
            'plan': ['write partner'],
            'danger_level': 'medium',
        },
    )


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestGrant(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Grant = self.env['ai.grant']
        self.env['ir.config_parameter'].sudo().set_param(ICP_OPEN_MODE, False)
        self.person = make_user(self.env, 'pns_grant_person', groups='base.group_user')
        self.other = make_user(self.env, 'pns_grant_other', groups='base.group_user')
        self.admin = make_user(
            self.env, 'pns_grant_admin',
            groups='base.group_user,pns_ai_mcp.group_ai_admin',
        )

    def _accredited(self, user):
        grant, _raw = self.Grant._enroll(user, 'ACME phone')
        grant.with_user(self.admin).action_accredit()
        return grant

    def test_asking_leaves_a_pending_row_with_a_code(self):
        grant, raw = self.Grant._enroll(self.person, 'ACME phone · Secretary')
        self.assertEqual(grant.state, 'pending')
        self.assertTrue(re.match(r'^[2-9A-Z]{2}-[2-9A-Z]{2}-[2-9A-Z]{2}$', grant.code))
        self.assertEqual(grant.sudo().secret_hash, hash_grant_secret(raw))
        self.assertNotEqual(grant.sudo().secret_hash, raw)
        self.assertEqual(grant._holder_payload(), {'state': 'pending', 'code': grant.code})

    def test_the_secret_is_only_its_persons(self):
        grant, raw = self.Grant._enroll(self.person, 'ACME phone')
        self.assertEqual(self.Grant._by_secret(raw, self.person), grant)
        self.assertFalse(self.Grant._by_secret(raw, self.other))
        self.assertFalse(self.Grant._by_secret('', self.person))
        self.assertFalse(self.Grant._by_secret('not-the-secret', self.person))

    def test_promiscuous_mode_lets_in_to_review(self):
        self.env['ir.config_parameter'].sudo().set_param(ICP_OPEN_MODE, True)
        grant, _raw = self.Grant._enroll(self.person, 'ACME phone')
        self.assertEqual(grant.state, 'accredited')
        self.assertEqual(grant.origin, 'open')
        self.assertTrue(grant.to_review)
        self.assertEqual(grant._holder_payload(), {'state': 'accredited'})

    def test_promiscuous_mode_lets_in_who_was_waiting(self):
        grant, _raw = self.Grant._enroll(self.person, 'ACME phone')
        self.assertEqual(grant._admit_while_open().state, 'pending')
        self.env['ir.config_parameter'].sudo().set_param(ICP_OPEN_MODE, True)
        self.assertTrue(self.Grant.with_user(self.person).open_mode_state())
        grant._admit_while_open()
        self.assertEqual(grant.state, 'accredited')
        self.assertEqual(grant.origin, 'open')
        self.assertTrue(grant.to_review)

    def test_promiscuous_mode_does_not_undo_a_revoke(self):
        self.env['ir.config_parameter'].sudo().set_param(ICP_OPEN_MODE, True)
        again, _raw = self.Grant._enroll(self.person, 'ACME phone', open_door=False)
        self.assertEqual(again.state, 'pending')
        self.assertTrue(again.after_revoke)
        self.assertEqual(again._admit_while_open().state, 'pending')


    def test_only_an_ai_admin_accredits(self):
        grant, _raw = self.Grant._enroll(self.person, 'ACME phone')
        with self.assertRaises(AccessError):
            grant.with_user(self.person).action_accredit()
        grant.with_user(self.admin).action_accredit()
        self.assertEqual(grant.state, 'accredited')
        self.assertEqual(grant.origin, 'admin')
        self.assertEqual(grant.accredited_by, self.admin)

    def test_only_an_ai_admin_switches_promiscuous_mode_from_the_tools(self):
        Tools = self.env['ai.grant.tools.wizard']
        with self.assertRaises(AccessError):
            Tools.with_user(self.person).create({}).action_open_mode_on()
        self.assertFalse(open_mode_on(self.env))
        tools = Tools.with_user(self.admin).create({})
        self.assertFalse(tools.open_mode)
        tools.action_open_mode_on()
        self.assertTrue(open_mode_on(self.env))
        self.assertTrue(Tools.with_user(self.admin).create({}).open_mode)
        tools.action_open_mode_off()
        self.assertFalse(open_mode_on(self.env))

    def test_a_person_revokes_their_own_and_not_anothers(self):
        mine = self._accredited(self.person)
        theirs = self._accredited(self.other)
        with self.assertRaises(AccessError):
            theirs.with_user(self.person).action_revoke()
        mine.with_user(self.person).action_revoke()
        self.assertEqual(mine.state, 'revoked')
        self.assertEqual(mine.revoked_by, self.person)

    def test_nobody_writes_the_state_by_hand(self):
        grant, _raw = self.Grant._enroll(self.person, 'ACME phone')
        with self.assertRaises(AccessError):
            grant.with_user(self.admin).write({'state': 'accredited'})
        with self.assertRaises(AccessError):
            self.Grant.with_user(self.admin).create({
                'name': 'ACME', 'user_id': self.admin.id, 'state': 'accredited',
            })

    def test_a_person_sees_only_their_own(self):
        mine, _raw = self.Grant._enroll(self.person, 'ACME phone')
        theirs, _raw = self.Grant._enroll(self.other, 'ACME phone')
        seen = self.Grant.with_user(self.person).search([])
        self.assertIn(mine, seen)
        self.assertNotIn(theirs, seen)

    def test_the_phone_says_what_it_is(self):
        grant, _raw = self.Grant._enroll(self.person, 'ACME phone')
        grant._note_device(
            {'model': 'SM-X999B', 'os': 'Android 14', 'app': 'Installed web app · 1.0.1',
             'screen': '412x915 @2.6', 'lang': 'es-ES', 'secret_hash': 'nope'},
            ip='192.0.2.10', agent='Mozilla/5.0 (Linux; Android 10; K)',
            name='ACME · SM-X999B · Android 14',
        )
        self.assertEqual(grant.device_model, 'SM-X999B')
        self.assertEqual(grant.device_os, 'Android 14')
        self.assertEqual(grant.device_lang, 'es-ES')
        self.assertEqual(grant.last_ip, '192.0.2.10')
        self.assertEqual(grant.name, 'ACME · SM-X999B · Android 14')
        self.assertNotEqual(grant.sudo().secret_hash, 'nope')
        grant._note_device({}, ip='192.0.2.10')
        self.assertEqual(grant.device_model, 'SM-X999B')

    def test_pending_or_foreign_does_not_accept(self):
        plan = _pending_plan(self.env, self.person.id)
        waiting, _raw = self.Grant._enroll(self.person, 'ACME phone')
        self.assertEqual(waiting._accept(plan)['error'], 'not_accredited')
        theirs = self._accredited(self.other)
        self.assertEqual(theirs._accept(plan)['error'], 'forbidden')
        self.assertEqual(plan.status, 'pending')
        self.assertFalse(plan.grant_id)
