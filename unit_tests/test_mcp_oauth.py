# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Sign in to /mcp with the Odoo login: rules and the doors that use them."""
from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'common' / 'utils'))

from mcp_oauth_rules import (  # noqa: E402
    consent_form,
    page_html,
    pkce_matches,
    pkce_s256,
    redirect_uri_allowed,
    session_expiry,
)

_CONTROLLERS = ROOT / 'common' / 'controllers'
_OAUTH = (_CONTROLLERS / 'mcp_oauth.py').read_text(encoding='utf-8')
_MAIN = (_CONTROLLERS / 'main.py').read_text(encoding='utf-8')
_MODEL = (ROOT / 'common' / 'models' / 'mcp_oauth.py').read_text(encoding='utf-8')
_ROUTE = re.compile(r'@http\.route\((.*?)\)\s*\n\s*def (\w+)', re.S)


def test_pkce_s256_matches_the_rfc_example():
    # RFC 7636, appendix B.
    verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
    assert pkce_s256(verifier) == 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'
    assert pkce_matches(verifier, 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM')
    assert not pkce_matches('other', 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM')
    assert not pkce_matches('', '')


def test_redirect_uris():
    assert redirect_uri_allowed('https://client.example.com/api/mcp/auth_callback')
    assert redirect_uri_allowed('http://127.0.0.1:33418/callback')
    assert redirect_uri_allowed('http://localhost:6274/oauth/callback')
    assert redirect_uri_allowed('exampleapp://oauth/callback')
    assert not redirect_uri_allowed('http://example.com/callback')
    assert not redirect_uri_allowed('javascript:alert(1)')
    assert not redirect_uri_allowed('https://example.com/cb#frag')
    assert not redirect_uri_allowed('')
    assert not redirect_uri_allowed(None)


def test_no_lifetime_means_until_revoked():
    now = datetime(2026, 1, 31, 12, 0)
    assert session_expiry(None, 'days', now) is False
    assert session_expiry(0, 'years', now) is False
    assert session_expiry('x', 'days', now) is False
    assert session_expiry(2, 'weeks', now) == datetime(2026, 2, 14, 12, 0)
    assert session_expiry(1, 'months', now) == datetime(2026, 2, 28, 12, 0)
    assert session_expiry(1, 'years', now) == datetime(2027, 1, 31, 12, 0)
    assert session_expiry(3, 'bogus', now) == datetime(2026, 2, 3, 12, 0)


def test_the_page_escapes_what_the_client_sends():
    html = page_html('es_ES', 'Connect <b>x</b>', ['<script>alert(1)</script>'],
                     consent_form('/mcp/oauth/authorize', {'state': '"><img src=x>'}, 'Allow', 'Cancel'))
    assert '<script>alert' not in html
    assert '<b>x</b>' not in html
    assert '"><img' not in html
    assert 'lang="es-ES"' in html


def test_the_return_address_leads_in_bold_and_escaped():
    html = page_html('en_US', 'Connect x', ['body'], lead='You go back to: evil.example<script>')
    assert '<p class="lead"><strong>You go back to: evil.example&lt;script&gt;</strong></p><p>body</p>' in html


def test_consent_says_the_client_named_itself():
    assert 'The application gave itself that name.' in _OAUTH
    assert "lead=_('After you allow it, you go back to: %s') % host" in _OAUTH


def test_consent_switch_link_is_escaped():
    form = consent_form('/mcp/oauth/authorize', {}, 'Allow', 'Cancel',
                        switch_url='/web/session/logout?redirect="><x', switch_label='Not <b>me</b>?')
    assert '"><x' not in form
    assert '<b>me</b>' not in form
    assert 'class="switch"' in form


def test_routes():
    routes = {name: args for args, name in _ROUTE.findall(_OAUTH)}
    assert "auth='user'" in routes['authorize']
    assert "auth='user'" in routes['authorize_decide']
    # The Allow form posts with the session: Odoo's CSRF check stays on.
    assert 'csrf=False' not in routes['authorize_decide']
    for name in ('register', 'token'):
        assert "auth='none'" in routes[name] and 'readonly=False' in routes[name]
        assert 'save_session=False' in routes[name]


def test_a_401_on_mcp_points_to_the_sign_in():
    assert "'WWW-Authenticate': www_authenticate()" in _MAIN
    assert "response.headers['WWW-Authenticate'] = www_authenticate()" in _MAIN


def test_the_api_key_stays_the_pass():
    body = _MODEL.split('def _may_connect', 1)[1].split('\n    def ', 1)[0]
    assert 'user_has_mcp_api_key' in body
    assert 'not Token._may_connect(user)' in _OAUTH
    assert "_may_connect(user)" in _OAUTH.split('def authorize_decide', 1)[1]


def test_only_hashes_are_stored():
    for name in ('access_hash', 'refresh_hash', 'code_hash'):
        assert name + "': hash_api_key(" in _MODEL
    assert 'access_token = fields' not in _MODEL
    assert 'refresh_token = fields' not in _MODEL


def test_the_connected_apps_screen_shows_no_token_and_asks_before_revoking():
    views = [
        (ROOT / 'stacks' / stack / 'pns_ai_mcp' / 'views' / 'mcp_oauth_views.xml').read_text(encoding='utf-8')
        for stack in ('owl1', 'owl2', 'owl3')
    ]
    assert views[0] == views[1] == views[2]
    view = views[1]
    for secret in ('access_hash', 'refresh_hash', 'access_expires'):
        assert secret not in view
    assert view.count('name="action_revoke"') == 2
    assert view.count('confirm=') == 2
    revoke = _MODEL.split('def action_revoke', 1)[1].split('\n    def ', 1)[0]
    assert 'self.unlink()' in revoke
    assert 'sudo' not in revoke
