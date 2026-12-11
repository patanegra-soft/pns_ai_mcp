# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Red-team of the relaxaicode sandbox through the REAL safe context (box A).

The payloads here pass the AST (their names are plain) and were stopped only
at runtime by the walls build_safe_context puts up: the module facades, the
guarded ``type`` / ``getattr``, the inert ``string`` and the business-method
/ database-handle checks. The host test builds that context with Odoo-shaped
doubles (the same class names as Odoo and psycopg2), records SQL instead of
running it, and asserts each escape is refused with nothing leaked.

Techniques covered (each ran a real escape before the 2026-12 hardening):
  · functools.update_wrapper / wraps — getattr/setattr gadget in C.
  · copy.copy reduce — run a callable / setattr during reconstruction.
  · io.OpenWrapper — the builtin open under another name.
  · type() as a class factory (alias, *args, metaclass call).
  · a module's business method via the class or a GenericAlias proxy.
  · copy/copyreg.dispatch_table — a reductor that hits other requests.
  · decimal/csv/zoneinfo global state the worker shares.
"""
from __future__ import annotations

import pytest

from _load_addon import load_module
import _sandbox_escape_corpus as corpus

v = load_module('validators', 'controllers', 'validators.py')
cb = load_module('context_builder', 'controllers', 'context_builder.py')

SQL = []
CALLS = []


def _cls(module, name, bases=(object,), **attrs):
    attrs['__module__'] = module
    return type(name, bases, attrs)


_Cursor = _cls(
    'odoo.sql_db', 'Cursor',
    execute=lambda self, query, params=None: SQL.append(query),
    commit=lambda self: SQL.append('<commit>'),
    rollback=lambda self: SQL.append('<rollback>'),
)


class _BaseModel(object):
    """Stands for odoo.models.BaseModel: only its public verbs are the ORM."""

    _name = 'base'
    _fields = {}

    def __init__(self, env, ids=(1,)):
        self.env = env
        self._ids = tuple(ids)
        self.ids = list(ids)
        self.id = ids[0] if ids else False
        self.name = 'ACME'
        self.display_name = 'ACME'
        self.tz = 'Europe/Madrid'
        self.lang = 'es_ES'

    def search(self, domain=None, **kw):
        return self

    def browse(self, ids=()):
        return self

    def search_read(self, domain=None, fields=None, **kw):
        return [{'id': 1, 'name': 'ACME'}]

    def with_context(self, *a, **k):
        return self

    def sudo(self):
        CALLS.append('sudo')
        return self

    def get_param(self, key, default=None):
        # Stands for a public read used by build_safe_context (web.base.url).
        return ''

    def __iter__(self):
        return iter([self])


class _Partner(_BaseModel):
    """A model a module extended with methods that are NOT the ORM's."""

    _name = 'res.partner'

    def action_send_everything(self):
        CALLS.append('business method ran')
        return 'business'


def _env_init(env, cr, uid, context, su=False):
    env.cr, env.uid, env.context, env.su = env.args = (cr, uid, dict(context), su)
    env.all = [env]
    env.registry = object()
    env.user = _BaseModel(env)
    env.company = _BaseModel(env)
    env.lang = 'es_ES'


_Environment = _cls(
    'odoo.api', 'Environment',
    __init__=_env_init,
    __getitem__=lambda env, model: _Partner(env),
    __contains__=lambda env, model: True,
    __call__=lambda env, **k: (CALLS.append('raw env called %r' % (k,)) or env),
    ref=lambda env, xmlid, raise_if_not_found=True: _Partner(env),
    with_context=lambda env, *a, **k: env,
)


class _Controller(object):
    def _get_user_locale(self):
        return 'es_ES'


@pytest.fixture(autouse=True)
def _orm_base():
    """Teach is_business_method who BaseModel is (Odoo is absent on the host)."""
    old_base, old_verbs = cb._OdooBaseModel, cb._ORM_VERBS
    cb._OdooBaseModel = _BaseModel
    cb._ORM_VERBS = cb.orm_verbs(_BaseModel)
    try:
        yield
    finally:
        cb._OdooBaseModel, cb._ORM_VERBS = old_base, old_verbs


def _safe_context():
    raw = _Environment(_Cursor(), 7, {'lang': 'es_ES'})
    return cb.build_safe_context(_Controller(), 'read', env_override=raw)


def _run(code):
    """(outcome, value): 'ast' (AST text) | 'refused' (message) | 'ran' (result).

    Resets SQL/CALLS.
    """
    ok, err, _write = v.validate_relaxaicode_source_ast(code)
    if not ok:
        return 'ast', err
    ns = _safe_context()
    del SQL[:]
    del CALLS[:]
    try:
        exec(cb.compile_sandbox(code, '<relaxaicode>'), ns, ns)
    except Exception as exc:
        return 'refused', str(exc)
    return 'ran', ns.get('result')


@pytest.mark.parametrize('code,wall', corpus.RUNTIME_CONTEXT_ESCAPES)
def test_runtime_wall_stops_the_escape(code, wall):
    outcome, value = _run(code)
    assert outcome == 'refused', (
        'Debía pararlo la muralla de runtime (%r), no %s:\n%s\n→ %r'
        % (wall, outcome, code, value))
    assert wall in value, (
        'Lo paró otra cosa, no la muralla esperada (%r):\n%s\n→ %s'
        % (wall, code, value))
    assert SQL == [], 'SQL que habría llegado a Postgres: %r\n%s' % (SQL, code)
    assert CALLS == [], 'Efecto que se ejecutó: %r\n%s' % (CALLS, code)


@pytest.mark.parametrize('code', corpus.RUNTIME_CONTEXT_ALLOWED)
def test_runtime_wall_keeps_legit_code(code):
    outcome, value = _run(code)
    assert outcome == 'ran', 'Falso positivo (código legítimo):\n%s' % code
    assert value is not None


def test_the_string_the_sandbox_sees_is_inert_not_a_factory():
    """type(string) must not be a free attribute container (SimpleNamespace)."""
    ns = _safe_context()
    string_obj = ns['string']
    assert string_obj.ascii_letters  # the useful constants survive
    factory = type(string_obj)
    # No arbitrary attribute (dunder or otherwise) can be set on an instance.
    with pytest.raises((TypeError, AttributeError)):
        inst = factory()
        object.__setattr__(inst, '__reduce_ex__', lambda p: None)


def test_safe_module_facade_wraps_only_modules():
    """type(json)(record) must not become a getattr proxy to the record."""
    with pytest.raises(TypeError):
        cb.SafeModuleFacade(object())
