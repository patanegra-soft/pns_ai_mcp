# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""System prompt sections by turn facts: deterministic, closed, never lost."""

from __future__ import annotations

import re
import unittest

from _load_addon import addon_file, engine_source, load_module

mod = load_module('pns_ai_mcp_prompt_blocks', 'utils', 'prompt_blocks.py')
ctx = load_module('pns_ai_mcp_context_utils_blocks', 'utils', 'context_utils.py')

SYSTEM_PROMPT = addon_file('ai', 'contexts', 'core', 'system_prompt.xml')
CONTEXTS = SYSTEM_PROMPT.parents[1]
PROMPT = ctx.strip_xml_metadata(SYSTEM_PROMPT.read_text(encoding='utf-8'))

INTERNAL = dict.fromkeys(mod.FACTS, False)
WRITER = dict(INTERNAL, plan=True, fetch=True)
ADMIN = dict.fromkeys(mod.FACTS, True)


class _User:
    def __init__(self, groups):
        self.groups = set(groups)

    def has_group(self, xmlid):
        return xmlid in self.groups


class _Env:
    def __init__(self, *groups):
        self.user = _User(groups)


def _tools(*names):
    return [{'type': 'function', 'function': {'name': n}} for n in names]


class TestSelectBlocks(unittest.TestCase):

    def test_same_input_same_text(self):
        first = mod.select_blocks(PROMPT, WRITER)
        for _ in range(3):
            self.assertEqual(mod.select_blocks(PROMPT, WRITER), first)

    def test_every_fact_of_every_context_is_published(self):
        for path in CONTEXTS.rglob('*.xml'):
            _text, blocks = mod.select_blocks(path.read_text(encoding='utf-8'), ADMIN)
            self.assertNotIn('unknown', blocks, path)

    def test_system_prompt_names_every_fact(self):
        _text, blocks = mod.select_blocks(PROMPT, ADMIN)
        self.assertEqual(sorted(blocks['on']), sorted(mod.FACTS))

    def test_no_nested_sections(self):
        for body in re.findall(r'<when [^>]*>(.*?)</when>', PROMPT, re.S):
            self.assertNotIn('<when', body)

    def test_off_drops_on_unwraps(self):
        text, blocks = mod.select_blocks(PROMPT, INTERNAL)
        self.assertNotIn('<when', text)
        self.assertNotIn('</when>', text)
        self.assertNotIn('PENDING SAFE PLAN', text)
        self.assertNotIn('SYSTEM METADATA', text)
        self.assertNotIn('EXTERNAL API TOOLS', text)
        self.assertNotIn('FETCH EFFICIENCY', text)
        self.assertIn('INTERNAL / DATABASE DATA', text)
        self.assertEqual(blocks['on'], [])
        self.assertEqual(blocks['chars'], len(text))
        full, blocks = mod.select_blocks(PROMPT, ADMIN)
        self.assertEqual(blocks['off'], [])
        for rule in ('PENDING SAFE PLAN', 'SYSTEM METADATA',
                     'EXTERNAL API TOOLS', 'FETCH EFFICIENCY'):
            self.assertIn(rule, full)
        self.assertNotIn('<when', full)

    def test_source_order_kept(self):
        text, _blocks = mod.select_blocks(PROMPT, ADMIN)
        bare = re.sub(r'[ \t]*</?when[^>]*>[ \t]*\n?', '', PROMPT)
        self.assertEqual(text, bare)

    def test_unknown_fact_keeps_its_section(self):
        text, blocks = mod.select_blocks(
            'core\n<when fact="later">\nrule\n</when>\nend', INTERNAL)
        self.assertIn('rule', text)
        self.assertEqual(blocks['unknown'], ['later'])

    def test_no_sections_no_change(self):
        text, blocks = mod.select_blocks('plain text', ADMIN)
        self.assertEqual(text, 'plain text')
        self.assertEqual(blocks, {'on': [], 'off': [], 'chars': 10})

    def test_profiles_measure(self):
        sizes = {
            name: mod.select_blocks(PROMPT, facts)[1]['chars']
            for name, facts in (
                ('internal', INTERNAL), ('writer', WRITER), ('admin', ADMIN))
        }
        print('\nprompt chars %s (whole %s)' % (sizes, len(PROMPT)))
        self.assertLess(sizes['internal'], sizes['writer'])
        self.assertLess(sizes['writer'], sizes['admin'])


class TestTurnFacts(unittest.TestCase):

    def test_reader(self):
        facts = mod.turn_facts(_Env(), _tools('relaxaicode'), '')
        self.assertEqual(facts, INTERNAL)

    def test_writer_with_fetch(self):
        facts = mod.turn_facts(
            _Env(mod.GROUP_AI_EXTERNAL_URL),
            _tools('relaxaicode', 'safe_plan_request'), '')
        self.assertEqual(facts, WRITER)

    def test_admin_with_catalogue(self):
        facts = mod.turn_facts(
            _Env(mod.GROUP_AI_ADMIN, mod.GROUP_AI_EXTERNAL_URL),
            _tools('relaxaicode', 'safe_plan_request'), '[External API]')
        self.assertEqual(facts, ADMIN)

    def test_every_published_fact_is_computed(self):
        facts = mod.turn_facts(_Env(), [], '')
        self.assertEqual(tuple(facts), mod.FACTS)


class TestWiring(unittest.TestCase):

    def test_engine_selects_and_logs(self):
        src = engine_source()
        body = src.split('def get_system_prompt(', 1)[1].split('\n    def ', 1)[0]
        self.assertIn('select_blocks(', body)
        self.assertIn('turn_facts(', body)
        self.assertIn('"cache_prefix_chars": len(prompt_content)', body)
        log = src.split('def _turn_contexts_log(', 1)[1].split('\n    def ', 1)[0]
        self.assertIn("'blocks'", log)

    def test_mcp_surfaces_select_too(self):
        for path in (('controllers', 'main.py'), ('controllers', 'tools_context.py')):
            src = addon_file(*path).read_text(encoding='utf-8')
            head = src.split("get_for_agent(\n", 1)[1][:400]
            self.assertIn('select_blocks(', head, path)
            self.assertIn('user_facts(env)', head, path)


if __name__ == '__main__':
    unittest.main()
