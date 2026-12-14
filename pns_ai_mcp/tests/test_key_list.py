# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Key list on AI Users: paste it, read the PIN, the app takes the key once."""
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged, TransactionCase

from odoo.addons.pns_ai_mcp.tests._helpers import make_user
from odoo.addons.pns_ai_mcp.utils.api_key import hash_api_key
from odoo.addons.pns_ai_mcp.utils.key_pin import ICP_PIN_UNTIL

IP = '192.0.2.20'


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestKeyList(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Users = self.env['ai.mcp.user']
        self.admin = make_user(
            self.env, 'pns_keylist_admin',
            groups='base.group_user,pns_ai_mcp.group_ai_admin',
        )
        self.person = make_user(self.env, 'pns_keylist_person', groups='base.group_user')
        self.mcp = self._mcp(self.person)
        self.mcp.sudo().write({'mcp_api_key_hash': hash_api_key('acme-key-1')})
        self.env['ai.key.pin.block'].sudo()._release_all()

    def _mcp(self, user):
        found = self.Users.sudo().search([('user_id', '=', user.id)], limit=1)
        return found or self.Users.sudo().create({'user_id': user.id})

    def _load(self, text):
        return self.Users.with_user(self.admin).load_key_list(text)

    def test_the_list_gives_a_pin_to_whose_key_is_right(self):
        got = self._load(
            '%s, acme-key-1, Juan\nnobody@example.com, other-key\n' % self.person.login,
        )
        self.assertEqual(got['made'], 1)
        self.assertEqual(got['left_out'], ['nobody@example.com'])
        pin = self.mcp.key_pin
        self.assertTrue(pin and pin.isdigit())
        state = self.Users.with_user(self.admin).key_list_state()
        self.assertTrue(state['live'])
        self.assertEqual(state['count'], 1)
        self.assertGreaterEqual(state['days'], 1)

    def test_a_wrong_key_gets_no_pin(self):
        got = self._load('%s, not-the-key\n' % self.person.login)
        self.assertEqual(got['made'], 0)
        self.assertFalse(self.mcp.key_pin)

    def test_the_pin_hands_the_key_once(self):
        self._load('%s, acme-key-1\n' % self.person.login)
        pin = self.mcp.key_pin
        got = self.Users.sudo()._redeem_key_pin(pin, IP)
        self.assertEqual(got, {'ok': True, 'api_key': 'acme-key-1'})
        self.Users.sudo()._consume_key_pin(pin, self.person)
        self.assertFalse(self.mcp.key_pin)
        again = self.Users.sudo()._redeem_key_pin(pin, IP)
        self.assertFalse(again['ok'])
        self.assertTrue(again['counted'])

    def test_a_new_key_drops_the_pin(self):
        self._load('%s, acme-key-1\n' % self.person.login)
        pin = self.mcp.key_pin
        self.mcp.sudo().write({'mcp_api_key_hash': hash_api_key('acme-key-2')})
        self.assertFalse(self.mcp.key_pin)
        self.assertFalse(self.Users.sudo()._redeem_key_pin(pin, IP)['ok'])

    def test_when_the_days_are_over_everything_goes(self):
        self._load('%s, acme-key-1\n' % self.person.login)
        pin = self.mcp.key_pin
        past = fields.Datetime.now() - timedelta(minutes=1)
        self.env['ir.config_parameter'].sudo().set_param(
            ICP_PIN_UNTIL, fields.Datetime.to_string(past),
        )
        self.assertFalse(self.Users.sudo()._redeem_key_pin(pin, IP)['ok'])
        self.assertFalse(self.mcp.key_pin)
        self.env.cr.execute(
            'SELECT key_pin_key FROM ai_mcp_user WHERE id = %s', (self.mcp.id,),
        )
        self.assertFalse(self.env.cr.fetchone()[0])
        self.assertFalse(self.Users.with_user(self.admin).key_list_state()['live'])

    def test_a_new_pin_replaces_the_old_one(self):
        self._load('%s, acme-key-1\n' % self.person.login)
        old = self.mcp.key_pin
        self.mcp.with_user(self.admin).action_new_key_pin()
        self.assertNotEqual(self.mcp.key_pin, old)
        self.assertFalse(self.Users.sudo()._redeem_key_pin(old, IP)['ok'])

    def test_only_an_ai_admin_loads_and_nobody_writes_a_pin(self):
        with self.assertRaises(AccessError):
            self.Users.with_user(self.person).load_key_list(
                '%s, acme-key-1\n' % self.person.login,
            )
        with self.assertRaises(AccessError):
            self.mcp.with_user(self.admin).write({'key_pin': '12345678'})
        self.assertFalse(self.Users.with_user(self.person).key_list_state()['live'])

    def test_pasting_again_keeps_the_pins_sent(self):
        other = make_user(self.env, 'pns_keylist_other', groups='base.group_user')
        other_mcp = self._mcp(other)
        other_mcp.sudo().write({'mcp_api_key_hash': hash_api_key('acme-key-9')})
        self._load('%s, acme-key-1\n' % self.person.login)
        pin = self.mcp.key_pin
        got = self._load(
            '%s, acme-key-1\n%s, acme-key-9\n' % (self.person.login, other.login),
        )
        self.assertEqual(got['made'], 2)
        self.assertEqual(self.mcp.key_pin, pin)
        self.assertTrue(other_mcp.key_pin)
        self._load('%s, acme-key-9\n' % other.login)
        self.assertFalse(self.mcp.key_pin)

    def test_the_box_shows_the_list_back(self):
        self._load('%s, acme-key-1, Juan\n' % self.person.login)
        text = self.Users.with_user(self.admin).key_list_text()
        self.assertIn('acme-key-1', text)
        with self.assertRaises(AccessError):
            self.Users.with_user(self.person).key_list_text()

    def test_a_spent_pin_leaves_the_key_for_a_new_pin(self):
        self._load('%s, acme-key-1\n' % self.person.login)
        self.Users.sudo()._consume_key_pin(self.mcp.key_pin, self.person)
        self.assertFalse(self.mcp.key_pin)
        self.assertIn('acme-key-1', self.Users.with_user(self.admin).key_list_text())
        self.mcp.with_user(self.admin).action_new_key_pin()
        self.assertTrue(self.mcp.key_pin)

    def test_clear_wipes_every_pin(self):
        self._load('%s, acme-key-1\n' % self.person.login)
        self.Users.with_user(self.admin).clear_key_list()
        self.assertFalse(self.mcp.key_pin)
        self.assertFalse(
            self.env['ir.config_parameter'].sudo().get_param(ICP_PIN_UNTIL),
        )
