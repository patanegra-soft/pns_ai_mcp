# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""Expert mode: the tag in a context header, and the chips a host sends."""
from __future__ import annotations

from pathlib import Path

from _load_addon import load_module

em = load_module('expert_mode', 'utils', 'expert_mode.py')
_ROOT = Path(__file__).resolve().parents[1]
_DISCOVERY = (_ROOT / 'common' / 'utils' / 'engine_discovery.py').read_text(encoding='utf-8')
_ENGINE = (_ROOT / 'common' / 'utils' / 'agent_engine.py').read_text(encoding='utf-8')
_CATALOG = (_ROOT / 'common' / 'models' / 'ai_context_discovery.py').read_text(encoding='utf-8')


def test_markdown_header_declares_the_expert():
    body = '---\ncode: roles_help\nexpert: ACL, Finance\n---\n\n# Roles\n'
    assert em.expert_tags_from_content(body) == ['ACL', 'Finance']


def test_xml_metadata_declares_the_expert():
    body = (
        '<context><metadata><code>roles_help</code>'
        '<expert>Warehouse</expert></metadata><content>x</content></context>'
    )
    assert em.expert_tags_from_content(body) == ['Warehouse']


def test_no_header_no_expert():
    assert em.expert_tags_from_content('# Roles\nexpert: ACL\n') == []
    assert em.expert_tags_from_content('---\ncode: a\n---\nexpert: ACL\n') == []
    assert em.expert_tags_from_content('') == []


def test_repeated_tag_keeps_first_spelling():
    assert em.split_tags('ACL, acl ,  Big   Shop') == ['ACL', 'Big Shop']


def test_host_codes_are_keys_capped():
    assert em.parse_expert_codes(['ACL', ' acl', 'Big  Shop']) == ['acl', 'big shop']
    assert em.parse_expert_codes('["ACL"]') == ['acl']
    assert em.parse_expert_codes('acl,finance') == ['acl', 'finance']
    assert em.parse_expert_codes(None) == []
    assert em.parse_expert_codes({'acl': 1}) == []
    many = ['e%d' % i for i in range(em.MAX_EXPERTS + 5)]
    assert len(em.parse_expert_codes(many)) == em.MAX_EXPERTS


def test_expert_turn_skips_words_and_choice():
    body = _DISCOVERY.split('def _expert_runtime_hint', 1)[1].split('\n    def ', 1)[0]
    assert '_maybe_decision_pack' not in body
    assert '_maybe_topic_continuity' not in body
    assert 'match_domains' not in body
    assert 'expert_context_codes' in body
    hint = _DISCOVERY.split('def _domain_index_runtime_hint', 1)[1]
    assert hint.index('_expert_runtime_hint') < hint.index('_domain_index_inject_enabled')


def test_engine_takes_expert_codes():
    assert 'expert_codes=None' in _ENGINE
    assert 'self._expert_codes = parse_expert_codes(expert_codes)' in _ENGINE


def test_catalog_reads_as_the_caller():
    block = _CATALOG.split('def _expert_rows', 1)[1].split('\n    @api.model', 1)[0]
    assert 'sudo' not in block
    assert 'filter_visible_for_user' in block


def test_only_ai_administrators_get_experts():
    block = _CATALOG.split('def _expert_rows', 1)[1].split('\n    @api.model', 1)[0]
    gate = "if not self.env.user.has_group('pns_ai_mcp.group_ai_admin'):"
    assert gate in block
    assert block.index(gate) < block.index('self.search(')


def test_only_an_expert_turn_says_it_is_on():
    prefix = em.EXPERT_MODE_NOTE.split('%s', 1)[0]
    assert prefix == '[Expert mode on: '
    prompt = (_ROOT / 'common' / 'ai' / 'contexts' / 'core' / 'system_prompt.xml').read_text(
        encoding='utf-8')
    assert '"[Expert mode on: …]"' in prompt
    body = _DISCOVERY.split('def _expert_runtime_hint', 1)[1].split('\n    def ', 1)[0]
    assert 'EXPERT_MODE_NOTE' in body
    assert 'EXPERT_MODE_NOTE' not in _DISCOVERY.split('def _expert_runtime_hint', 1)[0]
