# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Expert mode: a chip picks the contexts of a turn; discovery does not choose.

A context joins an expert by a line in its own header::

    ---
    code: acl_roles
    expert: ACL
    ---

or ``<expert>ACL</expert>`` inside the ``<metadata>`` block of an XML
context. One context may serve several experts (``expert: ACL, Finance``).
The tag as written is the chip label; matching ignores case.
"""

import json
import re

MAX_EXPERTS = 20
MAX_TAG_LEN = 64

# The only place a turn says an expert is on; system_prompt names it.
EXPERT_MODE_NOTE = (
    '[Expert mode on: %s. The person switched it on; it stays on until '
    'they remove it.]\n\n'
)

_XML_TAG = re.compile(r'<expert[^>]*>(.*?)</expert>', re.S | re.I)
_XML_METADATA = re.compile(r'<metadata[^>]*>(.*?)</metadata>', re.S | re.I)


def expert_key(tag):
    """Matching key of a tag: trimmed, single spaces, lower case."""
    text = ' '.join(str(tag or '').split())
    return text[:MAX_TAG_LEN].lower()


def split_tags(raw):
    """Tags from one header value, first spelling kept, no repeats."""
    out = []
    seen = set()
    for part in str(raw or '').split(','):
        tag = ' '.join(part.split())[:MAX_TAG_LEN]
        key = tag.lower()
        if tag and key not in seen:
            seen.add(key)
            out.append(tag)
    return out


def _front_matter_value(content):
    lines = content.split('\n')
    if not lines or lines[0].strip() != '---':
        return None
    for line in lines[1:]:
        text = line.strip()
        if text == '---':
            return None
        if ':' not in text:
            continue
        key, value = text.split(':', 1)
        if key.strip().lower() == 'expert':
            return value.strip().strip('"').strip("'")
    return None


def expert_tags_from_content(content):
    """Expert tags declared in the header of a context body ([] if none)."""
    text = (content or '').lstrip('\ufeff')
    if not text.strip():
        return []
    value = _front_matter_value(text)
    if value is None:
        block = _XML_METADATA.search(text)
        if block:
            match = _XML_TAG.search(block.group(1))
            if match:
                value = match.group(1).strip()
    return split_tags(value)


def parse_expert_codes(raw):
    """Expert keys sent by a host: list, JSON list or comma text. Capped."""
    if not raw:
        return []
    if isinstance(raw, str):
        text = raw.strip()
        if text.startswith('['):
            try:
                raw = json.loads(text)
            except (TypeError, ValueError):
                raw = text
        if isinstance(raw, str):
            raw = raw.split(',')
    if not isinstance(raw, (list, tuple)):
        return []
    out = []
    for item in raw:
        key = expert_key(item)
        if key and key not in out:
            out.append(key)
        if len(out) >= MAX_EXPERTS:
            break
    return out
