# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The cost of a call when the provider only answers with tokens."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from _load_addon import addon_file, engine_source, load_module

price = load_module('model_price', 'utils', 'model_price.py')
usage_mod = load_module('llm_usage', 'utils', 'llm_usage.py')
spend = load_module('provider_spend', 'utils', 'provider_spend.py')

FLAT = {'input': 4, 'cache_write': 5, 'cache_read': 0.2, 'output': 20, 'threshold': 0}
TIERED = {
    'input': 0.1, 'cache_write': 0.125, 'cache_read': 0.01, 'output': 0.5,
    'threshold': 100000,
    'over_input': 0.5, 'over_cache_write': 0.625, 'over_cache_read': 0.05,
    'over_output': 2.5,
}


def test_each_kind_of_token_pays_its_own_price():
    # The driver's ``prompt_tokens`` holds plain + written + read.
    usage = {
        'prompt_tokens': 1000 + 30000 + 50000, 'completion_tokens': 500,
        'cache_creation_tokens': 30000, 'cached_tokens': 50000,
    }
    assert price.call_cost(usage, FLAT) == pytest.approx(
        (1000 * 4 + 30000 * 5 + 50000 * 0.2 + 500 * 20) / 1e6)


def test_the_anthropic_answer_is_priced_from_its_own_shape():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'common'))
    from lib.llm.drivers.anthropic_driver import _usage_from
    usage = price.usage_with_cost(_usage_from({
        'input_tokens': 10, 'cache_creation_input_tokens': 20,
        'cache_read_input_tokens': 30, 'output_tokens': 40,
    }), FLAT)
    assert usage['cost'] == pytest.approx((10 * 4 + 20 * 5 + 30 * 0.2 + 40 * 20) / 1e6)


def test_over_the_threshold_the_whole_call_pays_more():
    at = {'prompt_tokens': 100000, 'completion_tokens': 100}
    over = {'prompt_tokens': 100001, 'completion_tokens': 100}
    assert price.call_cost(at, TIERED) == pytest.approx((100000 * 0.1 + 100 * 0.5) / 1e6)
    assert price.call_cost(over, TIERED) == pytest.approx((100001 * 0.5 + 100 * 2.5) / 1e6)
    # What was read from the cache counts for the length.
    cached = {'prompt_tokens': 150000, 'cached_tokens': 149000}
    assert price.call_cost(cached, TIERED) == pytest.approx(
        (1000 * 0.5 + 149000 * 0.05) / 1e6)


def test_two_short_calls_are_not_a_long_one():
    call = price.usage_with_cost({'prompt_tokens': 60000}, TIERED)
    turn = usage_mod.add_usage(usage_mod.add_usage({}, call), call)
    assert turn['prompt_tokens'] == 120000
    assert turn['cost'] == pytest.approx(2 * 60000 * 0.1 / 1e6)


def test_the_reported_cost_wins():
    assert price.usage_with_cost({'prompt_tokens': 10, 'cost': 0.5}, FLAT)['cost'] == 0.5
    assert price.usage_with_cost({'prompt_tokens': 10, 'cost': 0}, FLAT)['cost'] == 0


def test_unknown_is_not_zero():
    unknown = price.usage_with_cost({'prompt_tokens': 10}, None)
    assert 'cost' not in unknown and unknown['cost_unknown'] is True
    assert price.cost_state(unknown, None, 10) == 'unknown'
    free = price.usage_with_cost({'prompt_tokens': 10}, {})
    assert free['cost'] == 0
    assert price.cost_state(free, 0.0, 10) == 'known'
    assert price.cost_state(None, None, 0) == ''
    # A turn with one call of each keeps the known part and says it is not all.
    turn = usage_mod.add_usage(usage_mod.add_usage({}, {'prompt_tokens': 5, 'cost': 1.0}), unknown)
    assert turn['cost'] == 1.0 and turn['cost_unknown'] is True
    assert price.cost_state(turn, 1.0, 15) == 'unknown'


def test_a_dated_name_finds_the_price_of_its_model():
    assert price.price_names('some-model-4-5-20251001') == [
        'some-model-4-5-20251001', 'some-model-4-5']
    assert price.price_names('some-model') == ['some-model']
    assert price.price_names('') == []


def test_the_usd_cap_trips_with_a_provider_that_only_answers_tokens():
    call = {'prompt_tokens': 80000, 'completion_tokens': 500}
    month = {}
    for _call in range(10):
        month = usage_mod.add_usage(month, call)
    # Before: no cost, so the cap in USD could never trip.
    assert spend.spend_cap_hit(month, cap_usd=1) is False
    month = {}
    for _call in range(10):
        month = usage_mod.add_usage(month, price.usage_with_cost(call, FLAT))
    assert month['cost'] == pytest.approx(3.3)
    assert spend.spend_cap_hit(month, cap_usd=1) is True
    assert spend.spend_cap_hit(month, cap_usd=5) is False


def test_the_cap_reads_the_cost_column_of_the_log():
    model = addon_file('models', 'ai_provider.py').read_text(encoding='utf-8')
    month = model.split('def month_usage', 1)[1].split('\n    def ', 1)[0]
    assert "'cost_usd'" in month and "('provider_id', '=', self.id)" in month


def test_every_call_goes_through_the_price():
    engine = engine_source()
    assert engine.count('provider._usage_with_cost(') == 2
    model = addon_file('models', 'ai_execution_engine.py').read_text(encoding='utf-8')
    assert 'self._provider._usage_with_cost(' in model


def test_the_seed_can_be_edited_and_is_complete():
    root = ET.parse(addon_file('data', 'model_price_data.xml')).getroot()
    assert root.get('noupdate') == '1'
    names = []
    for record in root.findall('record'):
        got = {f.get('name'): f.text for f in record.findall('field')}
        names.append(got['name'])
        assert got['source']
        for key in price.PRICE_KEYS:
            assert float(got[key]) > 0
        if got.get('threshold'):
            for key in price.PRICE_KEYS:
                assert float(got['over_' + key]) > float(got[key])
    assert len(names) == len(set(names))
