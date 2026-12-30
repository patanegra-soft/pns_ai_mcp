# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Why a provider call failed: its fault, or the fault of what was sent.

A provider that is down, slow, out of credit or badly set up is worth
replacing by the next one. A picture that is too big is not: the next one
gets the same picture. The HTTP code alone does not tell them apart (a 400
can be a lack of credit), so the provider's own error type and message count.
"""
import re

# A key can travel in the query of an endpoint; the log never keeps it.
_URL_QUERY = re.compile(r'(https?://[^\s?\'"]+)\?[^\s\'")]+')

# Fault of what was sent. Any other kind is the provider's.
PICTURE_SIZE = 'picture_size'
PICTURE_FORMAT = 'picture_format'
TOO_LONG = 'too_long'
INVALID = 'invalid'
CONTENT_KINDS = frozenset((PICTURE_SIZE, PICTURE_FORMAT, TOO_LONG, INVALID))

_BY_TYPE = {
    'billing_error': 'credit',
    'insufficient_quota': 'credit',
    'authentication_error': 'auth',
    'permission_error': 'auth',
    'not_found_error': 'model',
    'rate_limit_error': 'rate_limit',
    'overloaded_error': 'server',
    'api_error': 'server',
    'server_error': 'server',
    'timeout_error': 'timeout',
    'request_too_large': TOO_LONG,
}
_BY_STATUS = {
    401: 'auth', 402: 'credit', 403: 'auth', 404: 'model',
    408: 'timeout', 413: TOO_LONG, 429: 'rate_limit', 504: 'timeout',
}
_CREDIT = re.compile(
    r'credit balance|enough credit|insufficient.{0,12}(credit|quota|fund|balance)'
    r'|billing|payment required|(usage|spend(ing)?) limit', re.I)
_PICTURE_SIZE = re.compile(
    r'image.{0,40}(exceed|too (large|big))'
    r'|(exceed|too (large|big)).{0,40}image|too many pixels', re.I | re.S)
_PICTURE_FORMAT = re.compile(
    r'could not process image|(unsupported|invalid|unknown).{0,20}image'
    r'|image.{0,20}(format|media.?type|mime).{0,40}'
    r'(support|invalid|allowed|must)|cannot identify image', re.I | re.S)
_NO_PICTURES = re.compile(
    r'(not|n\'t) support.{0,20}(image|vision|multimodal)'
    r'|(image|vision|multimodal).{0,20}(input|content)s?.{0,20}not.{0,4} support'
    r'|not a multimodal', re.I | re.S)
_TOO_LONG = re.compile(
    r'context_length_exceeded|exceed_context_size|exceeds the available context'
    r'|n_prompt_tokens|maximum context length|context window|ctx_size'
    r'|context_size|prompt is too long|prompt too long', re.I)
# A setting of ours this model does not take: another model may take it.
_SETTING = re.compile(
    r'temperature|top_p|tool_choice|response_format|stream_options'
    r'|max_(completion_)?tokens|chat_template|cache_control|thinking'
    r'|reasoning_effort|output_config', re.I)
_BYTES = re.compile(r'(\d{5,})\s*bytes?\s*>\s*(\d{5,})\s*bytes?', re.I)


def root_cause(error):
    """The first error of the chain: what failed, not how it was reported."""
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        inner = getattr(error, '__cause__', None)
        if inner is None:
            break
        error = inner
    return error


def error_text(error, limit=500):
    """What the person saw plus the original cause, for ``ai.log``."""
    shown = str(error or '').strip()
    cause = root_cause(error) if isinstance(error, BaseException) else None
    if cause is not None and cause is not error:
        detail = str(cause).strip() or cause.__class__.__name__
        if detail and detail not in shown:
            shown = '%s [%s: %s]' % (shown, cause.__class__.__name__, detail)
    return _URL_QUERY.sub(r'\1', shown)[:limit]


def error_kind(error):
    """One word for the cause of ``error``. ``unknown`` counts as the provider's."""
    cause = root_cause(error)
    kind = getattr(cause, 'kind', '')
    if kind:
        return kind
    names = {base.__name__ for base in type(cause).__mro__}
    if 'Timeout' in names or 'TimeoutError' in names:
        return 'timeout'
    if names & {'RequestException', 'ConnectionError'}:
        return 'network'
    status = getattr(cause, 'status', None)
    detail = getattr(cause, 'detail', '') or str(cause or '')
    if _CREDIT.search(detail):
        return 'credit'
    if status and status >= 500 and status != 504:
        return 'server'
    if status not in (401, 402, 403, 429):
        if _NO_PICTURES.search(detail):
            return 'no_pictures'
        if _PICTURE_SIZE.search(detail):
            return PICTURE_SIZE
        if _PICTURE_FORMAT.search(detail):
            return PICTURE_FORMAT
        if _TOO_LONG.search(detail):
            return TOO_LONG
    by_type = _BY_TYPE.get(getattr(cause, 'error_type', ''))
    if by_type:
        return by_type
    if status in _BY_STATUS:
        return _BY_STATUS[status]
    if status and 400 <= status < 500:
        if _SETTING.search(detail):
            return 'setting'
        if detail.strip().lower() == 'provider returned error':
            # A router that does not say why: nothing points at the content.
            return 'unknown'
        return INVALID
    return 'unknown'


def error_bytes(error):
    """``(sent, maximum)`` in bytes when the provider said them, else None."""
    cause = root_cause(error)
    found = _BYTES.search(getattr(cause, 'detail', '') or str(cause or ''))
    return (int(found.group(1)), int(found.group(2))) if found else None


def worth_asking_next(kind, failed_window=0, next_window=0):
    """Whether the next provider may answer what this one could not.

    Fault of the provider: yes. Fault of what was sent: only when it is
    known that the next one takes it, and the one thing known of a model is
    how much it reads.
    """
    if kind not in CONTENT_KINDS:
        return True
    return bool(
        kind == TOO_LONG and failed_window and next_window
        and next_window > failed_window
    )
