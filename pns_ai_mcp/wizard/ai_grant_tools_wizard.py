# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Accreditation Tools: promiscuous mode on/off and the rows to review."""

from odoo import fields, models

from ..models.ai_grant import ICP_OPEN_MODE, open_mode_on


class GrantToolsWizard(models.TransientModel):
    _name = 'ai.grant.tools.wizard'
    _description = 'Accreditation Tools'

    open_mode = fields.Boolean(
        string='Promiscuous mode',
        default=lambda self: open_mode_on(self.env),
        readonly=True,
    )
    to_review_count = fields.Integer(
        string='To review',
        default=lambda self: self.env['ai.grant'].search_count([('to_review', '=', True)]),
        readonly=True,
    )

    def _set_open_mode(self, on):
        self.env['ai.grant']._ensure_ai_admin()
        self.env['ir.config_parameter'].sudo().set_param(ICP_OPEN_MODE, 'True' if on else 'False')
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_open_mode_on(self):
        return self._set_open_mode(True)

    def action_open_mode_off(self):
        return self._set_open_mode(False)

    def action_show_to_review(self):
        action = self.env.ref('pns_ai_mcp.action_ai_grants').read()[0]
        action['context'] = {'search_default_to_review': 1}
        return action
