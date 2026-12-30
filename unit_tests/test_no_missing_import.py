# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A name the code uses and nobody defines or imports breaks at the first call."""
from __future__ import annotations

import builtins
import symtable
from pathlib import Path

_COMMON = Path(__file__).resolve().parents[1] / 'common'
_KNOWN = set(dir(builtins))


def _of_python(name):
    """``__file__`` and those each Python adds (3.14: ``__conditional_annotations__``)."""
    return name.startswith('__') and name.endswith('__')


def _missing(source, name):
    top = symtable.symtable(source, name, 'exec')
    tables, used, defined = [top], {}, set()
    while tables:
        table = tables.pop()
        tables.extend(table.get_children())
        for symbol in table.get_symbols():
            at_top = table is top
            if (at_top or symbol.is_declared_global()) and (
                symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace()
            ):
                defined.add(symbol.get_name())
            if symbol.is_referenced() and (at_top or symbol.is_global()):
                used.setdefault(symbol.get_name(), table.get_lineno())
    return {
        n: line for n, line in used.items()
        if n not in defined and n not in _KNOWN and not _of_python(n)
    }


def test_the_check_sees_a_missing_import():
    source = 'from x import here\ndef f():\n    here()\n    gone()\n    __made_by_python__\n'
    assert list(_missing(source, 'x')) == ['gone']


def test_every_name_the_module_uses_exists():
    found = []
    for path in sorted(_COMMON.rglob('*.py')):
        where = path.relative_to(_COMMON).as_posix()
        # Skills run in the sandbox, which gives them their names.
        if where.startswith('ai/'):
            continue
        source = path.read_text(encoding='utf-8')
        if 'import *' in source:
            continue
        found += ['%s: %s (from line %s)' % (where, n, line)
                  for n, line in _missing(source, where).items()]
    assert not found, '\n'.join(found)
