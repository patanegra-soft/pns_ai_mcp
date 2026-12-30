# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Choice answer parsing. The provider's driver does the call."""
from __future__ import annotations

import json
from typing import Any, Dict

NONE_CHOICE = 'none'


class DecisionCallError(Exception):
    """The decision endpoint did not return a Choice answer."""


def choice_options(criteria) -> list:
    """What may be answered: the keys the caller gave, and always a no."""
    options = [str(key) for key in criteria]
    if NONE_CHOICE not in options:
        options.append(NONE_CHOICE)
    return options


def choice_schema(criteria) -> Dict[str, Any]:
    """JSON schema of the answer, for a chat model with structured output."""
    return {
        'type': 'object',
        'properties': {
            'choice': {'type': 'string', 'enum': choice_options(criteria)},
            'confidence': {
                'type': 'number',
                'description': 'From 0 to 1: how sure this choice is right.',
            },
        },
        'required': ['choice', 'confidence'],
        'additionalProperties': False,
    }


def choice_format(criteria) -> str:
    """How to answer, in words, for a server without structured output."""
    return (
        'Reply with one JSON object and nothing else: '
        '{"choice": <one of %s>, "confidence": <0 to 1>}'
        % ', '.join(json.dumps(key) for key in choice_options(criteria))
    )


def choice_question(state, criteria) -> str:
    """The case and its options, as one message for a chat model."""
    texts = dict(criteria)
    if NONE_CHOICE not in texts:
        texts[NONE_CHOICE] = 'None of the others, or not sure.'
    lines = ['%s: %s' % (key, text) for key, text in texts.items()]
    said = state if isinstance(state, str) else json.dumps(
        state, ensure_ascii=False, default=str,
    )
    return '<case>\n%s\n</case>\n<options>\n%s\n</options>' % (
        said or '', '\n'.join(lines),
    )


def parse_schema_choice(text, criteria) -> Dict[str, Any]:
    """The answer of a chat model. Anything off the list is a failed call."""
    text = str(text or '')
    try:
        # Without a schema, a model may wrap the object in a code fence.
        body = json.loads(text[text.index('{'):text.rindex('}') + 1])
    except ValueError as exc:
        raise DecisionCallError('response is not JSON') from exc
    choice = body.get('choice') if isinstance(body, dict) else None
    if choice not in choice_options(criteria):
        raise DecisionCallError('choice is not on the list')
    confidence = body.get('confidence')
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise DecisionCallError('response has no confidence')
    return {
        'choice': choice,
        'confidence': min(1.0, max(0.0, float(confidence))),
        # The model says one figure; it does not weigh each option.
        'probabilities': {},
    }


def parse_choice_response(body: Any) -> Dict[str, Any]:
    """Pull the ``pack`` Choice out of a system-one response body."""
    if not isinstance(body, dict):
        raise DecisionCallError('response is not a JSON object')
    answers = body.get('answers') or {}
    pack = answers.get('pack') if isinstance(answers, dict) else None
    if not isinstance(pack, dict) or 'choice' not in pack:
        raise DecisionCallError('response has no choice')
    return {
        'choice': pack.get('choice'),
        'confidence': pack.get('confidence'),
        'probabilities': pack.get('probabilities') or {},
        'model': body.get('model'),
        'usage': body.get('usage') or {},
    }
