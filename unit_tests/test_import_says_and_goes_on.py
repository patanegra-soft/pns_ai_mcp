# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""An import warns about what it cannot take and takes the rest."""
import ast
from contextlib import contextmanager
from pathlib import Path

_COMMON = Path(__file__).resolve().parents[1] / 'common'
_BACKUP = (_COMMON / 'utils' / 'config_backup.py').read_text(encoding='utf-8')


def _functions(*names):
    """These functions of config_backup, alone (no Odoo)."""
    tree = ast.parse(_BACKUP)
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    import copy
    import logging
    scope = {
        '_': lambda text: text, 'copy': copy, 'contextmanager': contextmanager,
        '_logger': logging.getLogger('test'),
    }
    exec(compile(ast.Module(body=body, type_ignores=[]), 'config_backup', 'exec'), scope)
    return scope


class _Cursor:
    def __init__(self):
        self.undone = 0

    @contextmanager
    def savepoint(self):
        try:
            yield
        except Exception:
            self.undone += 1
            raise


class _Env:
    def __init__(self):
        self.cr = _Cursor()


def _report():
    return {'sections': {}, 'warnings': [], 'errors': []}


def test_a_row_that_fails_is_said_undone_and_not_counted():
    fn = _functions('_own_row', '_section', '_mark')
    env, report, sec = _Env(), _report(), fn['_section']()
    for name in ('one', 'bad', 'two'):
        with fn['_own_row'](env, report, sec, 'context %s' % name):
            fn['_mark'](sec, 'created', name)
            if name == 'bad':
                raise ValueError('out of range')
    assert sec['created_names'] == ['one', 'two']
    assert sec['created'] == len(sec['created_names'])
    assert report['errors'] == ['context bad: out of range']
    assert env.cr.undone == 1


def test_what_is_not_a_record_is_said_and_the_rest_goes_in():
    rows, report = _functions('_rows')['_rows'], _report()
    good = {'code': 'a'}
    assert rows({'skills': [good, 'junk', None]}, 'skills', report) == [good]
    assert rows({'skills': 'junk'}, 'skills', report) == []
    assert rows({}, 'agents', report) == []
    assert report['warnings'] == ["Section 'skills': what is not a record was skipped."]


def test_every_write_of_an_import_has_its_own_savepoint():
    """A database error without one stops every row that comes after."""
    bare = []
    files = [
        path for path in sorted((_COMMON / 'wizard').glob('import_*_wizard.py'))
    ] + [_COMMON / 'utils' / 'config_backup.py']
    assert files
    for path in files:
        tree = ast.parse(path.read_text(encoding='utf-8'))
        safe = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.With) and any(
                isinstance(call, ast.Call)
                and (getattr(call.func, 'attr', '') or getattr(call.func, 'id', ''))
                in ('savepoint', '_own_row')
                for call in (item.context_expr for item in node.items)
            ):
                safe |= {id(child) for child in ast.walk(node)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and id(node) not in safe and getattr(
                node.func, 'attr', '',
            ) in ('create', 'write', 'unlink'):
                bare.append('%s:%s' % (path.name, node.lineno))
    assert bare == []
