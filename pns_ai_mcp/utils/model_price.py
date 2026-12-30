# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Cost of one call from its tokens and the price of its model (no Odoo).

Some gateways answer with the cost and some only with the tokens. A price is
a dict of USD per million tokens. A model may charge more for the whole call
when its prompt goes over a length, so a cost is worked out call by call and
never from the total of a turn.
"""
from __future__ import annotations

import re

from .llm_usage import extract_cost, normalize_usage, usage_has_tokens

PRICE_KEYS = ('input', 'cache_write', 'cache_read', 'output')
_DATED = re.compile(r'-20\d{6}$')


def price_names(model_name):
    """Names to look a model up by: as written, then without its date."""
    name = (model_name or '').strip()
    names = [name] if name else []
    plain = _DATED.sub('', name)
    if plain and plain != name:
        names.append(plain)
    return names


def call_cost(usage, price):
    """USD of one call. ``prompt_tokens`` holds the cache tokens too."""
    piece = normalize_usage(usage)
    prompt = piece.get('prompt_tokens') or 0
    read = piece.get('cached_tokens') or 0
    written = piece.get('cache_creation_tokens') or 0
    plain = max(0, prompt - read - written)
    limit = price.get('threshold') or 0
    tier = 'over_' if limit and prompt > limit else ''
    rate = {key: float(price.get(tier + key) or 0.0) for key in PRICE_KEYS}
    return (
        plain * rate['input']
        + written * rate['cache_write']
        + read * rate['cache_read']
        + (piece.get('completion_tokens') or 0) * rate['output']
    ) / 1e6


def usage_with_cost(usage, price):
    """``usage`` with its cost, or marked as unknown. A reported cost wins.

    ``price`` None: nobody wrote what this model costs. That is not free.
    """
    if not isinstance(usage, dict) or not usage_has_tokens(usage):
        return usage
    if extract_cost(usage) is not None:
        return usage
    if price is None:
        return dict(usage, cost_unknown=True)
    return dict(usage, cost=call_cost(usage, price))


def cost_state(usage, cost, tokens):
    """``known`` / ``unknown`` / '' (nothing was spent) for a log row."""
    if normalize_usage(usage).get('cost_unknown'):
        return 'unknown'
    if cost is not None:
        return 'known'
    return 'unknown' if tokens else ''
