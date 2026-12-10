# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Do Odoo's record rules leave rows of a model out for this user?

Odoo drops those rows from search and read_group and says nothing. The
answer is read from the filter Odoo itself computes for this user on every
search (``ir.rule._compute_domain``; ``Model._access_domain`` once the rules
live in ``ir.access``). Odoo builds it with its own rights; nothing here
reads a rule or counts a row beyond the user's.

The filter is judged by its shape, never by the data:
- the rule that keeps the user's companies does not count (the user picked
  them; Odoo shows them in the corner);
- an OR that holds a value and its opposite (``type = x`` / ``type != x``)
  lets every row through, so group rules that add up to all are not partial;
- anything else may leave rows out.
"""
from __future__ import annotations

_COMPANY_FIELDS = ('company_id', 'company_ids')
_OPPOSITE = {'=': '!=', '!=': '=', 'in': 'not in', 'not in': 'in'}
_NARY = ('&', '|')


def _items(domain):
    """The filter as a prefix list, whatever form this Odoo returns."""
    if domain is None or domain is True:
        return []
    if isinstance(domain, (list, tuple)):
        return list(domain)
    return list(iter(domain))


def _is_leaf(term):
    return isinstance(term, (list, tuple)) and len(term) == 3


def _tree(domain):
    """Prefix list → nested ``(op, children)`` / ``('leaf', term)``."""
    items = _items(domain)
    pos = 0

    def node():
        nonlocal pos
        term = items[pos]
        pos += 1
        if term in _NARY:
            return (term, [node(), node()])
        if term == '!':
            return ('!', [node()])
        return ('leaf', tuple(term) if _is_leaf(term) else term)

    terms = []
    while pos < len(items):
        terms.append(node())
    if not terms:
        return ('leaf', (1, '=', 1))
    return terms[0] if len(terms) == 1 else ('&', terms)


def _frozen(value):
    if isinstance(value, (list, tuple, set)):
        return tuple(sorted(repr(v) for v in value))
    return repr(value)


def _or_leaves(node, out):
    op, children = node[0], node[1]
    if op == '|':
        for child in children:
            _or_leaves(child, out)
    elif op == 'leaf':
        out.append(children)
    return out


def _holds_both_sides(node):
    seen = set()
    for term in _or_leaves(node, []):
        if not _is_leaf(term) or term[1] not in _OPPOSITE:
            continue
        field, op, value = term
        if (field, _OPPOSITE[op], _frozen(value)) in seen:
            return True
        seen.add((field, op, _frozen(value)))
    return False


def _lets_all_through(node):
    op, children = node[0], node[1]
    if op == 'leaf':
        return _leaf_lets_all_through(children)
    if op == '&':
        return all(_lets_all_through(c) for c in children)
    if op == '|':
        return (
            any(_lets_all_through(c) for c in children)
            or _holds_both_sides(node)
        )
    if op == '!':
        child = children[0]
        return child[0] == 'leaf' and tuple(child[1]) == (0, '=', 1)
    return False


def _leaf_lets_all_through(term):
    if not _is_leaf(term):
        return False
    field, op, value = term
    if (field, op, value) == (1, '=', 1):
        return True
    if not isinstance(field, str):
        return False
    if op == 'any' and value is not None:
        return _lets_all_through(_tree(value))
    return field.split('.', 1)[0] in _COMPANY_FIELDS


def domain_hides_rows(domain):
    """True when this filter may leave out rows of the user's companies."""
    return not _lets_all_through(_tree(domain))


def user_filter(env, model):
    """The read filter Odoo applies to this user on ``model``."""
    records = env[model]
    if hasattr(type(records), '_access_domain'):
        return records._access_domain('read')
    return env['ir.rule']._compute_domain(model, 'read')


def hides_rows(env, model):
    if env.su or model not in env:
        return False
    try:
        return domain_hides_rows(user_filter(env, model))
    except Exception:
        return False


def partial_models(env, models):
    return sorted(m for m in set(models) if hides_rows(env, m))
