# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Rules of the Odoo sign-in for MCP clients that need no database."""

import base64
import calendar
import hashlib
import hmac
import html
import secrets
from datetime import timedelta
from urllib.parse import urlparse

LIFETIME_UNITS = ('days', 'weeks', 'months', 'years')
MAX_REDIRECT_URIS = 10
_REFUSED_SCHEMES = frozenset({'javascript', 'data', 'file', 'vbscript', 'about', 'blob'})
_LOOPBACK_HOSTS = frozenset({'localhost', '127.0.0.1', '::1'})


def escape(value):
    return html.escape(str(value), quote=True)


def new_secret(prefix):
    return prefix + secrets.token_urlsafe(32)


def pkce_s256(verifier):
    digest = hashlib.sha256((verifier or '').encode('ascii', 'ignore')).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')


def pkce_matches(verifier, challenge):
    if not verifier or not challenge:
        return False
    return hmac.compare_digest(pkce_s256(verifier), challenge)


def redirect_uri_allowed(uri):
    """https anywhere, http only back to this machine, an app scheme (RFC 8252)."""
    if not uri or not isinstance(uri, str) or len(uri) > 2000:
        return False
    try:
        parts = urlparse(uri)
    except ValueError:
        return False
    scheme = (parts.scheme or '').lower()
    if not scheme or scheme in _REFUSED_SCHEMES or parts.fragment:
        return False
    if scheme == 'https':
        return bool(parts.hostname)
    if scheme == 'http':
        return (parts.hostname or '').lower() in _LOOPBACK_HOSTS
    return True


def session_expiry(lifetime, unit, now):
    """End of a new connection, or False when it lasts until revoked."""
    try:
        amount = int(lifetime or 0)
    except (TypeError, ValueError):
        amount = 0
    if amount <= 0:
        return False
    if unit == 'weeks':
        return now + timedelta(weeks=amount)
    if unit in ('months', 'years'):
        months = amount * (12 if unit == 'years' else 1)
        year, month = divmod(now.month - 1 + months, 12)
        year += now.year
        day = min(now.day, calendar.monthrange(year, month + 1)[1])
        return now.replace(year=year, month=month + 1, day=day)
    return now + timedelta(days=amount)


def page_html(lang, title, paragraphs, form='', lead=''):
    """A small page in the style of the login screen. Every text is escaped here.

    ``lead`` goes in bold under the title: what the person must check first.
    """
    body = ''.join('<p>%s</p>' % escape(p) for p in paragraphs if p)
    if lead:
        body = '<p class="lead"><strong>%s</strong></p>' % escape(lead) + body
    return (
        '<!DOCTYPE html><html lang="%(lang)s"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>%(title)s</title><style>'
        'body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;'
        'background:#f2f3f5;color:#222;margin:0;display:flex;min-height:100vh;'
        'align-items:center;justify-content:center}'
        '.card{background:#fff;max-width:28rem;margin:1rem;padding:2rem;'
        'border-radius:.5rem;box-shadow:0 2px 8px rgba(0,0,0,.12)}'
        'h1{font-size:1.3rem;margin:0 0 1rem}p{line-height:1.45}'
        '.lead{background:#f5eef3;border-left:3px solid #714b67;padding:.5rem .75rem;'
        'overflow-wrap:anywhere}'
        '.actions{display:flex;gap:.75rem;margin-top:1.5rem}'
        'button{flex:1;padding:.65rem;border-radius:.3rem;font-size:1rem;cursor:pointer;'
        'border:1px solid #714b67}'
        '.allow{background:#714b67;color:#fff}.deny{background:#fff;color:#714b67}'
        '.busy button{pointer-events:none;opacity:.55}.busy button.go{opacity:1}'
        '.busy button.go::after{content:"";display:inline-block;width:.9em;height:.9em;'
        'margin-left:.5em;vertical-align:-.12em;border:2px solid currentColor;'
        'border-right-color:transparent;border-radius:50%%;animation:spin .7s linear infinite}'
        '@keyframes spin{to{transform:rotate(360deg)}}'
        '.switch{margin-top:1.25rem;font-size:.9rem;text-align:center}'
        '.switch a{color:#714b67}'
        '</style></head><body><div class="card"><h1>%(title)s</h1>%(body)s%(form)s'
        '</div></body></html>'
    ) % {
        'lang': escape((lang or 'en').replace('_', '-')),
        'title': escape(title),
        'body': body,
        'form': form or '',
    }


def consent_form(action, values, allow_label, deny_label, switch_url=None, switch_label=None):
    """Allow / Cancel. Once pressed, both buttons stop and the pressed one spins."""
    hidden = ''.join(
        '<input type="hidden" name="%s" value="%s">' % (escape(k), escape(v))
        for k, v in values.items() if v is not None
    )
    switch = ''
    if switch_url and switch_label:
        switch = '<p class="switch"><a href="%s">%s</a></p>' % (escape(switch_url), escape(switch_label))
    return (
        '<form method="post" action="%s" onsubmit="this.classList.add(\'busy\')">%s'
        '<div class="actions">'
        '<button class="deny" type="submit" name="decision" value="deny" '
        'onclick="this.classList.add(\'go\')">%s</button>'
        '<button class="allow" type="submit" name="decision" value="allow" '
        'onclick="this.classList.add(\'go\')">%s</button>'
        '</div></form>%s'
    ) % (escape(action), hidden, escape(deny_label), escape(allow_label), switch)
