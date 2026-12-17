# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Sign in to /mcp with the Odoo login: code, token, refresh and revoke.

The API key stays the pass: without one nobody connects, and clearing it
cuts the connections made with the login too.
"""
from odoo.exceptions import AccessError
from odoo.tests import tagged, TransactionCase

from odoo.addons.pns_ai_mcp.tests._helpers import create_test_user
from odoo.addons.pns_base.utils.compat import invalidate_recordset_fields
from odoo.addons.pns_ai_mcp.utils.api_key import hash_api_key
from odoo.addons.pns_ai_mcp.utils.mcp_oauth_rules import pkce_s256

VERIFIER = 'acme-verifier-0123456789-abcdefghijklmnopqrstuvwxyz'
CALLBACK = 'https://client.example.com/callback'


@tagged('post_install', '-at_install', 'pns_ai_mcp')
class TestMcpOAuth(TransactionCase):

    def setUp(self):
        super().setUp()
        self.user = create_test_user(self.env, prefix='pns_oauth_user')
        self.other = create_test_user(self.env, prefix='pns_oauth_other')
        for user, key in ((self.user, 'acme-oauth-key-0001'), (self.other, 'acme-oauth-key-0002')):
            self.env['ai.mcp.user'].sudo().create({
                'user_id': user.id,
                'mcp_api_key_hash': hash_api_key(key),
                'mcp_api_key_state': 'generated',
            })
        self.client = self.env['ai.mcp.oauth.client']._register_client('ACME client', [CALLBACK])
        self.Token = self.env['ai.mcp.oauth.token']
        self.Code = self.env['ai.mcp.oauth.code']

    def _connect(self, user=None):
        user = user or self.user
        code = self.Code._mint(self.client, user, CALLBACK, pkce_s256(VERIFIER))
        got = self.Code._redeem(code, self.client, CALLBACK, VERIFIER)
        self.assertEqual(got, user)
        return self.Token._issue(self.client, got)

    def test_code_token_refresh(self):
        grant = self._connect()
        self.assertEqual(self.Token._user_for_access(grant['access_token']), self.user)
        renewed = self.Token._renew(grant['refresh_token'], self.client)
        self.assertTrue(renewed)
        self.assertFalse(self.Token._user_for_access(grant['access_token']))
        self.assertFalse(self.Token._renew(grant['refresh_token'], self.client))
        self.assertEqual(self.Token._user_for_access(renewed['access_token']), self.user)

    def test_a_code_works_once_and_only_with_its_verifier(self):
        code = self.Code._mint(self.client, self.user, CALLBACK, pkce_s256(VERIFIER))
        self.assertFalse(self.Code._redeem(code, self.client, CALLBACK, 'wrong-verifier'))
        self.assertFalse(self.Code._redeem(code, self.client, CALLBACK, VERIFIER))

    def test_no_lifetime_set_means_no_end(self):
        self.env['ir.config_parameter'].sudo().set_param('pns_ai_mcp.oauth_lifetime', '0')
        self._connect()
        row = self.Token.sudo().search([('user_id', '=', self.user.id)])
        self.assertFalse(row.expires_at)

    def test_clearing_the_key_cuts_the_connection(self):
        grant = self._connect()
        self.env['ai.mcp.user'].sudo().search([('user_id', '=', self.user.id)]).write({
            'mcp_api_key_hash': False, 'mcp_api_key_state': 'not_generated',
        })
        self.assertFalse(self.Token._may_connect(self.user))
        self.assertFalse(self.Token._user_for_access(grant['access_token']))
        self.assertFalse(self.Token._renew(grant['refresh_token'], self.client))

    def test_each_person_sees_and_revokes_only_their_own(self):
        self._connect(self.user)
        self._connect(self.other)
        mine = self.Token.with_user(self.user).search([])
        self.assertEqual(mine.mapped('user_id'), self.user)
        theirs = self.Token.sudo().search([('user_id', '=', self.other.id)])
        with self.assertRaises(AccessError):
            theirs.with_user(self.user).unlink()
        mine.unlink()
        self.assertFalse(self.Token.sudo().search([('user_id', '=', self.user.id)]))

    def test_the_list_tells_active_expired_and_no_key(self):
        self._connect()
        row = self.Token.with_user(self.user).search([])
        self.assertEqual(row.state, 'active')
        self.assertEqual(row.app_address, 'client.example.com')
        self.assertEqual(self.Token.with_user(self.user).search([('state', '=', 'active')]), row)
        row.sudo().write({'expires_at': '2000-01-01 00:00:00'})
        invalidate_recordset_fields(row, ['state'])
        self.assertEqual(row.state, 'expired')
        self.assertEqual(self.Token.with_user(self.user).search([('state', '=', 'expired')]), row)
        self.assertFalse(self.Token.with_user(self.user).search([('state', '=', 'active')]))
        self.assertEqual(
            self.Token.with_user(self.user).search([('state', 'in', ['active', 'expired'])]), row,
        )
        self.assertFalse(
            self.Token.with_user(self.user).search([('state', 'not in', ['active', 'expired'])]),
        )
        row.sudo().write({'expires_at': False})
        self.env['ai.mcp.user'].sudo().search([('user_id', '=', self.user.id)]).write({
            'mcp_api_key_hash': False, 'mcp_api_key_state': 'not_generated',
        })
        invalidate_recordset_fields(row, ['state'])
        self.assertEqual(row.state, 'no_key')
        self.assertEqual(self.Token.with_user(self.user).search([('state', '=', 'no_key')]), row)
        self.assertEqual(self.Token.with_user(self.user).search([('state', '!=', 'no_key')]), self.Token)

    def test_revoke_cuts_your_own_and_not_someone_elses(self):
        grant = self._connect(self.user)
        self._connect(self.other)
        theirs = self.Token.sudo().search([('user_id', '=', self.other.id)])
        with self.assertRaises(AccessError):
            theirs.with_user(self.user).action_revoke()
        mine = self.Token.with_user(self.user).search([])
        action = mine.action_revoke()
        self.assertEqual(action.get('res_model'), 'ai.mcp.oauth.token')
        self.assertFalse(self.Token.sudo().search([('user_id', '=', self.user.id)]))
        self.assertFalse(self.Token._user_for_access(grant['access_token']))
        self.assertTrue(theirs.exists())

    def test_nobody_writes_a_connection_by_rpc(self):
        self._connect()
        row = self.Token.with_user(self.user).search([])
        with self.assertRaises(AccessError):
            row.write({'expires_at': False})
