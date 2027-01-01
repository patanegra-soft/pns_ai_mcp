# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Odoo TransactionCase / HttpCase suite for pns_ai_mcp."""

from . import _offline
from . import test_bundle_locale
from . import test_mcp_http
from . import test_mcp_agent
from . import test_agent_context_inheritance
from . import test_knowledge_ownership
from . import test_context_authors
from . import test_skill_capture_replace
from . import test_set_skill_parameters
from . import test_context_unlink
from . import test_required_context_pin
from . import test_identity_pack_isolation
from . import test_factory_defaults_keep
from . import test_knowledge_composition
from . import test_context_type_tokens
from . import test_relaxaicode_render_locale
from . import test_relaxaicode_model_stamp
from . import test_relaxaicode_imports
from . import test_relaxaicode_sandbox_escapes_e2e
from . import test_skill_box_a
from . import test_sandbox_live_handles
from . import test_sandbox_orm_only
from . import test_required_fields_live
from . import test_safe_plan_atomicity
from . import test_paap_core
from . import test_turn_spend
from . import test_friendly_skill_error
from . import test_presentation_mode
from . import test_system_action
from . import test_pending_cards
from . import test_change_journal
from . import test_change_journal_menu
from . import test_session_download
from . import test_flow_legend
from . import test_server_identity_detection
from . import test_sandbox_secret_read
from . import test_one_company_live
from . import test_key_of_settings_admin
from . import test_model_discovery_live
from . import test_record_rule_scope_live
from . import test_mcp_oauth
from . import test_grant
from . import test_perimeter_live
from . import test_statement_timeouts
from . import test_key_list
from . import test_plan_names_access
from . import test_mcp_client_stamp
from . import test_import_goes_on
