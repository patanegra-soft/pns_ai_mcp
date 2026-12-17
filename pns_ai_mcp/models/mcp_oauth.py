# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Sign in to the MCP server with the Odoo login (OAuth 2.1).

Odoo is the authorization server here: an MCP client (Claude, Cursor…)
registers itself, sends the person to Odoo to log in and press Allow, and
gets a token that works on /mcp like the API key. The API key stays the
pass: whoever has none cannot connect this way either.

Only hashes are stored. The access token lasts an hour and the client renews
it with the refresh token; the connection itself lasts what Settings say
(nothing set = until someone revokes it).
"""

from collections.abc import Iterable
from datetime import timedelta
from urllib.parse import urlparse

from odoo import api, fields, models
from odoo.addons.pns_base.utils.compat import ODOO_VERSION

from ..utils.api_key import hash_api_key
from ..utils.mcp_oauth_rules import new_secret, pkce_matches, session_expiry

ACCESS_TTL = timedelta(hours=1)
CODE_TTL = timedelta(minutes=5)
# The connection list shows when it was used; one write per stretch is enough.
LAST_USED_STEP = timedelta(minutes=10)
LIFETIME_PARAM = 'pns_ai_mcp.oauth_lifetime'
LIFETIME_UNIT_PARAM = 'pns_ai_mcp.oauth_lifetime_unit'
UNREGISTERED_CLIENT_TTL = timedelta(days=1)


class MCPOAuthClient(models.Model):
    _name = 'ai.mcp.oauth.client'
    _description = 'MCP Sign-in Client'
    _rec_name = 'client_name'
    _order = 'id desc'

    client_id = fields.Char(string='Client ID', required=True, readonly=True, index=True, copy=False)
    client_name = fields.Char(string='Client name', readonly=True)
    redirect_uris = fields.Text(string='Redirect URIs', readonly=True)

    if ODOO_VERSION >= 19:
        _client_id_unique = models.Constraint(
            'unique(client_id)',
            'The client ID must be unique.',
        )
    else:
        _sql_constraints = [
            ('client_id_unique', 'unique(client_id)', 'The client ID must be unique.'),
        ]

    @api.model
    def _register_client(self, name, redirect_uris):
        return self.sudo().create({
            'client_id': new_secret('mcpc_'),
            'client_name': (name or '').strip()[:120] or False,
            'redirect_uris': '\n'.join(redirect_uris),
        })

    @api.model
    def _by_client_id(self, client_id):
        if not client_id or not isinstance(client_id, str):
            return self.browse()
        return self.sudo().search([('client_id', '=', client_id)], limit=1)

    def _redirect_uri_list(self):
        self.ensure_one()
        return [u for u in (self.redirect_uris or '').split('\n') if u]

    def _allows_redirect(self, uri):
        self.ensure_one()
        return bool(uri) and uri in self._redirect_uri_list()

    @api.autovacuum
    def _gc_unused_clients(self):
        """Registration is open; a client nobody connected with goes after a day."""
        stale = self.sudo().search([
            ('create_date', '<', fields.Datetime.now() - UNREGISTERED_CLIENT_TTL),
        ])
        Token = self.env['ai.mcp.oauth.token'].sudo()
        used = set(Token.search([('client_id', 'in', stale.ids)]).mapped('client_id').ids)
        stale.filtered(lambda c: c.id not in used).unlink()


class MCPOAuthCode(models.Model):
    _name = 'ai.mcp.oauth.code'
    _description = 'MCP Sign-in Code'

    code_hash = fields.Char(required=True, index=True, readonly=True, copy=False)
    client_id = fields.Many2one('ai.mcp.oauth.client', required=True, ondelete='cascade', readonly=True)
    user_id = fields.Many2one('res.users', required=True, ondelete='cascade', readonly=True)
    redirect_uri = fields.Char(required=True, readonly=True)
    code_challenge = fields.Char(required=True, readonly=True)
    expires_at = fields.Datetime(required=True, readonly=True)

    @api.model
    def _mint(self, client, user, redirect_uri, code_challenge):
        raw = new_secret('mcpa_')
        self.sudo().create({
            'code_hash': hash_api_key(raw),
            'client_id': client.id,
            'user_id': user.id,
            'redirect_uri': redirect_uri,
            'code_challenge': code_challenge,
            'expires_at': fields.Datetime.now() + CODE_TTL,
        })
        return raw

    @api.model
    def _redeem(self, raw, client, redirect_uri, verifier):
        """The user behind a valid code, once. Any try burns the code."""
        code = self.sudo().search([('code_hash', '=', hash_api_key(raw))], limit=1)
        if not code:
            return self.env['res.users']
        user = code.user_id
        ok = (
            code.expires_at > fields.Datetime.now()
            and code.client_id == client
            and code.redirect_uri == redirect_uri
            and pkce_matches(verifier, code.code_challenge)
        )
        code.unlink()
        return user if ok else self.env['res.users']

    @api.autovacuum
    def _gc_expired_codes(self):
        self.sudo().search([('expires_at', '<', fields.Datetime.now())]).unlink()


class MCPOAuthToken(models.Model):
    """One connection: a client signed in as a person. Deleting it revokes it."""
    _name = 'ai.mcp.oauth.token'
    _description = 'MCP Connected App'
    _rec_name = 'client_name'
    _order = 'id desc'

    client_id = fields.Many2one('ai.mcp.oauth.client', string='Registered client', required=True, ondelete='cascade', readonly=True)
    client_name = fields.Char(string='Application', readonly=True)
    user_id = fields.Many2one('res.users', string='User', required=True, ondelete='cascade', index=True, readonly=True)
    expires_at = fields.Datetime(
        string='Valid until', readonly=True,
        help='Empty: it keeps working until someone revokes it.',
    )
    last_used = fields.Datetime(string='Last used', readonly=True)
    access_hash = fields.Char(index=True, readonly=True, copy=False, groups='base.group_system')
    access_expires = fields.Datetime(readonly=True, copy=False, groups='base.group_system')
    refresh_hash = fields.Char(index=True, readonly=True, copy=False, groups='base.group_system')
    state = fields.Selection(
        [('active', 'Active'), ('expired', 'Expired'), ('no_key', 'No API key')],
        string='State', compute='_compute_state', search='_search_state',
        help='No API key: the person lost their key, so this connection no longer works either.',
    )
    app_address = fields.Char(
        string='App address', compute='_compute_app_address',
        help='Where Odoo sends the sign-in back. The name is what the app says it is; '
             'the sign-in only reaches this address.',
    )

    def _keyed_user_ids(self):
        return {
            rec.user_id.id
            for rec in self.env['ai.mcp.user'].sudo().search([('mcp_api_key_hash', '!=', False)])
            if rec.user_id and str(rec.mcp_api_key_hash).strip()
        }

    @api.depends('expires_at', 'user_id')
    def _compute_state(self):
        now = fields.Datetime.now()
        keyed = self._keyed_user_ids()
        for token in self:
            if token.expires_at and token.expires_at <= now:
                token.state = 'expired'
            elif token.user_id.id not in keyed:
                token.state = 'no_key'
            else:
                token.state = 'active'

    def _search_state(self, operator, value):
        """Odoo 19 hands ``=`` / ``!=`` over as ``in`` / ``not in``, with an ``OrderedSet``."""
        if operator not in ('=', '!=', 'in', 'not in'):
            raise ValueError('state is searched with =, !=, in or not in')
        many = isinstance(value, Iterable) and not isinstance(value, str)
        wanted = set(value) if many else {value}
        now = fields.Datetime.now()
        keyed = list(self._keyed_user_ids())
        live = ['|', ('expires_at', '=', False), ('expires_at', '>', now)]
        domains = {
            'expired': [('expires_at', '!=', False), ('expires_at', '<=', now)],
            'no_key': live + [('user_id', 'not in', keyed)],
            'active': live + [('user_id', 'in', keyed)],
        }
        ids = set()
        for state in wanted:
            if state in domains:
                ids.update(self.sudo().search(domains[state]).ids)
        return [('id', 'in' if operator in ('=', 'in') else 'not in', list(ids))]

    @api.depends('client_id')
    def _compute_app_address(self):
        for token in self:
            hosts = []
            for uri in token.sudo().client_id._redirect_uri_list():
                parts = urlparse(uri)
                host = parts.hostname or parts.scheme
                if host and host not in hosts:
                    hosts.append(host)
            token.app_address = ', '.join(hosts)

    def action_revoke(self):
        """A person revokes their own connections; an AI Administrator, any (record rules)."""
        self.unlink()
        return self.env['ir.actions.act_window']._for_xml_id('pns_ai_mcp.action_mcp_oauth_tokens')

    def _new_pair(self):
        access = new_secret('mcpt_')
        refresh = new_secret('mcpr_')
        vals = {
            'access_hash': hash_api_key(access),
            'access_expires': fields.Datetime.now() + ACCESS_TTL,
            'refresh_hash': hash_api_key(refresh),
        }
        return access, refresh, vals

    def _grant(self, access, refresh):
        return {
            'access_token': access,
            'token_type': 'Bearer',
            'expires_in': int(ACCESS_TTL.total_seconds()),
            'refresh_token': refresh,
            'scope': 'mcp',
        }

    @api.model
    def _issue(self, client, user):
        icp = self.env['ir.config_parameter'].sudo()
        access, refresh, vals = self._new_pair()
        vals.update({
            'client_id': client.id,
            'client_name': client.client_name or client.client_id,
            'user_id': user.id,
            'expires_at': session_expiry(
                icp.get_param(LIFETIME_PARAM), icp.get_param(LIFETIME_UNIT_PARAM),
                fields.Datetime.now(),
            ),
        })
        self.sudo().create(vals)
        return self._grant(access, refresh)

    @api.model
    def _renew(self, raw_refresh, client):
        """New pair for a live connection; the old refresh token stops working."""
        if not raw_refresh or not client:
            return None
        token = self.sudo().search([('refresh_hash', '=', hash_api_key(raw_refresh))], limit=1)
        if not token or token.client_id != client or not token._alive():
            return None
        access, refresh, vals = token._new_pair()
        token.write(vals)
        return self._grant(access, refresh)

    @api.model
    def _may_connect(self, user):
        """The API key is the pass: no key, no sign-in either."""
        return bool(user) and bool(user.active) and self.env['ai.mcp.user'].user_has_mcp_api_key(user)

    def _alive(self):
        self.ensure_one()
        if self.expires_at and self.expires_at <= fields.Datetime.now():
            return False
        return self._may_connect(self.user_id)

    @api.model
    def _user_for_access(self, raw):
        token = self.sudo().search([('access_hash', '=', hash_api_key(raw))], limit=1)
        now = fields.Datetime.now()
        if not token or not token.access_expires or token.access_expires <= now or not token._alive():
            return self.env['res.users']
        if not token.last_used or token.last_used < now - LAST_USED_STEP:
            token.write({'last_used': now})
        return token.user_id

    @api.autovacuum
    def _gc_expired_connections(self):
        self.sudo().search([
            ('expires_at', '!=', False),
            ('expires_at', '<', fields.Datetime.now()),
        ]).unlink()
