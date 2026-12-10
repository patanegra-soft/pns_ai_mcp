# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The Odoo models a piece of code names as ``env['…']``."""

import re

_ENV_MODEL_RE = re.compile(r"""\benv\s*\[\s*['"]([A-Za-z_][\w.]*)['"]\s*\]""")


def models_named(code):
    """Every ``env['x']`` model in the code, in order, once."""
    seen = []
    for name in _ENV_MODEL_RE.findall(code if isinstance(code, str) else ''):
        if name not in seen:
            seen.append(name)
    return seen
