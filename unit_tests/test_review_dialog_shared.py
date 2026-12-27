# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""One Review and confirm dialog: Authorizations and any chat open the same one."""
from _load_addon import addon_file


def _routes():
    return addon_file('controllers', 'verification_ui.py').read_text(encoding='utf-8')


def _method(src, name, size=1600):
    start = src.index('def %s(' % name)
    return src[start:start + size]


def test_review_route_hands_back_the_authorizations_action():
    review = _method(_routes(), 'review')
    assert "'/pns_ai_mcp/verification/review'" in _routes()
    assert '_get_owned_verification' in review
    assert 'action_review()' in review
    assert "status != 'pending'" in review


def test_outcome_route_only_reads():
    outcome = _method(_routes(), 'outcome')
    assert "'/pns_ai_mcp/verification/outcome'" in _routes()
    assert '_get_owned_verification' in outcome
    # Executed: the read-only branch of _resolve_execute; never confirms.
    assert '_resolve_confirm' not in outcome
    assert 'cancel_by_user' not in outcome
    assert "verification.executed or verification.status == 'executed'" in outcome
    assert '_cancelled_payload(verification, idempotent=True)' in outcome


def test_high_risk_waits_after_the_dialog_opens():
    view = addon_file('models', 'safe_operation_view.py').read_text(encoding='utf-8')
    model = addon_file('models', 'safe_operation.py').read_text(encoding='utf-8')
    review = _method(view, 'action_review', 900)
    assert "'review_opened_at': fields.Datetime.now()" in review
    confirm = _method(model, 'action_confirm_and_execute', 2600)
    assert confirm.index('_can_resolve()') < confirm.index('_review_wait_left()')
    wait = _method(model, '_review_wait_left', 600)
    assert "danger_level != 'high'" in wait
    assert 'HIGH_CONFIRM_WAIT_SECONDS' in wait
