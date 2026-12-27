# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Session-bound confirmation endpoints for dangerous writes."""

import logging
from odoo import http
from odoo.http import request
from ..utils.compat import JSON_ROUTE_TYPE

_logger = logging.getLogger(__name__)


class MCPVerificationUI(http.Controller):

    def _get_owned_verification(self, verification_id):
        """Return the verification if the session can resolve it, or (None, error).

        These routes are the chat card: only the user who requested it.
        An AI Administrator resolves other users' ones in Authorizations, not here.
        """
        if not verification_id:
            return None, 'missing_id'
        verification = request.env['ai.safe.operation'].sudo().search(
            [('verification_id', '=', verification_id)], limit=1
        )
        if not verification:
            return None, 'not_found'
        if verification.user_id.id != request.env.user.id:
            _logger.warning(
                "MCP: user %s tried to confirm/cancel verification %s of another user %s",
                request.env.user.id, verification_id, verification.user_id.id
            )
            return None, 'forbidden'
        return verification, None

    def _gate_card_token(self, verification, token, need_wait=False):
        """The card token is what proves Confirm was pressed on the painted UI."""
        if verification.status in ('executed', 'cancelled', 'expired'):
            return None
        hashed = (verification.sudo().confirm_token_hash or '').strip()
        if hashed:
            if not verification._confirm_token_ok(token):
                return 'bad_token' if token else 'missing_token'
            if need_wait and not verification._confirm_wait_elapsed():
                return 'too_soon'
            return None
        if verification.status == 'pending':
            return 'missing_token'
        return None

    @http.route('/pns_ai_mcp/verification/confirm', type=JSON_ROUTE_TYPE, auth='user')
    def confirm(self, verification_id=None, confirm_token=None, **kwargs):
        """Only marks confirmed. Never runs the plan (see /execute)."""
        verification, error = self._get_owned_verification(verification_id)
        if error:
            return {'success': False, 'error': error}

        token = confirm_token or kwargs.get('confirm_token')
        gated = self._gate_card_token(verification, token, need_wait=True)
        if gated:
            return {
                'success': False,
                'error': gated,
                'verification_id': verification_id,
            }

        out = verification._resolve_confirm(confirmed_uid=request.env.user.id)
        if out.get('busy'):
            return {
                'success': False,
                'busy': True,
                'error': 'busy',
                'verification_id': verification_id,
            }
        return out

    @http.route('/pns_ai_mcp/verification/execute', type=JSON_ROUTE_TYPE, auth='user')
    def execute(self, verification_id=None, confirm_token=None, **kwargs):
        """Apply the plan of an op that is already confirmed. Timeouts; does not cancel the confirm."""
        verification, error = self._get_owned_verification(verification_id)
        if error:
            return {'success': False, 'error': error}

        token = confirm_token or kwargs.get('confirm_token')
        gated = self._gate_card_token(verification, token, need_wait=False)
        if gated:
            return {
                'success': False,
                'error': gated,
                'verification_id': verification_id,
            }

        out = verification._resolve_execute(confirmed_uid=request.env.user.id)
        if out.get('success') and out.get('status') == 'executed':
            verification._consume_confirm_token()
        return out

    @http.route('/pns_ai_mcp/verification/cancel', type=JSON_ROUTE_TYPE, auth='user')
    def cancel(self, verification_id=None, **kwargs):
        verification, error = self._get_owned_verification(verification_id)
        if error:
            return {'success': False, 'error': error}
        if verification.status == 'cancelled':
            return {
                'success': True,
                'status': 'cancelled',
                'idempotent': True,
                'verification_id': verification_id,
            }
        if verification.executed or verification.status not in ('pending',):
            return {
                'success': False,
                'error': 'not_pending',
                'status': verification.status,
                'verification_id': verification_id,
            }
        try:
            verification.cancel_by_user(cancelled_uid=request.env.user.id)
        except Exception as e:
            return {'success': False, 'error': str(e)}
        return self._cancelled_payload(verification)

    def _cancelled_payload(self, verification, idempotent=False):
        """What the chat says after a cancel: the ack and the note for the AI."""
        from ..controllers.safe_plan import (
            attach_verification_chat_hints,
            build_verification_followup_message,
        )
        data = verification.get_operation_data() or {}
        title = data.get('title') or verification.display_name or ''
        steps = data.get('plan_steps') or []
        payload = {
            'success': True,
            'status': 'cancelled',
            'verification_id': verification.verification_id,
            'followup_message': build_verification_followup_message(
                title, action='cancel',
            ),
        }
        if idempotent:
            payload['idempotent'] = True
        return attach_verification_chat_hints(
            payload, title, action='cancel', steps=steps, env=request.env,
        )

    @http.route('/pns_ai_mcp/verification/review', type=JSON_ROUTE_TYPE, auth='user')
    def review(self, verification_id=None, **kwargs):
        """The Review and confirm action of Authorizations, for a chat to open.

        One dialog wherever the person approves: Confirm and Reject live there.
        """
        verification, error = self._get_owned_verification(verification_id)
        if error:
            return {'success': False, 'error': error}
        if verification.executed or verification.status != 'pending':
            return {
                'success': False,
                'error': 'not_pending',
                'status': verification.status,
                'verification_id': verification.verification_id,
            }
        mine = request.env['ai.safe.operation'].browse(verification.id)
        return {'success': True, 'action': mine.action_review()}

    @http.route('/pns_ai_mcp/verification/outcome', type=JSON_ROUTE_TYPE, auth='user')
    def outcome(self, verification_id=None, **kwargs):
        """How a request ended, for a chat that sent the person to Review and confirm.

        Reads only: it never confirms nor applies. ``pending`` and
        ``confirmed`` mean it is not over yet.
        """
        verification, error = self._get_owned_verification(verification_id)
        if error:
            return {'success': False, 'error': error}
        if verification.executed or verification.status == 'executed':
            # Already applied: this branch of _resolve_execute only reads.
            return verification._resolve_execute()
        if verification.status == 'cancelled':
            return self._cancelled_payload(verification, idempotent=True)
        return {
            'success': verification.status in ('pending', 'confirmed'),
            'status': verification.status,
            'verification_id': verification.verification_id,
        }

    @http.route('/pns_ai_mcp/verification/pending', type=JSON_ROUTE_TYPE, auth='user')
    def pending(self, peek=False, host_screen_cards=None, **kwargs):
        """Read-only list of this user's pending cards (Security menu SoT).

        ``peek`` is for a badge that only counts: it must not rotate the token
        of a card already painted in the chat. ``host_screen_cards`` lists
        the cards this screen already paints; only the others get a token.
        """
        items = request.env['ai.safe.operation'].pending_card_payloads(
            mint_token=not peek,
            host_screen_cards=(
                host_screen_cards
                if isinstance(host_screen_cards, list) else None
            ),
        )
        return {'success': True, 'items': items}
