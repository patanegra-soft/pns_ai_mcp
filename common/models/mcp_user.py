# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""MCP user model: per-user API keys and access scope."""

import secrets
import string
from datetime import timedelta

import psycopg2

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, UserError

from ..utils import mcp_ui
from ..utils.import_export_guard import ensure_ai_admin
from ..utils.api_key import hash_api_key, normalize_to_hash
from ..utils.key_pin import (
    ICP_PIN_UNTIL,
    compact_pin,
    parse_key_list,
    pin_days,
    pin_length,
    pin_shaped,
)
from ..utils.portable_io import export_record_dict, import_vals_from_dict
from ..utils.compat import (
    USER_GROUPS_FIELD,
    USER_ALL_GROUPS_FIELD,
    user_has_group,
    user_has_group_direct,
    user_add_group,
    user_remove_group,
    invalidate_recordset_fields,
)
import logging

_logger = logging.getLogger(__name__)


class MCPUser(models.Model):
    """MCP User profile — links an Odoo user to the AI ecosystem.

    This model extends ``res.users`` with AI-specific fields (API key, group
    membership flags). It does NOT define a new permission model; it uses
    standard Odoo groups (``res.groups``) for authorization.

    Permission model (v2 — orthogonal capabilities)
    ==============================================

    ========================  ====================================================
    Group                     Capabilities
    ========================  ====================================================
    **User** (internal user    Read via MCP API key / chat. No CRUD, external
    + MCP API key, no extra    URL or external API until explicitly granted.
    AI groups)
    **AI Writer**             CRUD via safe_plan_request + AI content mgmt.
    **AI External URL**       fetch_url via safe_plan_request.
    **AI External API**       api_call (MCP/OpenAPI) via safe_plan_request.
    **AI Administrator**      All of the above + infrastructure administration.
    ========================  ====================================================

    API key (MCP user — NOT to be confused with ``ai.provider.api_key``)
    ================================================================

    This key authenticates **external** clients against ``/mcp`` (Cursor, Claude
    Desktop…). It is **not** the LLM gateway credential; that one lives in
    ``ai.provider.api_key`` (admins only, used server-side at inference).

    An internal host does **not** use this key's value to chat: it goes through the
    Odoo session + in-process ``AgentEngine``. Here all that matters is that
    ``mcp_api_key_hash`` exists (UI access pass). See ``docs/dos_credenciales_api.md``.

    We are the *verifier* of this credential, so we store only a one-way
    **SHA-256 hash** in ``mcp_api_key_hash``, never the plaintext. The raw key
    is shown to the admin only once, at generation time ("copy it now").
    See ``utils/api_key.py`` and ``docs/decisions/api_key_hashing.md``.

    Without a generated hash, internal AI menus and host systray icons stay hidden
    for that user (external MCP clients also cannot authenticate).
    """
    _name = 'ai.mcp.user'
    _description = 'MCP User'
    _rec_name = 'user_id'
    _order = 'user_id'
    # The hash moves the access: the same client key works on the target.
    _pns_secret_fields = ('mcp_api_key_hash',)

    # One2one relation with res.users (unique field)
    user_id = fields.Many2one(
        'res.users',
        string='User',
        required=True,
        ondelete='cascade',
        index=True
    )

    # Related fields from the user (readonly)
    name = fields.Char(
        string='Name',
        related='user_id.name',
        readonly=True,
        store=True
    )

    email = fields.Char(
        string='Email',
        related='user_id.email',
        readonly=True,
        store=True
    )

    login = fields.Char(
        string='Login',
        related='user_id.login',
        readonly=True,
        store=True
    )

    # SHA-256 hash of the authentication token. We NEVER store the plaintext:
    # the raw key is shown once at generation time and then only its hash is
    # kept. Indexed for O(1) lookup on the MCP endpoint. An export carries it
    # only when the admin says secrets go in the file.
    mcp_api_key_hash = fields.Char(
        string='AI API Key (hash)',
        copy=False,
        readonly=True,
        index=True,
        help='One-way SHA-256 hash of the API key. The plaintext key is shown '
             'only once, at generation time. Portable across instances.'
    )

    mcp_api_key_state = fields.Selection(
        [
            ('not_generated', 'Not generated'),
            ('generated', 'Generated'),
        ],
        string='AI API Key Status',
        default='not_generated',
        readonly=True,
        copy=False
    )

    mcp_api_key_generated_date = fields.Datetime(
        string='Generated on',
        readonly=True,
        copy=False
    )

    # Temporary key PIN. It is visible to AI Administrators: it only hands a
    # person their API key, it accredits nothing. The key it stands for is
    # in the column key_pin_key, which is not a field (see init): no read,
    # export or AI sandbox reaches it; only the paste box shows it back to an
    # AI Administrator (key_list_text). A spent PIN goes and the key stays,
    # so New PIN still works. Both are wiped when the list expires, when the
    # person leaves the list and when the key changes.
    key_pin = fields.Char(
        string='PIN',
        readonly=True,
        copy=False,
        groups='pns_ai_mcp.group_ai_admin',
        help='Hands this person their API key once. Read it out or send it.',
    )
    # An app that takes the PIN in its link adds its own column after key_pin,
    # labelled with the app's name. The engine names no app.

    # AI permission flags — synced with res.groups (compute + inverse).
    is_mcp_manager = fields.Boolean(
        string='AI Administrator',
        compute='_compute_is_mcp_manager',
        inverse='_inverse_is_mcp_manager',
        store=False,
        help='Full AI infrastructure management: providers, API keys, agents, '
             'system skills/contexts, logs. Implies Writer, External URL and External API.',
    )
    is_ai_writer = fields.Boolean(
        string='AI Writer',
        compute='_compute_is_ai_writer',
        inverse='_inverse_is_ai_writer',
        store=False,
        help='Create, edit or delete Odoo records through supervised operations (CRUD steps).',
    )
    is_ai_external_url = fields.Boolean(
        string='AI External URL',
        compute='_compute_is_ai_external_url',
        inverse='_inverse_is_ai_external_url',
        store=False,
        help='Query external HTTP/HTTPS URLs through supervised operations (fetch_url).',
    )
    is_ai_external_api = fields.Boolean(
        string='AI External API',
        compute='_compute_is_ai_external_api',
        inverse='_inverse_is_ai_external_api',
        store=False,
        help='Call tools on configured external API servers (MCP or OpenAPI) '
             'through supervised operations (api_call).',
    )
    is_ai_conversational = fields.Boolean(
        string='AI Conversational',
        compute='_compute_is_ai_conversational',
        inverse='_inverse_is_ai_conversational',
        store=False,
        help='Open-world AI dialogue (chat, walkie AI, MCP client). '
             'Does not grant Writer or Administrator.',
    )

    last_mcp_client_label = fields.Char(
        string='Last MCP Client',
        readonly=True,
        copy=False,
        help='Name and version of the last external MCP client (Cursor, Claude…). '
             'Updated on each MCP initialize handshake.',
    )
    last_mcp_client_ip = fields.Char(
        string='Last MCP Client IP',
        readonly=True,
        copy=False,
    )
    last_mcp_client_seen = fields.Datetime(
        string='Last MCP Client Seen',
        readonly=True,
        copy=False,
    )
    mcp_url = fields.Char(
        string='Connector address',
        compute='_compute_mcp_url',
        help='Paste it as the address of a custom connector (Claude, Cursor…). '
             'Each person then signs in with their own Odoo user.',
    )

    def _compute_mcp_url(self):
        base = (self.env['ir.config_parameter'].sudo().get_param('web.base.url') or '').rstrip('/')
        for rec in self:
            rec.mcp_url = base + '/mcp' if base else False

    def _register_mcp_client(self, label, remote_ip=None):
        """Persist external MCP client identity (survives worker restarts).

        A client such as Claude sends discover, tools/list and tools/call at
        the same moment, and each request stamps this same row. Left in the
        request's write queue, the clash surfaced at the next flush (the
        discovery log of the tool call) and killed that transaction: the
        question's log row and the matched service instructions were lost.
        The stamp is bookkeeping, so it is written in its own savepoint and a
        clash only drops this stamp; the request goes on.
        """
        if not label:
            return
        vals = {
            'last_mcp_client_label': str(label)[:255],
            'last_mcp_client_seen': fields.Datetime.now(),
        }
        if remote_ip:
            vals['last_mcp_client_ip'] = str(remote_ip)[:64]
        try:
            with self.env.cr.savepoint():
                self.sudo().write(vals)
        except psycopg2.Error as exc:
            _logger.info('MCP: last client stamp skipped (concurrent request): %s', exc)

    @api.model
    def _get_last_mcp_client_label(self, user_id):
        if not user_id:
            return None
        mu = self.sudo().search([('user_id', '=', user_id)], limit=1)
        return mu.last_mcp_client_label if mu else None

    def _ai_security_group(self, xml_id):
        return self.env.ref('pns_ai_mcp.%s' % xml_id, raise_if_not_found=False)

    def _inverse_ai_group_flag(self, group_xml_id, field_name):
        group = self._ai_security_group(group_xml_id)
        if not group:
            return
        for record in self:
            if not record.user_id:
                continue
            enabled = record[field_name]
            if enabled:
                if not user_has_group_direct(record.user_id, group):
                    user_add_group(record.user_id, group)
                    _logger.info(
                        "MCP: User %s added to group %s",
                        record.user_id.name, group_xml_id,
                    )
            elif user_has_group_direct(record.user_id, group):
                user_remove_group(record.user_id, group)
                _logger.info(
                    "MCP: User %s removed from group %s",
                    record.user_id.name, group_xml_id,
                )
            invalidate_recordset_fields(record, [field_name])
            invalidate_recordset_fields(
                record.user_id, [USER_GROUPS_FIELD, USER_ALL_GROUPS_FIELD],
            )

    @api.depends('user_id')
    def _compute_is_mcp_manager(self):
        group = self._ai_security_group('group_ai_admin')
        for record in self:
            if record.user_id and group:
                record.is_mcp_manager = user_has_group(record.user_id, group)
            else:
                record.is_mcp_manager = False

    def _inverse_is_mcp_manager(self):
        self._inverse_ai_group_flag('group_ai_admin', 'is_mcp_manager')
        self._compute_is_mcp_manager()

    @api.depends('user_id')
    def _compute_is_ai_writer(self):
        group = self._ai_security_group('group_ai_writer')
        for record in self:
            if record.user_id and group:
                record.is_ai_writer = user_has_group(record.user_id, group)
            else:
                record.is_ai_writer = False

    def _inverse_is_ai_writer(self):
        self._inverse_ai_group_flag('group_ai_writer', 'is_ai_writer')
        self._compute_is_ai_writer()

    @api.depends('user_id')
    def _compute_is_ai_external_url(self):
        group = self._ai_security_group('group_ai_external_url')
        for record in self:
            if record.user_id and group:
                record.is_ai_external_url = user_has_group(record.user_id, group)
            else:
                record.is_ai_external_url = False

    def _inverse_is_ai_external_url(self):
        self._inverse_ai_group_flag('group_ai_external_url', 'is_ai_external_url')
        self._compute_is_ai_external_url()

    @api.depends('user_id')
    def _compute_is_ai_external_api(self):
        group = self._ai_security_group('group_ai_external_api')
        for record in self:
            if record.user_id and group:
                record.is_ai_external_api = user_has_group(record.user_id, group)
            else:
                record.is_ai_external_api = False

    def _inverse_is_ai_external_api(self):
        self._inverse_ai_group_flag('group_ai_external_api', 'is_ai_external_api')
        self._compute_is_ai_external_api()

    @api.depends('user_id')
    def _compute_is_ai_conversational(self):
        group = self._ai_security_group('group_ai_conversational')
        for record in self:
            if record.user_id and group:
                record.is_ai_conversational = user_has_group(record.user_id, group)
            else:
                record.is_ai_conversational = False

    def _inverse_is_ai_conversational(self):
        self._inverse_ai_group_flag('group_ai_conversational', 'is_ai_conversational')
        self._compute_is_ai_conversational()

    @api.model
    def user_has_mcp_api_key(self, user=None):
        """True if the user has an active MCP API key (non-empty hash)."""
        user = user or self.env.user
        for rec in self.sudo().search([('user_id', '=', user.id)]):
            raw = rec.mcp_api_key_hash
            if raw and str(raw).strip():
                return True
        return False

    @api.model_create_multi
    def create(self, vals_list):
        """Override create so only one record is created per user"""
        for vals in vals_list:
            if 'user_id' in vals:
                # Check there is no record for this user yet
                existing = self.with_context(mcp_skip_ensure_all_users=True).search(
                    [('user_id', '=', vals['user_id'])], limit=1,
                )
                if existing:
                    raise UserError(_('An MCP record already exists for this user'))
        
        # Filter out fields the model does not have, to avoid errors
        # (useful when other modules leak their fields in)
        model_fields = self._fields
        filtered_vals_list = []
        for vals in vals_list:
            filtered_vals = {k: v for k, v in vals.items() if k in model_fields}
            if len(filtered_vals) != len(vals):
                extra_fields = set(vals.keys()) - set(filtered_vals.keys())
                _logger.debug("MCP: Fields ignored on record create: %s", extra_fields)
            filtered_vals_list.append(filtered_vals)
        if not self.env.su:
            for vals in filtered_vals_list:
                if vals.get('mcp_api_key_hash') and not self._may_set_key_of(
                    self.env['res.users'].browse(vals.get('user_id') or ()),
                ):
                    raise AccessError(_(
                        'Only a Settings administrator can set the API key of '
                        'another Settings administrator.'
                    ))

        records = super(MCPUser, self).create(filtered_vals_list)
        if any(vals.get('mcp_api_key_hash') for vals in filtered_vals_list):
            records._forget_app_menu_cache()
        return records

    def write(self, vals):
        """Override write to filter out fields foreign to the model."""
        # Filter out fields the model does not have, to avoid errors
        # (useful when other modules leak their fields in)
        model_fields = self._fields
        filtered_vals = {k: v for k, v in vals.items() if k in model_fields}
        if len(filtered_vals) != len(vals):
            extra_fields = set(vals.keys()) - set(filtered_vals.keys())
            _logger.debug("MCP: Fields ignored on record write: %s", extra_fields)
        # The field is readonly only on screen; an RPC write still lands here.
        if filtered_vals.get('mcp_api_key_hash') and not self.env.su:
            self._ensure_key_admin()
        if 'key_pin' in filtered_vals and not self.env.su:
            raise AccessError(_('Only the system sets a PIN.'))

        result = super(MCPUser, self).write(filtered_vals)
        if 'mcp_api_key_hash' in filtered_vals:
            self._forget_app_menu_cache()
            # The held key is no longer theirs.
            self._drop_key_pins()
        return result

    def _forget_app_menu_cache(self):
        """A host may hide its icon until a key exists. The menu list is cached."""
        try:
            self.env['ir.ui.menu'].clear_caches()
        except Exception:
            _logger.debug('MCP: menu cache clear skipped', exc_info=True)

    @api.model
    def ensure_all_users_have_record(self):
        """
        Create MCP records for every active internal user that has none.
        Called when the list opens (ensure_all_users context).
        """
        skip = {'mcp_skip_ensure_all_users': True}
        mcp = self.env['ai.mcp.user'].with_context(**skip)
        active_users = self.env['res.users'].with_context(**skip).search([
            ('active', '=', True),
            ('share', '=', False),
        ])
        created_count = 0

        for user in active_users:
            existing = mcp.search([('user_id', '=', user.id)], limit=1)
            if not existing:
                mcp.create({'user_id': user.id})
                created_count += 1
        
        if created_count > 0:
            _logger.info("MCP: Created %d MCP records for existing users", created_count)
        
        return created_count

    def _store_api_key_hash(self, raw_key):
        """Persist the SHA-256 hash of ``raw_key`` (plaintext is never stored)."""
        self.ensure_one()
        try:
            self.sudo().write({
                'mcp_api_key_hash': hash_api_key(raw_key),
                'mcp_api_key_state': 'generated',
                'mcp_api_key_generated_date': fields.Datetime.now(),
            })
        except Exception as e:
            _logger.error("MCP: Error storing API key hash for user %s: %s", self.user_id.name, str(e))
            raise UserError(_("Technical error while storing API key")) from e

    def _do_generate_mcp_api_key(self):
        """
        Generate a new API key with secrets, store ONLY its hash and return
        the plaintext value ONCE so the admin sees it ("copy it now").

        Returns:
            str: the plaintext API key (it cannot be recovered again).

        Raises:
            UserError: If generation fails
        """
        self.ensure_one()

        # Generate a secure API key (32 alphanumeric characters)
        alphabet = string.ascii_letters + string.digits
        api_key = ''.join(secrets.choice(alphabet) for _ in range(32))

        self._store_api_key_hash(api_key)
        _logger.info("MCP: API key generated for user %s (ID: %s)", self.user_id.name, self.user_id.id)
        return api_key

    def action_generate_mcp_api_key(self):
        """
        Public action to generate an API key. Called from the wizard.

        Returns:
            str: the plaintext API key (show it once; only its hash is stored).
        """
        self._ensure_key_admin()
        self.ensure_one()
        return self._do_generate_mcp_api_key()

    def set_mcp_api_key(self, raw_key):
        """Force an API key value chosen by the admin (like setting a
        password). Only the hash is stored; the admin already knows the value.

        Accepts both plaintext (it gets hashed) and a hash already computed
        on another instance (stored as is).
        """
        self._ensure_key_admin()
        self.ensure_one()
        if not raw_key or not str(raw_key).strip():
            raise UserError(_("The API key value cannot be empty"))
        self.sudo().write({
            'mcp_api_key_hash': normalize_to_hash(str(raw_key).strip()),
            'mcp_api_key_state': 'generated',
            'mcp_api_key_generated_date': fields.Datetime.now(),
        })
        _logger.info("MCP: API key forced/imported for user %s (ID: %s)", self.user_id.name, self.user_id.id)
        return True

    def generate_mcp_api_key(self):
        """
        Open the wizard to generate an API key.
        It always asks for confirmation, like geopunch_attendance.
        """
        self.ensure_one()
        
        # Always open the wizard (with or without an API key)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Generate AI API Key',
            'res_model': 'ai.api.key.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_mcp_user_id': self.id,
            }
        }

    def clear_mcp_api_key(self):
        """Show the confirmation wizard to delete the API key"""
        self.ensure_one()
        
        if not self.mcp_api_key_hash:
            # If there is no API key, do nothing
            return mcp_ui.client_notification(
                _('Information'),
                _('This user has no API key.'),
                notification_type='info',
                sticky=False,
            )
        
        # Show the confirmation wizard
        return {
            'type': 'ir.actions.act_window',
            'name': _('Delete MCP API Key'),
            'res_model': 'ai.api.key.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_mcp_user_id': self.id,
                'default_is_clear': True,
            }
        }

    def action_import_mcp_api_key(self):
        """Open the wizard in import mode to paste an existing key from another instance."""
        self.ensure_one()
        ensure_ai_admin(self.env)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Import MCP API Key'),
            'res_model': 'ai.api.key.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_mcp_user_id': self.id,
                'default_is_import': True,
            }
        }

    def name_get(self):
        """Show the related user's name"""
        result = []
        for record in self:
            if record.user_id:
                result.append((record.id, record.user_id.name))
            else:
                result.append((record.id, _('No user')))
        return result

    @api.model
    def action_open_mcp_users_list(self):
        """Sync internal users, then open the list (menu entry)."""
        self.with_context(mcp_skip_ensure_all_users=True).ensure_all_users_have_record()
        action = self.env.ref('pns_ai_mcp.action_mcp_users').sudo().read()[0]
        ctx = action.get('context') or {}
        if isinstance(ctx, str):
            from odoo.tools.safe_eval import safe_eval
            ctx = safe_eval(ctx) if ctx else {}
        action['context'] = dict(ctx, mcp_ensure_all_users_done=True)
        return action

    @api.model
    def _maybe_ensure_all_users(self):
        """Auto-create MCP rows when opening the Users list (ensure_all_users context)."""
        if not self.env.context.get('ensure_all_users'):
            return
        if self.env.context.get('mcp_skip_ensure_all_users'):
            return
        if self.env.context.get('mcp_ensure_all_users_done'):
            return
        self.with_context(
            mcp_skip_ensure_all_users=True,
            mcp_ensure_all_users_done=True,
        ).ensure_all_users_have_record()

    @api.model
    def _search(self, domain, *args, **kwargs):
        """O17+ list views call _search/search_fetch, not search/search_read."""
        self._maybe_ensure_all_users()
        return super(MCPUser, self)._search(domain, *args, **kwargs)

    @api.model
    def search_fetch(self, domain, *args, **kwargs):
        self._maybe_ensure_all_users()
        return super(MCPUser, self).search_fetch(domain, *args, **kwargs)

    @api.model
    def web_search_read(self, domain, *args, **kwargs):
        # Version-agnostic signature: Odoo 14/15/16 use (domain, fields, ...) without
        # count_limit; Odoo 17+ uses (domain, specification, ..., count_limit). We only
        # intercept to auto-create rows and pass the arguments through as they are.
        self._maybe_ensure_all_users()
        return super(MCPUser, self).web_search_read(domain, *args, **kwargs)

    @api.model
    def search(self, domain, *args, **kwargs):
        self._maybe_ensure_all_users()
        return super(MCPUser, self).search(domain, *args, **kwargs)

    @api.model
    def search_read(self, *args, **kwargs):
        self._maybe_ensure_all_users()
        return super(MCPUser, self).search_read(*args, **kwargs)

    # Fields managed specially during import/export (identity, relational)
    _EXPORT_SKIP_FIELDS = {
        'id', 'create_uid', 'create_date', 'write_uid', 'write_date',
        '__last_update', 'display_name',
        'user_id',  # set by the wizard from the login match
        'key_pin',  # a few days' PIN, not configuration
    }

    @api.model
    def _import_vals_from_json_row(self, user_data):
        """Build ORM vals from a JSON row using dynamic field introspection.

        RESILIENT: iterates model._fields via portable_io. Unknown/invalid
        keys are skipped with a warning — never blocks the import.

        Accepts both:
        - new exports: ``mcp_api_key_hash`` (already hashed → stored as-is).
        - legacy exports / manual entries: ``mcp_api_key`` or ``api_key``
          (plaintext → hashed on the fly).

        Returns: (vals_dict, has_api_key, warnings_list)
        """
        warnings = []

        # ── Credential: prefer the already-hashed value, fall back to legacy
        #    plaintext keys (which we hash). We never persist plaintext. ──
        key_hash = ''
        try:
            raw = (
                user_data.get('mcp_api_key_hash')
                or user_data.get('mcp_api_key')
                or user_data.get('api_key')
                or ''
            )
            if isinstance(raw, str) and raw.strip():
                key_hash = normalize_to_hash(raw.strip())
        except Exception as e:
            warnings.append("api_key: %s" % e)

        # Dynamic field mapping. We skip the credential fields here and set them
        # explicitly below so a legacy plaintext value never lands verbatim.
        vals, field_warnings = import_vals_from_dict(
            self, user_data,
            skip_fields={
                'user_id', 'mcp_api_key', 'api_key', 'mcp_api_key_hash',
            },
            key_aliases={'is_ai_admin': 'is_mcp_manager'},
        )
        warnings.extend(field_warnings)

        if key_hash:
            vals['mcp_api_key_hash'] = key_hash
            vals['mcp_api_key_state'] = 'generated'
            vals['mcp_api_key_generated_date'] = fields.Datetime.now()
        else:
            # A copy without secrets: the key state belongs to a key this file lacks.
            vals.pop('mcp_api_key_state', None)
            vals.pop('mcp_api_key_generated_date', None)

        return vals, bool(key_hash), warnings

    def _export_user_dict(self, include_secrets=False):
        """Export a single user record to a portable dict using dynamic fields.

        The AI permission flags are fields with an inverse, so they travel as
        fields and the import puts the groups back.
        """
        try:
            return export_record_dict(self, skip_fields={
                'user_id',
            }, include_secrets=include_secrets)
        except Exception:
            return {'login': self.login or '', 'name': self.name or ''}

    def action_export_users(self, *args, **kwargs):
        """Export all MCP users to a JSON file (asks for secrets first)."""
        ensure_ai_admin(self.env)
        del args, kwargs
        if not self.env['ai.mcp.user'].search_count([]):
            return mcp_ui.open_json_export_empty_wizard(
                self.env,
                dialog_title=_('Export'),
                message=_('There are no users to export.'),
            )
        return self.env['pns.export.secrets.wizard'].ask(
            self.browse(), '_pns_export_all_users',
        )

    def action_export_selected(self, *args, **kwargs):
        """Export selected MCP users to JSON (asks for secrets first)."""
        ensure_ai_admin(self.env)
        del args, kwargs
        if not self:
            return mcp_ui.open_json_export_empty_wizard(
                self.env,
                dialog_title=_('Export'),
                message=_('No users selected for export.'),
            )
        return self.env['pns.export.secrets.wizard'].ask(
            self, '_pns_export_selected_users',
        )

    def _pns_export_all_users(self, include_secrets=False):
        ensure_ai_admin(self.env)
        users = self.env['ai.mcp.user'].search([])
        return users._export_users_file('mcp_users', include_secrets)

    def _pns_export_selected_users(self, include_secrets=False):
        ensure_ai_admin(self.env)
        return self._export_users_file('mcp_users_selected', include_secrets)

    def _export_users_file(self, artifact, include_secrets):
        export_data = [user._export_user_dict(include_secrets) for user in self]
        filename = mcp_ui.build_export_filename(
            self.env, artifact, 'json', secrets=include_secrets,
        )
        attachment = mcp_ui.write_json_attachment(
            self.env, filename, export_data,
        )
        return mcp_ui.open_json_export_wizard(
            self.env,
            dialog_title=_('Export result'),
            summary_text=_('%s user(s) exported.') % len(export_data),
            count=len(export_data),
            attachment=attachment,
        )

    def action_import_users(self, *args, **kwargs):
        """Open wizard to import MCP users from JSON."""
        ensure_ai_admin(self.env)
        del args, kwargs
        return {
            'type': 'ir.actions.act_window',
            'name': _('Import MCP Users'),
            'res_model': 'ai.import.users.wizard',
            'view_mode': 'form',
            'views': [[False, 'form']],
            'target': 'new',
        }

    def _ensure_key_admin(self):
        if self.env.su or self.env.user._is_superuser():
            return
        if not self.env.user.has_group('pns_ai_mcp.group_ai_admin'):
            raise AccessError(_('Only AI Administrators can manage MCP API keys.'))
        for record in self:
            if not self._may_set_key_of(record.user_id):
                raise AccessError(_(
                    'Only a Settings administrator can set the API key of '
                    'another Settings administrator.'
                ))

    @api.model
    def _may_set_key_of(self, user):
        """Whether the caller may set *user*'s key.

        A key logs in as its owner, so a Settings administrator's key is set
        only by the system, by another Settings administrator or by that
        same person.
        """
        env = self.env
        if env.su or env.user._is_superuser() or not user or user.id == env.uid:
            return True
        system = env.ref('base.group_system', raise_if_not_found=False)
        if not system or not user_has_group(user.sudo(), system):
            return True
        return user_has_group(env.user.sudo(), system)

    @api.model
    def _drop_key_unless_allowed(self, vals, user):
        """Take the key out of import *vals* if the caller may not set *user*'s.

        The AI permissions stay. Returns the warning for the import report,
        or an empty string when nothing was taken out.
        """
        if not vals.get('mcp_api_key_hash') or self._may_set_key_of(user):
            return ''
        for name in ('mcp_api_key_hash', 'mcp_api_key_state', 'mcp_api_key_generated_date'):
            vals.pop(name, None)
        return _(
            "%s is a Settings administrator: the API key was not imported "
            "(only a Settings administrator can set it). The AI permissions were."
        ) % user.login

    # --- Temporary key PIN ---------------------------------------------------

    def init(self):
        super().init()
        self.env.cr.execute(
            'ALTER TABLE ai_mcp_user ADD COLUMN IF NOT EXISTS key_pin_key varchar'
        )

    @api.model
    def _key_list_until(self):
        """When the key list stops being valid, or None. A past date wipes it."""
        raw = self.env['ir.config_parameter'].sudo().get_param(ICP_PIN_UNTIL) or ''
        until = fields.Datetime.to_datetime(raw) if raw else None
        if until and until > fields.Datetime.now():
            return until
        if raw or self.sudo().search_count([('key_pin', '!=', False)]):
            self._wipe_key_list()
        return None

    @api.model
    def _wipe_key_list(self):
        self.sudo().search([('key_pin', '!=', False)]).write({'key_pin': False})
        self.env.cr.execute(
            'UPDATE ai_mcp_user SET key_pin_key = NULL WHERE key_pin_key IS NOT NULL'
        )
        self.env['ir.config_parameter'].sudo().set_param(ICP_PIN_UNTIL, '')

    def _drop_key_pins(self):
        ids = tuple(self.ids)
        if not ids:
            return
        self.sudo().filtered('key_pin').write({'key_pin': False})
        self.env.cr.execute(
            'UPDATE ai_mcp_user SET key_pin_key = NULL WHERE id IN %s', (ids,),
        )

    def _held_key(self):
        """The key this PIN stands for, still this person's. Empty if not."""
        self.ensure_one()
        self.env.cr.execute(
            'SELECT key_pin_key FROM ai_mcp_user WHERE id = %s FOR UPDATE',
            (self.id,),
        )
        row = self.env.cr.fetchone()
        key = (row and row[0]) or ''
        if key and hash_api_key(key) == (self.sudo().mcp_api_key_hash or ''):
            return key
        return ''

    def _give_pin(self, key):
        """A fresh PIN for this person, standing for *key*."""
        self.ensure_one()
        length = pin_length(self.env)
        for _attempt in range(20):
            digits = ''.join(secrets.choice('0123456789') for _i in range(length))
            if not self.sudo().search_count([('key_pin', '=', digits)]):
                break
        else:
            raise UserError(_('Could not make a free PIN. Try again.'))
        self.sudo().write({'key_pin': digits})
        self.env.cr.execute(
            'UPDATE ai_mcp_user SET key_pin_key = %s WHERE id = %s', (key, self.id),
        )
        return digits

    @api.model
    def key_list_state(self):
        """For the chip on AI Users: are PINs valid, for how many days, for whom."""
        if not self.env.user.has_group('pns_ai_mcp.group_ai_admin'):
            return {'live': False, 'days': 0, 'count': 0}
        until = self._key_list_until()
        if not until:
            return {'live': False, 'days': 0, 'count': 0}
        left = until - fields.Datetime.now()
        return {
            'live': True,
            'days': max(1, left.days + (1 if left.seconds else 0)),
            'count': self.sudo().search_count([('key_pin', '!=', False)]),
        }

    @api.model
    def load_key_list(self, text):
        """Paste the key list: each person on it whose key is right gets a PIN.

        The pasted list replaces the one before, and lives the days set in
        Settings. A PIN already given stays while its key is the same: what
        was sent still works. Returns how many people are on the list and the
        emails left out.
        """
        ensure_ai_admin(self.env)
        rows = parse_key_list(text)
        people = {}
        for record in self.sudo().search([('mcp_api_key_hash', '!=', False)]):
            for name in (record.login, record.email):
                if name:
                    people.setdefault(name.strip().lower(), record)
        on_list = self.sudo().browse()
        made, left_out = 0, []
        for email, key in sorted(rows.items()):
            record = people.get(email)
            if not record or hash_api_key(key) != record.mcp_api_key_hash:
                left_out.append(email)
                continue
            if record in on_list:
                continue
            if not (record.key_pin and record._held_key() == key):
                record._give_pin(key)
            on_list |= record
            made += 1
        self.env.cr.execute(
            'SELECT id FROM ai_mcp_user WHERE key_pin_key IS NOT NULL OR key_pin IS NOT NULL'
        )
        held = self.sudo().browse([row[0] for row in self.env.cr.fetchall()])
        (held - on_list)._drop_key_pins()
        if not made:
            self._wipe_key_list()
        else:
            until = fields.Datetime.now() + timedelta(days=pin_days(self.env))
            self.env['ir.config_parameter'].sudo().set_param(
                ICP_PIN_UNTIL, fields.Datetime.to_string(until),
            )
        _logger.info('MCP: key list loaded, %s PINs, %s rows left out', made, len(left_out))
        return {'made': made, 'left_out': left_out}

    @api.model
    def key_list_text(self):
        """The list in Odoo, as it is pasted: ``email, key, name`` per row.

        Only for an AI Administrator: it is the list they pasted.
        """
        ensure_ai_admin(self.env)
        if not self._key_list_until():
            return ''
        self.env.cr.execute(
            'SELECT id, key_pin_key FROM ai_mcp_user '
            'WHERE key_pin_key IS NOT NULL ORDER BY name, id'
        )
        lines = []
        for record_id, key in self.env.cr.fetchall():
            record = self.sudo().browse(record_id)
            if hash_api_key(key) == (record.mcp_api_key_hash or ''):
                lines.append('%s, %s, %s' % (
                    record.email or record.login, key, record.name or '',
                ))
        return ''.join(line + '\n' for line in lines)

    @api.model
    def clear_key_list(self):
        """Every PIN and every key held for them, gone."""
        ensure_ai_admin(self.env)
        self._wipe_key_list()
        return True

    def action_new_key_pin(self):
        """Another PIN for the same key. The old one stops working."""
        ensure_ai_admin(self.env)
        if not self._key_list_until():
            raise UserError(_('No key list in Odoo. Paste it from Tools → Key list.'))
        for record in self:
            key = record._held_key()
            if not key:
                raise UserError(_(
                    '%s is not on the key list, or the key changed. '
                    'Paste the list again.'
                ) % record.user_id.display_name)
            record._give_pin(key)
        return True

    def action_drop_key_pin(self):
        ensure_ai_admin(self.env)
        self._drop_key_pins()
        return True

    @api.model
    def _cron_wipe_key_list(self):
        self._key_list_until()

    @api.model
    def _redeem_key_pin(self, raw, ip=None):
        """Hand the API key a temporary PIN stands for.

        Returns ``{'ok': True, 'api_key'}`` or ``{'ok': False, 'error',
        'counted'}``. Spending is not marked here: the app calls
        ``_consume_key_pin`` once it has logged in. A value that is not
        PIN-shaped is not an attempt; a correct API key must be checked by the
        caller first. *ip* is the address the server saw, never one the client
        sent.
        """
        length = pin_length(self.env)
        raw = compact_pin(raw, length)
        if not pin_shaped(raw, length):
            return {'ok': False, 'error': 'invalid', 'counted': False}
        Block = self.env['ai.key.pin.block'].sudo()
        if Block._is_blocked(ip):
            return {'ok': False, 'error': 'blocked', 'counted': False}
        owner = self.browse()
        if self._key_list_until():
            owner = self.sudo().search([('key_pin', '=', raw)], limit=1)
        if not owner or not owner.user_id.active:
            paused = Block._note_failure(ip)
            return {
                'ok': False,
                'error': 'blocked' if paused else 'invalid',
                'counted': True,
            }
        key = owner._held_key()
        if not key:
            owner._drop_key_pins()
            return {'ok': False, 'error': 'mismatch', 'counted': False}
        _logger.info(
            'MCP: temporary PIN handed the API key to an app for user %s',
            owner.user_id.id,
        )
        return {'ok': True, 'api_key': key}

    @api.model
    def _consume_key_pin(self, raw, user):
        """The app logged in with this PIN: it is spent."""
        raw = compact_pin(raw, pin_length(self.env))
        if not raw or not user:
            return False
        self.sudo().search([
            ('key_pin', '=', raw), ('user_id', '=', user.id),
        ]).write({'key_pin': False})
        return True

