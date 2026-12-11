# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The Odoo tests run on every series, 14 to 20.

Odoo 15-19 override ``assertRaises`` with ``issubclass(exception, AccessError)``,
which takes one class: a tuple of exceptions raises TypeError there and the test
errors on those series only. Catch ``Exception`` and check the kind afterwards.
"""
import re
from pathlib import Path

_TESTS = Path(__file__).resolve().parents[1] / 'common' / 'tests'


def test_no_assert_raises_with_a_tuple():
    found = []
    for path in sorted(_TESTS.glob('*.py')):
        for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if re.search(r'assertRaises\(\s*\(', line):
                found.append('%s:%d %s' % (path.name, n, line.strip()))
    assert not found, '\n'.join(found)
