# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""What the row that closes a turn keeps in the spend columns of ``ai.log``.

Each model call keeps its own tokens and cost. The closing row says the total
of the turn in its result; its columns keep only what no other row of the turn
has (a call folded into the turn, see ``docs/llm_usage_metering.md``). So the
columns can be added up, by turn or over the whole list, without counting
anything twice.
"""

TURN_CLOSE = 'orchestration_summary'
# The calls whose spend the closing row receives already added up.
ROUND = 'llm_response'
SPEND = ('prompt_tokens', 'completion_tokens', 'total_tokens', 'cost_usd')
TOTAL_MARK = ' · turn total '

# Below this a difference of cost is rounding (the column keeps 8 decimals).
_DUST = 0.000001


def own_spend(total, rounds):
    """The part of ``total`` that no round of the turn has in its row."""
    out = {}
    for name in SPEND:
        left = (total.get(name) or 0) - (rounds.get(name) or 0)
        out[name] = left if left > (_DUST if name == 'cost_usd' else 0) else 0
    return out


def turn_total(own, rows):
    """Spend of the whole turn: every row of it plus what the close keeps."""
    return {name: (own.get(name) or 0) + (rows.get(name) or 0) for name in SPEND}


def turn_subtotals(rows):
    """``{turn: spend and cost_state}``, given every row of each turn.

    One step without a price makes the whole turn ``unknown``.
    """
    out = {}
    for row in rows:
        sub = out.setdefault(row['turn'], dict.fromkeys(SPEND, 0))
        for name in SPEND:
            sub[name] += row.get(name) or 0
        states = (sub.get('cost_state'), row.get('cost_state'))
        sub['cost_state'] = next((s for s in ('unknown', 'known') if s in states), False)
    return out


def with_total(summary, label):
    """The result of the closing row, ending with the total of the turn."""
    return '%s%s%s' % (summary or '', TOTAL_MARK, label) if label else summary


def free_step(cr, turn, step):
    """``step``, or the next free one when a row of ``turn`` already has it.

    Two calls of one turn can run at once, each in its own process, and both
    count from the same last row. The lock lasts until the row is committed.
    """
    cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', ('ai.log:%s' % turn,))
    cr.execute(
        'SELECT COALESCE(MAX(turn_step), 0), '
        'COALESCE(BOOL_OR(turn_step = %s), FALSE) FROM ai_log WHERE turn = %s',
        (step, turn),
    )
    last, taken = cr.fetchone()
    return last + 1 if taken else step
