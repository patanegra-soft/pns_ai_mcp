# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""A picture never reaches a provider over its limit, measured in base64."""
from __future__ import annotations

import base64
import io
import random

import pytest

from _load_addon import engine_source, load_module

PIL = pytest.importorskip('PIL.Image')

fit = load_module('picture_fit', 'utils', 'picture_fit.py')

pytestmark = pytest.mark.usefixtures('pns_base_pdf_io')


def _url(image, fmt='PNG', **kw):
    out = io.BytesIO()
    image.save(out, format=fmt, **kw)
    return 'data:image/%s;base64,%s' % (
        fmt.lower(), base64.b64encode(out.getvalue()).decode(),
    )


def _open(url):
    return PIL.open(io.BytesIO(base64.b64decode(url.split(',', 1)[1])))


def _expanded_base64(url):
    """The picture uncompressed, as a provider may handle it, in base64."""
    image = _open(url)
    return image.size[0] * image.size[1] * 4 * 4 // 3


def _noise(mode, size):
    channels = len(PIL.new(mode, (1, 1)).getbands())
    return PIL.frombytes(
        mode, size, random.Random(7).randbytes(size[0] * size[1] * channels),
    )


def test_many_pixels_and_little_weight_is_sent_as_a_photo():
    sent = _url(PIL.new('P', (1920, 1233)))
    assert len(sent) < 100_000
    assert _expanded_base64(sent) > 10 * 1024 * 1024
    ready = fit.fit_picture(sent)
    assert ready.startswith('data:image/jpeg;base64,')
    assert len(ready.split(',', 1)[1]) <= fit.PICTURE_MAX_BASE64
    assert _open(ready).size == (1920, 1233)


def test_huge_picture_is_reduced_to_the_side_limit():
    ready = fit.fit_picture(_url(PIL.new('P', (7000, 3500))))
    assert _open(ready).size == (2000, 1000)


@pytest.mark.parametrize('mode,size', [('RGB', (1800, 1800)), ('L', (2600, 2600))])
def test_the_worst_picture_still_fits(mode, size):
    ready = fit.fit_picture(_url(_noise(mode, size)))
    assert len(ready.split(',', 1)[1]) <= fit.PICTURE_MAX_BASE64


def test_small_pictures_travel_untouched():
    for sent in (
        _url(PIL.new('RGBA', (728, 471))),
        _url(PIL.new('RGB', (1600, 1200)), 'JPEG'),
    ):
        assert fit.fit_picture(sent) == sent


def test_twice_is_the_same_as_once():
    once = fit.fit_picture(_url(PIL.new('P', (1920, 1233))))
    assert fit.fit_picture(once) == once


def test_a_format_no_provider_reads_becomes_jpeg():
    assert fit.fit_picture(
        _url(PIL.new('RGB', (40, 40)), 'BMP')
    ).startswith('data:image/jpeg')


def test_bare_base64_and_what_is_not_a_picture():
    bare = _url(PIL.new('P', (1920, 1233))).split(',', 1)[1]
    assert fit.fit_picture(bare).startswith('data:image/jpeg')
    for same in ('https://example.com/a.png', 'data:image/png;base64,AAAA', ''):
        assert fit.fit_picture(same) == same
    assert fit.fit_pictures(None) is None
    assert fit.fit_pictures([]) == []


def test_the_three_doors_prepare_the_pictures():
    engine = engine_source()
    assert 'images = fit_pictures(images)' in engine.split(
        'def llm_json_completion_result', 1)[1].split('\ndef ', 1)[0]
    stream = engine.split('def run_stream(', 1)[1]
    ready = stream.index('recall_images = fit_pictures(recall_images)')
    assert ready < stream.index('self._run_stream_with_provider(')
    model = load_source('models', 'ai_execution_engine.py')
    assert "kwargs['images'] = fit_pictures(kwargs['images'])" in model.split(
        'def _chat_completion', 1)[1]


def load_source(*parts):
    from _load_addon import addon_file
    return addon_file(*parts).read_text(encoding='utf-8')
