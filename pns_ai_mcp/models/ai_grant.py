# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Accreditations: who may act outside an Odoo session, in a person's name.

A holder (today a phone) keeps a secret of its own. The person does not
approve each change again: an AI Administrator accredited the holder once,
from an Odoo session. The MCP key cannot accredit, so an agent holding it
cannot accredit itself; at most it leaves a pending row with a code that
nobody has on their screen.

One way in without an administrator's click: promiscuous mode, which an
administrator turns on (Settings, or the Tools of the list). Every row it
lets in stays marked for review. A holder that was waiting gets in too;
one that was revoked does not.

Who the holder is comes from its API key, never from this row. The
temporary key PIN of AI Users only hands that key over: it accredits
nothing. A phone that changes hands asks again under its new person.
"""
import hashlib
import secrets
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.pns_base.utils.compat import check_access

ICP_OPEN_MODE = 'pns_ai_mcp.grant_open_mode'

#: No 0/O, 1/I: the code is read aloud and compared by eye.
_CODE_ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
#: Last use is a hint for the list, not a log: one write every few minutes.
_TOUCH_EVERY = timedelta(minutes=5)


def hash_grant_secret(raw):
    """SHA-256 of a holder secret. Empty in, empty out."""
    raw = (raw or '').strip()
    if not raw:
        return ''
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def open_mode_on(env):
    """Promiscuous mode: new holders come in accredited, marked for review."""
    value = env['ir.config_parameter'].sudo().get_param(ICP_OPEN_MODE) or ''
    return value.strip().lower() in ('1', 'true', 'yes')


class AiGrant(models.Model):
    _name = 'ai.grant'
    _description = 'Accreditation'
    _order = 'create_date desc, id desc'

    name = fields.Char(
        string='Holder', readonly=True,
        help='What the holder said it is when it asked, such as the phone and the app.',
    )
    holder_kind = fields.Selection(
        [('device', 'Device')],
        string='Kind', required=True, default='device', readonly=True,
    )
    scope = fields.Selection(
        [('approve', 'Accept my pending changes')],
        string='May', required=True, default='approve', readonly=True,
        help='Accept: the holder presses Accept on the changes its person has '
             'waiting, as the person would. It writes nothing by itself.',
    )
    user_id = fields.Many2one(
        'res.users', string='On behalf of', required=True, readonly=True,
        index=True, ondelete='cascade',
    )
    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('accredited', 'Accredited'),
            ('revoked', 'Revoked'),
        ],
        string='State', required=True, default='pending', readonly=True,
        index=True,
    )
    code = fields.Char(
        string='Code', readonly=True,
        help='Shown on the holder. Accredit only the row whose code is the one '
             'on the screen of that phone.',
    )
    secret_hash = fields.Char(
        readonly=True, index=True, copy=False, groups='base.group_system',
    )
    origin = fields.Selection(
        [
            # Old rows only: a PIN no longer accredits.
            ('pin', 'Sign-in PIN'),
            ('open', 'Promiscuous mode'),
            ('admin', 'AI Administrator'),
        ],
        string='Accredited by way of', readonly=True,
    )
    to_review = fields.Boolean(
        string='To review', readonly=True,
        help='It came in while promiscuous mode was on. Check it and mark it reviewed, or revoke it.',
    )
    accredited_by = fields.Many2one('res.users', string='Accredited by', readonly=True)
    accredited_at = fields.Datetime(string='Accredited on', readonly=True)
    revoked_by = fields.Many2one('res.users', string='Revoked by', readonly=True)
    revoked_at = fields.Datetime(string='Revoked on', readonly=True)
    last_used = fields.Datetime(string='Last used', readonly=True)
    after_revoke = fields.Boolean(
        string='Asked again after a revoke', readonly=True,
        help='This holder had been revoked. Only an AI Administrator lets it in again, '
             'even with promiscuous mode on.',
    )
    open_mode = fields.Boolean(string='Promiscuous mode', compute='_compute_open_mode')
    # What the holder says about itself, each time it opens. Labels to help
    # someone fix a phone, never a proof of anything.
    device_model = fields.Char(string='Model', readonly=True)
    device_os = fields.Char(string='Operating system', readonly=True)
    device_browser = fields.Char(string='Browser', readonly=True)
    device_app = fields.Char(
        string='App', readonly=True,
        help='How it runs (Android app, installed web app or browser tab) and the version it loaded.',
    )
    device_screen = fields.Char(string='Screen', readonly=True)
    device_lang = fields.Char(string='Language', readonly=True)
    user_agent = fields.Char(string='User agent', readonly=True)
    last_ip = fields.Char(string='Last address', readonly=True)

    def _compute_open_mode(self):
        on = open_mode_on(self.env)
        for grant in self:
            grant.open_mode = on

    @api.model
    def open_mode_state(self):
        """Whether promiscuous mode is on, for the chip of the list. Only for who may read the list."""
        check_access(self, 'read')
        return open_mode_on(self.env)

    # RPC write() does not honour readonly=True. The state is the system's:
    # it changes inside sudo(), after the buttons below checked the caller.
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(_('Only the system can open an accreditation.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and vals:
            raise AccessError(_('Only the system can change an accreditation.'))
        return super().write(vals)

    @api.model
    def _new_code(self):
        raw = ''.join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
        return '%s-%s-%s' % (raw[:2], raw[2:4], raw[4:])

    @api.model
    def _enroll(self, user, name, open_door=True):
        """A new holder for *user*. Returns ``(grant, raw_secret)``.

        The raw secret is said once, to the holder, and kept here only as a
        hash. ``open_door=False`` is a holder whose last row was revoked:
        promiscuous mode does not undo that, now or while it waits.
        """
        raw = secrets.token_urlsafe(32)
        vals = {
            'name': (name or '').strip()[:120] or _('Unnamed device'),
            'user_id': user.id,
            'code': self._new_code(),
            'secret_hash': hash_grant_secret(raw),
        }
        now = fields.Datetime.now()
        if not open_door:
            vals['after_revoke'] = True
        if open_door and open_mode_on(self.env):
            vals.update(
                state='accredited', origin='open', accredited_at=now,
                to_review=True,
            )
        return self.sudo().create(vals), raw

    def _admit_while_open(self):
        """A holder still waiting gets in while promiscuous mode is on, marked for review."""
        waiting = self.filtered(lambda g: g.state == 'pending' and not g.after_revoke)
        if waiting and open_mode_on(self.env):
            waiting.sudo().write({
                'state': 'accredited',
                'origin': 'open',
                'accredited_at': fields.Datetime.now(),
                'to_review': True,
            })
        return self

    @api.model
    def _by_secret(self, raw, user):
        """The row behind *raw* for *user*, in any state. Empty if it is not theirs."""
        hashed = hash_grant_secret(raw)
        if not hashed or not user:
            return self.browse()
        return self.sudo().search([
            ('secret_hash', '=', hashed),
            ('user_id', '=', user.id),
        ], limit=1)

    def _note_device(self, facts, ip='', agent='', name=''):
        """Keep what the holder said about itself. Writes only what changed.

        *facts* comes from the holder: ``model``, ``os``, ``browser``, ``app``,
        ``screen``, ``lang``. Anything else is ignored. *ip* and *agent* are
        what the server saw.
        """
        self.ensure_one()
        facts = facts if isinstance(facts, dict) else {}
        said = {
            'device_' + key: str(facts.get(key) or '').strip()[:120]
            for key in ('model', 'os', 'browser', 'app', 'screen', 'lang')
        }
        said.update(
            user_agent=(agent or '').strip()[:400],
            last_ip=(ip or '').strip()[:64],
            name=(name or '').strip()[:120],
        )
        grant = self.sudo()
        vals = {key: value for key, value in said.items() if value and value != (grant[key] or '')}
        if vals:
            grant.write(vals)
        grant._touch()

    def _usable(self):
        self.ensure_one()
        return self.state == 'accredited' and self.user_id.active

    def _touch(self):
        now = fields.Datetime.now()
        for grant in self.sudo():
            if not grant.last_used or now - grant.last_used > _TOUCH_EVERY:
                grant.write({'last_used': now})

    def _holder_payload(self):
        """What the holder shows: its state and, until accredited, its code."""
        self.ensure_one()
        out = {'state': self.state}
        if self.state != 'accredited':
            out['code'] = self.code or ''
        return out

    def _accept(self, verification):
        """Accept *verification* as this holder's person. The same confirm as Authorizations."""
        self.ensure_one()
        if not self._usable() or self.scope != 'approve':
            return {'success': False, 'error': 'not_accredited'}
        if verification.user_id != self.user_id:
            return {'success': False, 'error': 'forbidden'}
        self._touch()
        out = verification._resolve_confirm_and_execute(
            confirmed_uid=self.user_id.id,
        )
        if isinstance(out, dict) and out.get('success') is not False:
            verification.sudo().write({'grant_id': self.id})
        return out

    def _ensure_ai_admin(self):
        if self.env.su or self.env.user.has_group('pns_ai_mcp.group_ai_admin'):
            return
        raise AccessError(_('Only an AI Administrator can accredit.'))

    def action_accredit(self):
        self._ensure_ai_admin()
        self.sudo().filtered(lambda g: g.state != 'accredited').write({
            'state': 'accredited',
            'origin': 'admin',
            'accredited_by': self.env.uid,
            'accredited_at': fields.Datetime.now(),
            'to_review': False,
            'revoked_by': False,
            'revoked_at': False,
        })
        return True

    def action_revoke(self):
        """An AI Administrator revokes any; a person, their own."""
        admin = self.env.su or self.env.user.has_group('pns_ai_mcp.group_ai_admin')
        if not admin and any(g.user_id != self.env.user for g in self):
            raise AccessError(_('You can only revoke your own accreditations.'))
        self.sudo().filtered(lambda g: g.state != 'revoked').write({
            'state': 'revoked',
            'to_review': False,
            'revoked_by': self.env.uid,
            'revoked_at': fields.Datetime.now(),
        })
        return True

    def action_mark_reviewed(self):
        self._ensure_ai_admin()
        self.sudo().write({'to_review': False})
        return True
