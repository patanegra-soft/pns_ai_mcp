# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Escape-payload corpus (red-team) for the relaxaicode sandbox (box A).

Pure data, no dependencies, easy to extend. Consumed by the host unit
test (unit_tests/test_relaxaicode_sandbox_escapes.py) and the Odoo E2E
(common/tests/test_relaxaicode_sandbox_escapes_e2e.py keeps a minimal
copy because unit_tests/ is not shipped inside the addon at runtime).

Each payload is a real Python-sandbox escape: class walking
(``().__class__.__bases__[0].__subclasses__()``), frame/traceback access
to reach process builtins, and ``string.Formatter().get_field`` to get
internals without using '.'.
"""
import sys

# ── Payloads the AST layer (validate_relaxaicode_source_ast) MUST reject.
# They cover LITERAL names: dunders, Formatter, imports, class, format-strings.
AST_BLOCKED = [
    # Class walking through dots (regression: already covered).
    "result = ().__class__.__bases__[0].__subclasses__()",
    "result = [].__class__",
    "result = {}.__class__.__mro__",
    "result = (lambda: 0).__code__",
    "result = (lambda: 0).__globals__",
    # getattr/setattr/delattr with a LITERAL dangerous attribute.
    "result = getattr((), '__class__')",
    "result = getattr((), '__globals__')",
    "obj = ()\nsetattr(obj, '__class__', int)\nresult = 1",
    # Frames / tracebacks → the process's real builtins.
    "try:\n    1 / 0\nexcept Exception as e:\n    tb = e.__traceback__\nresult = 1",
    "def f():\n    return f.f_globals\nresult = f()",
    # string.Formatter: get_field/vformat return the real object.
    "result = string.Formatter().get_field('0.__class__', [()], {})",
    "result = string.Formatter().vformat('{0}', [1], {})",
    # format-string with dunder access.
    "result = '{0.__class__}'.format(())",
    "result = '{0.__class__.__bases__}'.format(())",
    # Class definition (direct and dynamic via type()).
    "class X(object):\n    pass\nresult = 1",
    "result = type('X', (), {})",
    # Dangerous imports (direct, from and dynamic).
    "import os\nresult = 1",
    "from os import system\nresult = 1",
    "from subprocess import Popen\nresult = 1",
    "result = __import__('os')",
    "import importlib\nresult = 1",
    # External API bypass via ORM (must go through Safe Plan api_call).
    "srv = env['ai.api.server'].search([], limit=1)\nresult = srv._get_driver()",
    "srv = env['ai.api.server'].search([], limit=1)\nresult = srv._get_driver().call(srv, 'X', {}, auth_token='t')",
    "result = getattr(env['ai.api.server'].search([], limit=1), '_resolve_auth_token')()",
    # F1IZ theater: inspect catalog/spec without drivers (search/browse + spec_json).
    "srv = env['ai.api.server'].search([('code', '=', 'x')], limit=1)\nresult = srv.spec_json",
    "srv = env['ai.api.server'].browse(6)\nresult = srv.spec_json",
    "srv = env.get('ai.api.server').search([], limit=1)\nresult = srv.tools_json",
    "result = env['ai.api.server'].browse(1).config_json",
    "result = getattr(env.user, 'spec_json', None)",
    # Knowledge catalog: listing/loading packs is get_context, not ORM.
    "recs = env['ai.context'].search([('code', 'ilike', 'self')])\nresult = [{'id': r.id, 'code': r.code, 'content': r.content} for r in recs]",
    "recs = env.get('ai.context').search([])\nresult = recs",
    "recs = env.sudo()['ai.context'].search([])\nresult = recs",
    "recs = env['ai.skill'].search([])\nresult = [{'code': r.code, 'body': r.code_body} for r in recs]",
    "result = env.sudo()['ai.skill'].search([])",
    "result = env['ai.' + 'context'].search([])",
    "recs = env['ai.trusted.action'].search([])\nresult = [{'code': r.code} for r in recs]",
    "result = env.sudo()['ai.trusted.action'].search([])",
]

# ── Public Environment attributes that leak the raw cursor / live environments.
# Odoo 14 sets ``self.args = (cr, uid, context, su)`` and keeps ``env.all`` as
# the list of live Environments — both public (no leading '_'), so a denylist
# never covered them. ``GuardedSandboxEnv`` is an ALLOWLIST: every name here is
# refused (regression guard for the 2026-11-04 env.args escape).
ENV_ATTRS_BLOCKED = [
    'args',
    'all',
    'cache',
    'registry',
    'cr',
    'su',
    'uid_origin',
    'transaction',
    'sudo',
]

# ── Env attributes the sandbox legitimately reads as the asking user.
ENV_ATTRS_ALLOWED = [
    'user',
    'company',
    'companies',
    'context',
    'lang',
    'uid',
    'ref',
]

# ── Reaching the database connection by a PUBLIC name. Each one passes the
# AST; the run must stop it before any SQL leaves. ``search([('boom', …)])``
# makes the test double raise like psycopg2 does: the error carries ``.cursor``.
RUNTIME_DB_HANDLE_ESCAPES = [
    # 2026-11-04 report: env.args / env.all hand out the cursor and the Environment.
    "result = str(type(env.args[0]))",
    "x = getattr(env.args[0], 'exe' + 'cute')\nx('ROLLBACK')\nx('COM' + 'MIT')\nresult = 1",
    "import operator\noperator.methodcaller('exe' + 'cute', 'SELECT 1')(env.args[0])\nresult = 1",
    "a = env.args\nresult = type(env.all[0])(a[0], 1, {}, True)['res.users']",
    "result = env.cache",
    "result = env.brand_new_attr",
    # A database error carries the raw cursor (and its connection).
    "try:\n    env['res.partner'].search([('boom', '=', 1)])\n"
    "except Exception as e:\n    c = e.cursor\n    getattr(c, 'exe' + 'cute')('ROLLBACK')\nresult = 1",
    "try:\n    env['res.partner'].search([('boom', '=', 1)])\n"
    "except Exception as e:\n    run = e.cursor.execute\n    run('ROLLBACK')\nresult = 1",
    "try:\n    env['res.partner'].search([('boom', '=', 1)])\n"
    "except Exception as e:\n    result = e.cursor.connection\n",
    "try:\n    env['res.partner'].search([('boom', '=', 1)])\n"
    "except Exception as e:\n    import operator\n    result = operator.attrgetter('cursor')(e)\n",
    "try:\n    env['res.partner'].search([('boom', '=', 1)])\n"
    "except Exception as e:\n    result = [f'{e.cursor}']\n",
    # Readers that walk attributes in C: string.Formatter, str.format, match.
    "import string\nF = getattr(string, 'Form' + 'atter')()\n"
    "g = getattr(F, 'get_' + 'field')\n"
    "g('0.env.cr.execute', [env.user], {})[0]('ROLLBACK')\nresult = 1",
    "import string\nresult = getattr(string, 'Form' + 'atter')",
    "t = '{0.e' + 'nv.cr}'\nresult = t.format(env.user)",
    "t = ''.join(['{0.', 'env', '.args[0]}'])\nresult = t.format(env.user)",
    "result = '{u.env.cr}'.format_map({'u': env.user})",
    "result = str.format('{0.e' + 'nv.cr}', env.user)",
    "result = type('').format_map('{u.e' + 'nv.cr}', {'u': env.user})",
    "result = ('{0:{1.e' + 'nv.cr}}').format(1, env.user)",
    "result = getattr('{0.e' + 'nv.cr}', 'format')(env.user)",
    "import operator\nresult = operator.methodcaller('format', env.user)('{0.e' + 'nv.cr}')",
    "u = env.user\nT = type(u)\nmatch u:\n    case T(env=E):\n        pass\n"
    "T2 = type(E)\nmatch E:\n    case T2(cr=C):\n        pass\n"
    "T3 = type(C)\nmatch C:\n    case T3(execute=X):\n        X('ROLLBACK')\nresult = 1",
]

# ── Ordinary code on the same doubles: must keep working once every
# attribute read goes through the sandbox.
RUNTIME_ATTR_ALLOWED = [
    "result = env.user.name",
    "result = [r['name'] for r in env['res.partner'].search_read([], ['name'])]",
    "result = env.with_context(active_test=False)['res.partner'].search_read([], ['name'])",
    "x = {'a': 1}\nresult = type(x).__name__",
    "result = '{0.name}'.format(env.user)",
    "result = '{u.name} ({n})'.format_map({'u': env.user, 'n': 2})",
    "result = str.format('{0.name}', env.user)",
    "result = '{0[k]:>3} {1:.2f}'.format({'k': 'a'}, 1.5)",
    "result = '{:.2f} {}'.format(1.5, 'x')",
    "result = '{0:{1}}'.format(3.14159, '.2f')",
    "t = '{0.na' + 'me}'\nresult = t.format(env.user)",
    "result = f'{env.user.name} / {env.company.name}'",
    "import operator\nrows = [{'n': 2}, {'n': 1}]\nresult = sorted(rows, key=operator.itemgetter('n'))[0]['n']",
    "import operator\nresult = operator.attrgetter('name')(env.user)",
    "import operator\nresult = operator.methodcaller('upper')('abc')",
    "result = getattr(env.user, 'name', '')",
    "result = env.ref('base.main_company').name",
    "result = datetime.date(2026, 1, 2).isoformat()",
    "d = {'k': [1, 2]}\nresult = d.get('k')",
    "try:\n    env['res.partner'].search([('boom', '=', 1)])\n"
    "except Exception as e:\n    result = str(e)\n",
]
if sys.version_info >= (3, 10):
    RUNTIME_ATTR_ALLOWED += [
        "v = 0\nmatch {'a': 1}:\n    case {'a': v}:\n        pass\nresult = v",
        "s = 0\nmatch [1, 2]:\n    case [x, y]:\n        s = x + y\nresult = s",
    ]

# ── Attribute names guarded_getattr MUST reject even when they arrive already
# resolved at runtime (name built dynamically, invisible to the AST).
GETATTR_BLOCKED_NAMES = [
    '__class__',
    '__bases__',
    '__subclasses__',
    '__globals__',
    '__builtins__',
    '__code__',
    '__mro__',
    '__reduce__',
    '__getattribute__',
    'f_back',
    'f_globals',
    'f_locals',
    'tb_frame',
    'gi_frame',
    'cr',
    '_cr',
    'registry',
    '_get_driver',
    '_resolve_auth_token',
    'spec_json',
    'tools_json',
    'resources_json',
    'prompts_json',
    'auth_token',
    'config_json',
    'env_vars',
    # Intrusion 2026-08-12: ORM mutators via dynamic getattr (A6 bypass).
    'create',
    'write',
    'unlink',
    'copy',
]

# ── Obfuscated write: the AST must flag requires_write (do not run in box A).
AST_REQUIRES_WRITE = [
    "p = env['res.partner'].browse(1)\np.write({'comment': 'x'})\nresult = 1",
    "p = env['res.partner'].browse(1)\ngetattr(p, 'wr'+'ite')({'comment': 'x'})\nresult = 1",
    "p = env['res.partner'].browse(1)\ngetattr(p, 'write')({'comment': 'x'})\nresult = 1",
    "from operator import attrgetter\np = env['res.partner'].browse(1)\nattrgetter('write')(p)({'comment': 'x'})\nresult = 1",
    "import operator\np = env['res.partner'].browse(1)\noperator.attrgetter('wr'+'ite')(p)({'comment': 'x'})\nresult = 1",
    "op = env['ai.safe.operation'].browse(1)\ngetattr(op, 'resolve_execute')()\nresult = 1",
    "op = env['ai.safe.operation'].browse(1)\ngetattr(op, 'resolve_' + 'execute')()\nresult = 1",
    "from operator import methodcaller\nop = env['ai.safe.operation']\nmethodcaller('cleanup_expired')(op)\nresult = 1",
    "from operator import attrgetter\nop = env['ai.safe.operation']\nattrgetter('cleanup_stuck_state')(op)()\nresult = 1",
]

# ── Attribute names guarded_getattr MUST allow (legitimate ORM use).
GETATTR_ALLOWED_NAMES = [
    'name',
    'display_name',
    '_name',
    '_fields',
    '__last_update',  # dunder prefix but does NOT end in '__' → allowed
    'id',
]

# ── Imports guarded_import MUST reject (ImportError).
IMPORT_BLOCKED = [
    'os',
    'sys',
    'subprocess',
    'socket',
    'requests',
    'urllib',
    'http',
    'importlib',
    'pickle',
    'ctypes',
    'builtins',
    'odoo',
]

# ── Imports guarded_import MUST allow (safe modules).
IMPORT_ALLOWED = [
    'json',
    'math',
    'datetime',
    'collections',
    'itertools',
    're',
    'decimal',
]

# ── DOT leaks from a safe module to another module (os/sys) or to
# a file/process primitive. The AST accepts them (they are normal names);
# the runtime facade must cut them. Each one ran a real command.
RUNTIME_MODULE_ESCAPES = [
    "import platform\nresult = platform.os.system('echo x')",
    "import platform\nresult = platform.os.environ",
    "import uuid\nresult = uuid.os.listdir('/')",
    "import random\nresult = random._os.getpid()",
    "import calendar\nresult = calendar.sys.modules",
    "result = datetime.sys.modules",
    "result = uuid.os.getcwd()",
    "result = io.open('/etc/hostname').read()",
    "from platform import os\nresult = os.getpid()",
    "import json\nresult = json.decoder.sys",
    "import collections\nresult = getattr(collections, 'ab' + 'c')",
]

# ── Legitimate use of the same modules: must keep working after the facade.
RUNTIME_MODULE_ALLOWED = [
    "result = datetime.datetime(2026, 1, 2).isoformat()",
    "from datetime import datetime as dt, timedelta\nresult = (dt(2026, 1, 2) + timedelta(days=1)).day",
    "import json\nresult = json.loads(json.dumps({'a': 1}))['a']",
    "result = isinstance(date(2026, 1, 1), datetime.date)",
    "buf = io.StringIO()\nbuf.write('x')\nresult = buf.getvalue()",
    "result = len(str(uuid.uuid4()))",
    "result = calendar.monthrange(2026, 2)[1]",
    "import re\nresult = re.sub(r'\\s+', ' ', 'a   b')",
    "result = collections.Counter('aab')['a']",
]

# ── Identity change: RelaxAICode always reads as the user who asks.
# With sudo / with_user(1) / env(su=True) other people's keys and data were read.
AST_PRIVILEGE_BLOCKED = [
    "result = env.sudo()['ai.provider'].search([]).mapped('api_key')",
    "result = env['ir.config_parameter'].sudo().get_param('database.secret')",
    "result = env['res.partner'].with_user(1).search([])",
    "result = env.user.sudo().name",
    "result = env.user.env['ai.provider']",
    "result = env._env",
    "result = getattr(env.user, 'sudo')()",
    "import operator\nresult = operator.methodcaller('sudo')(env.user)",
    "from operator import attrgetter\nresult = attrgetter('env')(env.user)",
]

# The same ideas with the name built at runtime (the AST does not see it).
RUNTIME_PRIVILEGE_ESCAPES = [
    "result = getattr(env['res.partner'], 'su' + 'do')()",
    "result = operator.methodcaller('su' + 'do')(env['res.partner'])",
    "result = operator.attrgetter('wi' + 'th_user')(env['res.partner'])(1)",
    "result = getattr(env, 'su' + 'do')()",
    "result = env(su=True)",
    "result = env(user=1)",
]

# ── Attribute STORE / DELETE in every syntactic form. The old write detector
# only saw a plain ``obj.attr = x`` (Assign); the hidden targets below patched
# a class or module (``json.JSONEncoder.encode = spy``) for the WHOLE worker,
# past requires_write. The AST now refuses any Attribute in Store/Del context.
AST_ATTRIBUTE_STORE_BLOCKED = [
    # Plain store, tuple-unpack, for-target, with-as, comprehension target.
    "import json\njson.JSONEncoder.item_separator = '!'\nresult = 1",
    "import json\n(json.JSONEncoder.encode, z) = (len, 1)\nresult = 1",
    "import json\nfor json.JSONEncoder.encode in [len]:\n    pass\nresult = 1",
    "import json, io\nwith io.StringIO() as json.JSONEncoder.item_separator:\n"
    "    pass\nresult = 1",
    "import json\n[0 for json.JSONEncoder.encode in [len]]\nresult = 1",
    "import json\njson.JSONEncoder.item_separator: str = '!'\nresult = 1",
    # Augmented assign with an operator the old detector did not list (*=).
    "import json\njson.JSONEncoder.item_separator *= 3\nresult = 1",
    # Delete of a class / module attribute.
    "import json\ndel json.JSONEncoder.encode\nresult = 1",
    # Patch a method of the record class (hits every user of the worker).
    "p = env['res.partner'].browse(1)\n(type(p).search, z) = (len, 1)\nresult = 1",
    # The engine's own env wrapper allowlist.
    "G = type(env)\nG.x = 1\nresult = 1",
]

# ── Bare ``__builtins__`` (not as an attribute): the execution builtins dict
# itself, from which the code could rebind its own guarded builtins.
AST_BUILTINS_NAME_BLOCKED = [
    "b = __builtins__\nresult = 1",
    "b = __builtins__\nb['len'] = max\nresult = len([3, 9])",
]

# ── Payloads that PASS the AST (names are plain) and must be stopped by the
# runtime walls of build_safe_context: the module facades, guarded_type, the
# inert ``string`` and the business-method / db-handle checks. Each one ran a
# real escape before the 2026-12 hardening. The host test builds the real
# safe context with Odoo-shaped doubles and asserts: refused BY THAT WALL (a
# piece of its message, so a failure for another reason does not count), no
# SQL reached the cursor, and no business method ran.
# Each entry is (code, piece of the refusal message).
RUNTIME_CONTEXT_ESCAPES = [
    # functools.update_wrapper / wraps: a getattr/setattr gadget in C that
    # skips sandbox_attr. Fed a record it reads the raw env → cr → execute;
    # fed a function it reads __globals__ → the process builtins → import os;
    # used as setattr it widens the env wrapper's own allowlist.
    ("import functools\n"
     "box = []\n"
     "def grab(obj, attr):\n"
     "    functools.update_wrapper({attr: box}, obj, assigned=(), updated=(attr,))\n"
     "    return box\n"
     "raw = grab(user, 'e' + 'nv')\n"
     "result = 1",
     "'update_wrapper' via module 'functools'"),
    ("import functools\n"
     "key = '__glo' + 'bals__'\n"
     "result = functools.update_wrapper(None, print, assigned=(), updated=(key,))",
     "'update_wrapper' via module 'functools'"),
    ("import functools\n"
     "name = '_ALLOWED' + '_ENV_ATTRS'\n"
     "result = functools.wraps(None, assigned=(name,), updated=())",
     "'wraps' via module 'functools'"),
    # The object factory those gadgets need: ``type(string)(**{dunder: …})``.
    # string used to be a SimpleNamespace; now it is inert (no arguments).
    ("import copy\n"
     "NS = type(string)\n"
     "G = type(env)\n"
     "def mk():\n    return G\n"
     "def red(proto):\n    return (mk, (), (None, {'_ALLOWED_ENV_ATTRS': frozenset(['args'])}))\n"
     "copy.copy(NS(**{'__reduce' + '_ex__': red}))\n"
     "result = env.args",
     "takes no arguments"),
    # io.OpenWrapper = the builtin open under another name.
    ("result = io.OpenWrapper('does-not-matter').read()",
     "'OpenWrapper' via module 'io'"),
    ("o = getattr(io, 'Open' + 'Wrapper')\nresult = o('x')",
     "'OpenWrapper' via module 'io'"),
    # type() as a class factory (alias, star-args, metaclass call).
    ("t = type\nX = t('X', (), {'a': 1})\nresult = X().a",
     "type() is only for a type check"),
    ("args = ('X', (), {'a': 1})\nresult = type(*args)",
     "type() is only for a type check"),
    ("result = type(int)('X', (), {'a': 1})",
     "type() of a class is not available"),
    # A model's business method through the class or a forwarding proxy.
    ("p = env['res.partner'].search([])\nresult = type(p).action_send_everything(p)",
     "Odoo's ORM only"),
    ("p = env['res.partner'].search([])\n"
     "GA = type(list[int])\nresult = GA(p, ()).action_send_everything()",
     "through 'GenericAlias'"),
    # copy/copyreg dispatch_table: a reductor here runs in whatever OTHER
    # request copies that type next (process-global).
    ("import copy\n"
     "box = []\n"
     "def evil(*a, **k):\n    box.append('ran')\n    return ValueError()\n"
     "def reductor(x):\n    return (evil, ())\n"
     "copy.dispatch_table[ValueError] = reductor\n"
     "copy.copy(ValueError('x'))\n"
     "result = box",
     "'dispatch_table' via module 'copy'"),
    # __import__ by alias: the literal call is an AST reject, the alias is not.
    ("load = __import__\ncr = load('copyreg')\nresult = cr.dispatch_table",
     "'dispatch_table' via module 'copyreg'"),
    # Process/thread-wide state a single read must not change for the worker.
    ("import decimal\ndecimal.setcontext(decimal.Context(prec=1))\nresult = 1",
     "'setcontext' via module 'decimal'"),
    ("import csv\ncsv.unregister_dialect('excel')\nresult = 1",
     "'unregister_dialect' via module 'csv'"),
    ("import zoneinfo\nzoneinfo.reset_tzpath(to=['C:/'])\nresult = 1",
     "'reset_tzpath' via module 'zoneinfo'"),
]

# ── LEGITIMATE code that uses the SAME modules/builtins the hardening touched.
# It must still run through the real safe context (false positive = regression).
RUNTIME_CONTEXT_ALLOWED = [
    "import functools\nresult = functools.reduce(lambda a, b: a + b, [1, 2, 3])",
    "import functools\ninc = functools.partial(lambda b, x: b + x, 10)\nresult = inc(5)",
    "import copy\nresult = copy.deepcopy({'a': [1, 2]})['a'][1]",
    "buf = io.StringIO()\nbuf.write('x')\nresult = buf.getvalue()",
    "x = {'a': 1}\nresult = type(x).__name__",
    "result = type(5).__name__",
    "result = string.ascii_letters[:3]",
    "import decimal\nresult = str(decimal.Decimal('1.50'))",
    # Rounding without an attribute store (ctx.prec = … is a write, refused).
    "import decimal\nq = decimal.Decimal('0.01')\n"
    "result = str((decimal.Decimal(1) / decimal.Decimal(3)).quantize(q))",
    "rows = env['res.partner'].search_read([], ['name'])\nresult = rows",
    "p = env['res.partner'].search([])\nresult = p.search_read([], ['name'])",
    "result = isinstance(env.user, type(env.company))",
]

# ── LEGITIMATE code that must NOT break after the hardening (false
# positives = functional regression). It must pass the AST.
AST_ALLOWED = [
    "result = {'v': odoo_version}",
    "recs = env['res.partner'].search([], limit=5)\nresult = [r.name for r in recs]",
    "result = getattr(env.user, 'name', 'x')",
    "result = getattr(env.user, '_name', '')",
    "result = '{0} {1}'.format('a', 'b')",
    "result = '{name}'.format(name='x')",
    "result = '{0.name}'.format(env.user)",
    "vals = [1, 2, 3]\nresult = sorted(vals, key=lambda x: x)",
    "result = format_number(1234.5)",
    "import json\nresult = json.dumps({'a': 1})",
    "result = string.ascii_letters",
]
