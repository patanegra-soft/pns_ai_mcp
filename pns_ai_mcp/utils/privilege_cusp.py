# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Maximum-privilege roles (PAAP I7): an AI plan neither gives nor takes them.

Whoever holds one of the roots can change every access right in Odoo. A group
that implies a root carries it, so it is part of the cusp too. Nothing here
depends on who approves: an AI Administrator confirming the plan is still
refused.
"""
from __future__ import annotations

CUSP_ROOTS = ('base.group_system', 'base.group_erp_manager')

# Odoo writes the user's groups through these too (Odoo 14 form fields).
_REIFIED_GROUP_PREFIXES = ('in_group_', 'sel_groups_')


def _as_id(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value)
    return None


def ids_in(value):
    """Record ids a many2many value names: bare ids, or Odoo commands.

    ``(1|2|3|4, id, …)`` name one id, ``(6, 0, ids)`` a list, ``(0, 0, vals)``
    and ``(5,)`` none. The command code itself is never an id.
    """
    found = set()
    one = _as_id(value)
    if one is not None:
        found.add(one)
        return found
    if not isinstance(value, (list, tuple)):
        return found
    for item in value:
        one = _as_id(item)
        if one is not None:
            found.add(one)
            continue
        if not isinstance(item, (list, tuple)) or not item:
            continue
        code = _as_id(item[0])
        if code in (1, 2, 3, 4) and len(item) > 1:
            rid = _as_id(item[1])
            if rid is not None:
                found.add(rid)
        elif code == 6 and len(item) > 2:
            found |= ids_in(list(item[2] or []))
    return found


def ids_after(held, value):
    """The ids a relational field holds after *value* is written over *held*."""
    held = set(held)
    one = _as_id(value)
    if one is not None:
        return {one}
    if value is False or value is None:
        return set()
    if not isinstance(value, (list, tuple)):
        return held
    for item in value:
        one = _as_id(item)
        if one is not None:
            held.add(one)
            continue
        if not isinstance(item, (list, tuple)) or not item:
            continue
        code = _as_id(item[0])
        rid = _as_id(item[1]) if len(item) > 1 else None
        if code == 4 and rid is not None:
            held.add(rid)
        elif code in (2, 3) and rid is not None:
            held.discard(rid)
        elif code == 5:
            held = set()
        elif code == 6 and len(item) > 2:
            held = ids_in(list(item[2] or []))
    return held


def writes_user_groups(model_fields, values):
    """Field names in *values* that change which groups a user has."""
    hit = []
    for name in values or {}:
        if str(name).startswith(_REIFIED_GROUP_PREFIXES):
            hit.append(name)
            continue
        field = model_fields.get(name)
        if field is not None and getattr(field, 'comodel_name', None) == 'res.groups':
            hit.append(name)
    return hit


def cusp_groups(env):
    """The root groups plus every group that implies one of them."""
    Groups = env['res.groups'].sudo()
    roots = Groups.browse()
    for xmlid in CUSP_ROOTS:
        group = env.ref(xmlid, raise_if_not_found=False)
        if group is not None and group._name == 'res.groups':
            roots |= group
    if not roots:
        return roots
    implied = 'all_implied_ids' if 'all_implied_ids' in Groups._fields else 'trans_implied_ids'
    cusp = roots
    for group in Groups.with_context(active_test=False).search([]):
        if group[implied] & roots:
            cusp |= group
    return cusp


def cusp_holders(env):
    """(user, group) pairs of the maximum-privilege roles, as stored now.

    A plan compares them before and after it runs. A role, a role line or an
    automation may hand a group to a user without naming it.
    """
    from odoo.addons.pns_base.utils.compat import USER_GROUPS_FIELD
    cusp = cusp_groups(env)
    if not cusp:
        return set()
    if hasattr(env, 'flush_all'):
        env.flush_all()
    else:
        env['base'].flush()
    Users = env['res.users'].sudo().with_context(active_test=False)
    pairs = set()
    for user in Users.search([(USER_GROUPS_FIELD, 'in', cusp.ids)]):
        for group in user[USER_GROUPS_FIELD] & cusp:
            pairs.add((user.id, group.id))
    return pairs


def _targets(env, model, step):
    Model = env[model].sudo().with_context(active_test=False)
    if step.get('ids') is not None:
        return Model.browse(sorted(ids_in(step.get('ids'))))
    if step.get('id') is not None:
        return Model.browse(sorted(ids_in(step.get('id'))))
    if step.get('domain') is not None:
        return Model.search(step.get('domain'))
    return Model.browse()


def crud_cusp_error(env, model, op, step, records=None):
    """LLM-facing reason a CRUD step touches the cusp, or ``None``.

    Any model counts: a field that points at res.groups (a role, a profile)
    may hand its groups to users later.
    """
    if env is None or model not in env:
        return None
    values = step.get('overrides') if op == 'copy' else step.get('values')
    values = values if isinstance(values, dict) else {}
    if model == 'res.users':
        touched = writes_user_groups(env['res.users']._fields, values)
        if touched and op in ('create', 'write', 'copy'):
            return (
                "A user's groups are not changed through %s on res.users "
                "(%s). Use op=action with user.add_group / user.remove_group; "
                "maximum-privilege roles (Settings, Access Rights) stay out of "
                "reach of a plan." % (op, ', '.join(sorted(touched)))
            )
        return None
    fields = env[model]._fields
    held = [
        name for name, field in fields.items()
        if getattr(field, 'comodel_name', None) == 'res.groups'
        and getattr(field, 'store', False)
    ]
    # A write replaces or clears the field without naming the group; an
    # unlink takes every group the record held.
    changed = held if op == 'unlink' else [name for name in held if name in values]
    if model != 'res.groups' and not changed:
        return None
    cusp = cusp_groups(env)
    if not cusp:
        return None
    targets = None
    if op in ('write', 'unlink', 'copy'):
        targets = records if records is not None else _targets(env, model, step)
    if model == 'res.groups' and targets is not None:
        hit = targets & cusp
        if hit:
            return (
                "%s is a maximum-privilege role; a plan cannot %s it. "
                "It is changed by hand in Settings → Users & Companies → Groups."
                % (', '.join(hit.mapped('display_name')), op)
            )
    cusp_ids = set(cusp.ids)
    for name in changed:
        if targets is None or op == 'copy':
            moved = ids_in(values.get(name)) & cusp_ids
        else:
            moved = set()
            for rec in targets.sudo():
                before = set(rec.mapped(name).ids) & cusp_ids
                after = set() if op == 'unlink' else ids_after(
                    rec.mapped(name).ids, values.get(name),
                ) & cusp_ids
                moved |= before ^ after
        if moved:
            return (
                "%s.%s would give or take a maximum-privilege role "
                "(Settings, Access Rights); a plan cannot do that. It is "
                "changed by hand." % (model, name)
            )
    return None
