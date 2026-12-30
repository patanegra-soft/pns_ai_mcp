# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The foldable help of roles and providers: same in every stack, all translated."""
from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

import pytest

_STACKS = sorted((Path(__file__).resolve().parents[1] / 'stacks').glob('owl*'))


def _sentences(stack, view):
    tree = ElementTree.parse(str(stack / 'pns_ai_mcp' / 'views' / view))
    (box,) = tree.iter('details')
    assert box[0].tag == 'summary'
    return [' '.join(el.text.split()) for el in box.iter() if (el.text or '').strip()]


def _spanish(stack):
    raw = (stack / 'pns_ai_mcp' / 'i18n' / 'es.po').read_text(encoding='utf-8')
    return raw.replace('"\n"', '')


@pytest.mark.parametrize('view', ['ai_provider_role_views.xml', 'ai_provider_views.xml'])
def test_every_sentence_is_translated_in_every_stack(view):
    seen = {tuple(_sentences(stack, view)) for stack in _STACKS}
    assert len(seen) == 1
    for stack in _STACKS:
        catalogue = _spanish(stack)
        for text in seen.copy().pop():
            row = catalogue.split('msgid "%s"\nmsgstr "' % text, 1)
            assert len(row) == 2, text
            assert not row[1].startswith('"'), text
