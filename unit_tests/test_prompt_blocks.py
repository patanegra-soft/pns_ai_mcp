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
        labels = re.findall(r'<when\s+fact="([^"]*)"', PROMPT)
        named = {t.lstrip('!') for label in labels for t in label.split()}
        self.assertEqual(sorted(named), sorted(mod.FACTS))

    def test_all_facts_of_a_label_must_hold(self):
        src = ('a\n<when fact="plan host">\nINSIDE WRITER\n</when>\n'
               '<when fact="plan !host">\nOUTSIDE WRITER\n</when>\n'
               '<when fact="!host">\nOUTSIDE\n</when>\nz')
        inside, _b = mod.select_blocks(src, dict(INTERNAL, plan=True, host=True))
        outside, blocks = mod.select_blocks(src, dict(INTERNAL, plan=True))
        reader, _b = mod.select_blocks(src, INTERNAL)
        self.assertIn('INSIDE WRITER', inside)
        self.assertNotIn('OUTSIDE', inside)
        self.assertIn('OUTSIDE WRITER', outside)
        self.assertNotIn('INSIDE WRITER', outside)
        self.assertEqual(blocks['on'], ['plan !host', '!host'])
        self.assertNotIn('WRITER', reader)
        self.assertIn('OUTSIDE', reader)

    def test_host_and_outside_read_the_same_common_rules(self):
        host, _b = mod.select_blocks(PROMPT, dict(ADMIN, host=True))
        outside, _b = mod.select_blocks(PROMPT, dict(ADMIN, host=False))
        for rule in ('INTERNAL / DATABASE DATA', 'AMBIGUOUS RECORD',
                     'find_models', 'CREATE — ONLY THE VALUES',
                     'TOTALS ROW', 'GLOSSARY FILTERS'):
            self.assertIn(rule, host)
            self.assertIn(rule, outside)
        for rule in ('SERVER NOTES IN THE HISTORY',
                     'download chip', 'SKILL AUTHORING CONTRACT',
                     'get_context(context_name'):
            self.assertIn(rule, host)
            self.assertNotIn(rule, outside)
        self.assertIn('call safe_plan_status', outside)
        self.assertNotIn('call safe_plan_status', host)
        self.assertIn('[Odoo URL]', outside)
        self.assertNotIn('[Odoo URL]', host)
        self.assertIn('you run INSIDE Odoo', host)
        print('\nprompt chars host %s, outside %s' % (len(host), len(outside)))
        self.assertLess(len(outside), len(host))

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
        self.assertEqual(blocks['on'], ['!host'])
        self.assertEqual(blocks['chars'], len(text))
        full, blocks = mod.select_blocks(PROMPT, ADMIN)
        self.assertTrue(all('!' in label for label in blocks['off']))
        for rule in ('PENDING SAFE PLAN', 'SYSTEM METADATA',
                     'EXTERNAL API TOOLS', 'FETCH EFFICIENCY'):
            self.assertIn(rule, full)
        self.assertNotIn('<when', full)

    def test_source_order_kept(self):
        text, _blocks = mod.select_blocks(PROMPT, ADMIN)
        kept = re.sub(
            r'[ \t]*<when\s+fact="[^"]*!.*?</when>[ \t]*\n?', '', PROMPT, flags=re.S)
        bare = re.sub(r'[ \t]*</?when[^>]*>[ \t]*\n?', '', kept)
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
        self.assertEqual(facts, dict(INTERNAL, host=True))

    def test_a_client_that_runs_its_own_turn_is_not_host(self):
        facts = mod.turn_facts(_Env(), _tools('relaxaicode'), '', host=False)
        self.assertEqual(facts, INTERNAL)

    def test_writer_with_fetch(self):
        facts = mod.turn_facts(
            _Env(mod.GROUP_AI_EXTERNAL_URL),
            _tools('relaxaicode', 'safe_plan_request'), '')
        self.assertEqual(facts, dict(WRITER, host=True))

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
            self.assertIn('user_facts(env', head, path)


if __name__ == '__main__':
    unittest.main()
