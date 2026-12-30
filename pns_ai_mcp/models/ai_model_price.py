# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""What a model costs, for the gateways that only answer with tokens."""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from ..utils.model_price import PRICE_KEYS, price_names

_DIGITS = (16, 4)


class AiModelPrice(models.Model):
    _name = 'ai.model.price'
    _description = 'AI model price'
    _order = 'name'

    name = fields.Char(
        string='Model',
        required=True,
        index=True,
        help='The model identifier as the provider calls it.',
    )
    active = fields.Boolean(default=True)
    input = fields.Float(
        string='Input / M', digits=_DIGITS,
        help='USD per million prompt tokens that do not touch the cache.',
    )
    cache_write = fields.Float(
        string='Cache write / M', digits=_DIGITS,
        help='USD per million prompt tokens written to the cache.',
    )
    cache_read = fields.Float(
        string='Cache read / M', digits=_DIGITS,
        help='USD per million prompt tokens read from the cache.',
    )
    output = fields.Float(
        string='Output / M', digits=_DIGITS,
        help='USD per million answer tokens.',
    )
    threshold = fields.Integer(
        string='Long prompt from',
        help='A call whose prompt has more tokens than this (cache included) '
             'pays the long prompt prices. 0: one price for any length.',
    )
    over_input = fields.Float(string='Long prompt: input / M', digits=_DIGITS)
    over_cache_write = fields.Float(string='Long prompt: cache write / M', digits=_DIGITS)
    over_cache_read = fields.Float(string='Long prompt: cache read / M', digits=_DIGITS)
    over_output = fields.Float(string='Long prompt: output / M', digits=_DIGITS)
    source = fields.Char(
        string='Source',
        help='Where the price was read, and when.',
    )

    @api.constrains('name', 'active')
    def _check_one_price(self):
        for rec in self:
            if rec.active and self.search_count([
                ('name', '=', rec.name), ('id', '!=', rec.id),
            ]):
                raise ValidationError(
                    _('The model "%s" already has a price.') % rec.name
                )

    @api.constrains(
        'input', 'cache_write', 'cache_read', 'output', 'threshold',
        'over_input', 'over_cache_write', 'over_cache_read', 'over_output',
    )
    def _check_not_negative(self):
        for rec in self:
            if rec.threshold < 0 or any(
                rec[tier + key] < 0 for tier in ('', 'over_') for key in PRICE_KEYS
            ):
                raise ValidationError(_('A price cannot be negative.'))

    @api.model
    def _price_of(self, model_name):
        """Price dict of a model, or None when nobody wrote one."""
        for name in price_names(model_name):
            rec = self.sudo().search([('name', '=', name)], limit=1)
            if rec:
                price = {
                    tier + key: rec[tier + key]
                    for tier in ('', 'over_') for key in PRICE_KEYS
                }
                price['threshold'] = rec.threshold
                return price
        return None
