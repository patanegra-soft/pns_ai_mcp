# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""OAuth 2.1 routes so an MCP client signs in with the Odoo login.

Discovery (RFC 9728, RFC 8414), open client registration (RFC 7591),
authorization code with PKCE S256 (RFC 7636) and refresh. The person logs in
to Odoo as usual and presses Allow; the client never sees the password.
"""

import calendar
import json
import logging
from urllib.parse import urlencode, urlparse

from werkzeug.utils import redirect
from werkzeug.wrappers import Response

from odoo import _, http
from odoo.http import request

from ..utils.mcp_oauth_rules import (
    MAX_REDIRECT_URIS, consent_form, page_html, redirect_uri_allowed,
)

_logger = logging.getLogger(__name__)

AUTHORIZE_PATH = '/mcp/oauth/authorize'
TOKEN_PATH = '/mcp/oauth/token'
REGISTER_PATH = '/mcp/oauth/register'
RESOURCE_METADATA_PATH = '/.well-known/oauth-protected-resource'
SERVER_METADATA_PATH = '/.well-known/oauth-authorization-server'


def public_base():
    """The address the client used, behind the proxy as well."""
    req = request.httprequest
    scheme = (req.headers.get('X-Forwarded-Proto') or req.scheme or 'https').split(',')[0].strip()
    host = (req.headers.get('X-Forwarded-Host') or req.host or '').split(',')[0].strip()
    return '%s://%s' % (scheme, host)


def www_authenticate():
    """What a 401 on /mcp says so the client finds where to sign in."""
    path = request.httprequest.path.rstrip('/') or '/mcp'
    return 'Bearer resource_metadata="%s%s%s"' % (public_base(), RESOURCE_METADATA_PATH, path)


def _json(body, status=200):
    response = Response(json.dumps(body), status=status, mimetype='application/json')
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Pragma'] = 'no-cache'
    return response


def _oauth_error(error, description=None, status=400):
    body = {'error': error}
    if description:
        body['error_description'] = description
    return _json(body, status=status)


def _with_query(uri, params):
    return uri + ('&' if '?' in uri else '?') + urlencode(params)


class MCPOAuthController(http.Controller):

    # -- discovery -------------------------------------------------------

    @http.route([RESOURCE_METADATA_PATH, RESOURCE_METADATA_PATH + '/<path:resource_path>'],
                type='http', auth='none', methods=['GET'], csrf=False, cors='*',
                save_session=False)
    def protected_resource(self, resource_path=None, **kwargs):
        base = public_base()
        return _json({
            'resource': '%s/%s' % (base, (resource_path or 'mcp').strip('/')),
            'authorization_servers': [base],
            'bearer_methods_supported': ['header'],
            'scopes_supported': ['mcp'],
        })

    @http.route([SERVER_METADATA_PATH, SERVER_METADATA_PATH + '/<path:issuer_path>'],
                type='http', auth='none', methods=['GET'], csrf=False, cors='*',
                save_session=False)
    def authorization_server(self, issuer_path=None, **kwargs):
        base = public_base()
        return _json({
            'issuer': base,
            'authorization_endpoint': base + AUTHORIZE_PATH,
            'token_endpoint': base + TOKEN_PATH,
            'registration_endpoint': base + REGISTER_PATH,
            'response_types_supported': ['code'],
            'grant_types_supported': ['authorization_code', 'refresh_token'],
            'code_challenge_methods_supported': ['S256'],
            'token_endpoint_auth_methods_supported': ['none'],
            'scopes_supported': ['mcp'],
            'authorization_response_iss_parameter_supported': True,
        })

    # -- registration ----------------------------------------------------

    @http.route(REGISTER_PATH, type='http', auth='none', methods=['POST', 'OPTIONS'],
                csrf=False, cors='*', save_session=False, readonly=False)
    def register(self, **kwargs):
        try:
            body = json.loads(request.httprequest.get_data(as_text=True) or '{}')
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return _oauth_error('invalid_client_metadata', 'JSON object expected.')
        uris = body.get('redirect_uris')
        if (not isinstance(uris, list) or not uris or len(uris) > MAX_REDIRECT_URIS
                or not all(redirect_uri_allowed(u) for u in uris)):
            return _oauth_error('invalid_redirect_uri', 'https, loopback http or an app scheme.')
        name = body.get('client_name') if isinstance(body.get('client_name'), str) else ''
        client = request.env['ai.mcp.oauth.client']._register_client(name, uris)
        _logger.info('MCP OAuth: client registered (%s)', client.client_name or client.client_id)
        return _json({
            'client_id': client.client_id,
            'client_id_issued_at': calendar.timegm(client.create_date.utctimetuple()),
            'client_name': client.client_name or '',
            'redirect_uris': uris,
            'grant_types': ['authorization_code', 'refresh_token'],
            'response_types': ['code'],
            'token_endpoint_auth_method': 'none',
        }, status=201)

    # -- authorization ---------------------------------------------------

    def _check(self, params):
        """(client, None) for a well-formed request, or (client or None, reason)."""
        Client = request.env['ai.mcp.oauth.client']
        client = Client._by_client_id(params.get('client_id'))
        if not client:
            return None, 'unknown client_id'
        if not client._allows_redirect(params.get('redirect_uri')):
            return None, 'redirect_uri not registered'
        if params.get('response_type') != 'code':
            return client, 'unsupported_response_type'
        if not params.get('code_challenge') or params.get('code_challenge_method') != 'S256':
            return client, 'PKCE S256 required'
        resource = params.get('resource')
        if resource and not resource.startswith(public_base() + '/mcp'):
            return client, 'invalid_target'
        return client, None

    def _page(self, title, paragraphs, form=None, status=200, lead=''):
        response = request.make_response(
            page_html(request.env.context.get('lang'), title, paragraphs, form, lead),
            headers=[
                ('Content-Type', 'text/html; charset=utf-8'),
                ('X-Frame-Options', 'DENY'),
                ('Content-Security-Policy', "frame-ancestors 'none'"),
                ('Cache-Control', 'no-store'),
            ],
        )
        response.status_code = status
        return response

    def _back(self, params, **answer):
        answer['iss'] = public_base()
        if params.get('state'):
            answer['state'] = params['state']
        return redirect(_with_query(params['redirect_uri'], answer), code=302)

    def _refused_page(self):
        return self._page(
            _('No access to the AI engine'),
            [_('Your Odoo user cannot connect AI clients yet. '
               'Ask an AI administrator to give you MCP access.')],
            status=403,
        )

    @http.route(AUTHORIZE_PATH, type='http', auth='user', methods=['GET'])
    def authorize(self, **params):
        client, problem = self._check(params)
        if not client:
            return self._page(_('This sign-in link is not valid'), [problem], status=400)
        if problem:
            return self._back(params, error='invalid_request', error_description=problem)
        user = request.env.user
        if not request.env['ai.mcp.oauth.token']._may_connect(user):
            return self._refused_page()
        lifetime = self._lifetime_text()
        name = client.client_name or _('An AI client')
        host = urlparse(params['redirect_uri']).netloc or urlparse(params['redirect_uri']).scheme
        fields = {k: params.get(k) for k in (
            'client_id', 'redirect_uri', 'response_type', 'state', 'scope',
            'code_challenge', 'code_challenge_method', 'resource',
        )}
        fields['csrf_token'] = request.csrf_token()
        return self._page(
            _('Connect %s to Odoo') % name,
            [
                _('%(client)s wants to use Odoo as %(user)s through the AI engine (MCP).') % {
                    'client': name, 'user': user.name,
                },
                client.client_name and _(
                    'The application gave itself that name. Allow it only if you started '
                    'this connection from it and the address above is the one you expect.'
                ),
                _('It will read what you can read. Every change waits for a person to approve it.'),
                lifetime,
            ],
            lead=_('After you allow it, you go back to: %s') % host,
            form=consent_form(
                AUTHORIZE_PATH, fields, _('Allow'), _('Cancel'),
                switch_url='/web/session/logout?' + urlencode({
                    'redirect': request.httprequest.full_path,
                }),
                switch_label=_('Not %s? Sign in as someone else') % user.name,
            ),
        )

    @http.route(AUTHORIZE_PATH, type='http', auth='user', methods=['POST'], readonly=False)
    def authorize_decide(self, **params):
        client, problem = self._check(params)
        if not client:
            return self._page(_('This sign-in link is not valid'), [problem], status=400)
        if problem:
            return self._back(params, error='invalid_request', error_description=problem)
        if params.get('decision') != 'allow':
            return self._back(params, error='access_denied')
        user = request.env.user
        if not request.env['ai.mcp.oauth.token']._may_connect(user):
            return self._refused_page()
        code = request.env['ai.mcp.oauth.code']._mint(
            client, user, params['redirect_uri'], params['code_challenge'],
        )
        _logger.info('MCP OAuth: user %s allowed %s', user.id, client.client_name or client.client_id)
        return self._back(params, code=code)

    def _lifetime_text(self):
        icp = request.env['ir.config_parameter'].sudo()
        try:
            amount = int(icp.get_param('pns_ai_mcp.oauth_lifetime') or 0)
        except ValueError:
            amount = 0
        if amount <= 0:
            return _('It keeps working until you revoke it in Connected apps.')
        units = {
            'days': _('days'), 'weeks': _('weeks'),
            'months': _('months'), 'years': _('years'),
        }
        unit = units.get(icp.get_param('pns_ai_mcp.oauth_lifetime_unit'), units['days'])
        return _('It keeps working for %(amount)s %(unit)s, or until you revoke it in Connected apps.') % {
            'amount': amount, 'unit': unit,
        }

    # -- token -----------------------------------------------------------

    @http.route(TOKEN_PATH, type='http', auth='none', methods=['POST', 'OPTIONS'],
                csrf=False, cors='*', save_session=False, readonly=False)
    def token(self, **params):
        if not params:
            try:
                params = json.loads(request.httprequest.get_data(as_text=True) or '{}')
            except ValueError:
                params = {}
            if not isinstance(params, dict):
                params = {}
        client = request.env['ai.mcp.oauth.client']._by_client_id(params.get('client_id'))
        if not client:
            return _oauth_error('invalid_client', status=401)
        Token = request.env['ai.mcp.oauth.token']
        grant = params.get('grant_type')
        if grant == 'authorization_code':
            user = request.env['ai.mcp.oauth.code']._redeem(
                params.get('code'), client, params.get('redirect_uri'), params.get('code_verifier'),
            )
            if not user or not Token._may_connect(user):
                return _oauth_error('invalid_grant')
            return _json(Token._issue(client, user))
        if grant == 'refresh_token':
            out = Token._renew(params.get('refresh_token'), client)
            if not out:
                return _oauth_error('invalid_grant')
            return _json(out)
        return _oauth_error('unsupported_grant_type')
