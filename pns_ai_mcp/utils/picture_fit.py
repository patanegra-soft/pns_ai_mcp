# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Pictures ready for a vision model: never over what a provider accepts.

A provider measures a picture in base64, and it may decode it and save it
again before measuring. A palette PNG of little weight and many pixels grows
several times on the way, so the weight of the file says nothing. What counts
is the pixels: a lossless picture goes as it is only when all its pixels,
uncompressed, would fit. Any other goes as JPEG, which nobody expands.

Only what travels to the model changes. The attachment stays as it came.
"""
import base64
import binascii
import logging

_logger = logging.getLogger(__name__)

# The lowest per-picture limit among the providers of a Claude model
# (5 MB in base64 through Bedrock; 10 MB on the direct API).
PICTURE_MAX_BASE64 = 5 * 1024 * 1024
# With many pictures in one call the limit per side drops to 2000 px.
PICTURE_MAX_SIDE = 2000
# What every vision API reads.
_LOSSLESS = ('image/png', 'image/gif', 'image/webp')
_PHOTO = ('image/jpeg', 'image/jpg')
# Side and JPEG quality, from best to smallest.
_STEPS = ((2000, 92), (2000, 80), (1600, 80), (1200, 75), (800, 60))


def _base64_len(size):
    return (size + 2) // 3 * 4


def _split(picture):
    """``(mimetype, base64 text)`` of a data URL or bare base64; None for a link."""
    text = str(picture or '')
    if text.startswith('data:'):
        head, _comma, body = text.partition(',')
        if not head.endswith(';base64'):
            return None
        return head[5:].split(';')[0].lower(), body
    if '://' in text[:12]:
        return None
    return 'image/png', text


def fit_picture(picture):
    """``picture`` (data URL or base64) as a provider accepts it.

    Already fine, a link, or something that is not a picture: returned as is.
    """
    parts = _split(picture)
    if not parts:
        return picture
    mimetype, body = parts
    try:
        raw = base64.b64decode(body)
        from odoo.addons.pns_base.utils.pdf_io import as_picture, picture_size
    except (binascii.Error, ValueError, ImportError):
        return picture
    size = picture_size(raw)
    if not size:
        return picture
    width, height = size
    if max(width, height) <= PICTURE_MAX_SIDE and (
        _base64_len(len(raw)) <= PICTURE_MAX_BASE64
    ):
        if mimetype in _PHOTO:
            return picture
        if mimetype in _LOSSLESS and (
            _base64_len(width * height * 4) <= PICTURE_MAX_BASE64
        ):
            return picture
    for side, quality in _STEPS:
        jpeg = as_picture(raw, side, quality)
        if not jpeg:
            return picture
        if _base64_len(len(jpeg)) <= PICTURE_MAX_BASE64:
            break
    _logger.info(
        'Picture for the model: %s %sx%s, %s bytes -> JPEG, %s bytes',
        mimetype, width, height, len(raw), len(jpeg),
    )
    return 'data:image/jpeg;base64,%s' % base64.b64encode(jpeg).decode()


def fit_pictures(pictures):
    """Every picture of a call through ``fit_picture``. None or empty stays so."""
    if not pictures:
        return pictures
    return [fit_picture(one) if one else one for one in pictures]
