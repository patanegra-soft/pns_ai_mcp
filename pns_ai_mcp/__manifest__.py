# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
# Odoo reads this file with ast.literal_eval — no module docstring before `{`.

{
    'name': 'PNS AI Engine — MCP',
    'version': '19.0.3.1.1130',
    'images': ['static/description/banner_store.png'],
    'category': 'Extra Tools',
    'summary': 'Open-source AI engine and MCP server for Odoo Community 14 to 20: OpenAI, Claude, Ollama or any compatible model, read-only sandbox, every write approved by a person.',
    'description': """
        Patanegra AI Engine — core of the Patanegra AI stack for Odoo applications.
        Reference implementation of the Patanegra Application Agent Protocol (PAAP).

        Provides agents, provider chains, contexts, skills, audit log and the
        propose → authorize → execute write boundary (two-box model). Includes an
        MCP server (Anthropic spec) as one inbound transport; chat, voice and
        domain modules build on this engine.

        Highlights:
        - Role → bundle → provider invocation (PAAP)
        - Supervised write plans (no direct AI execution on production data)
        - Per-user MCP bridge keys and ACL-scoped tool access
        - Extensible skills and domain knowledge per module
    """,
    'author': 'PATANEGRA Soft',
    'website': 'https://www.patanegra.com/ai-engine.html',
    # Apache License 2.0 — see LICENSE file
    'license': 'Other OSI approved licence',
    'depends': ['web', 'pns_base'],
    'external_dependencies': {
        # LLM drivers (openai_driver.py / anthropic_driver.py) talk raw HTTP via
        # `requests`; the `openai` SDK is NOT used (there is no `import openai`).
        'python': ['openpyxl', 'reportlab', 'requests'],
    },
    'assets': {
        'web.assets_backend': [
            'pns_ai_mcp/static/src/css/mcp_log_tree.css',
            'pns_ai_mcp/static/src/css/mcp_context.css',
            'pns_ai_mcp/static/src/css/mcp_rtl.css',
            'pns_ai_mcp/static/src/css/mcp_context_list.css',
            'pns_ai_mcp/static/src/css/pns_list.css',
            'pns_ai_mcp/static/src/css/skill_capture_wizard.css',
            'pns_ai_mcp/static/src/js/mcp_api_key_widget.js',
            'pns_ai_mcp/static/src/js/pns_html_readonly_widget.js',
            'pns_ai_mcp/static/src/js/mcp_log_form.js',
            'pns_ai_mcp/static/src/js/record_link.js',
            'pns_ai_mcp/static/src/js/ai_usage_chip.js',
            'pns_ai_mcp/static/src/js/skill_capture_wizard.js',
            'pns_ai_mcp/static/src/js/openapi_spec_generate_wizard.js',
            'pns_ai_mcp/static/src/js/external_server_usage.js',
            'pns_ai_mcp/static/src/js/mcp_log_legend.js',
            'pns_ai_mcp/static/src/js/ai_agent_origin_filter.js',
            'pns_ai_mcp/static/src/js/mcp_json_compressed_widget.js',
            'pns_ai_mcp/static/src/js/mcp_context_tree.js',
            'pns_ai_mcp/static/src/js/mcp_context_action_buttons.js',
            'pns_ai_mcp/static/src/js/mcp_skill_action_buttons.js',
            'pns_ai_mcp/static/src/js/mcp_user_action_buttons.js',
            'pns_ai_mcp/static/src/js/key_pin_desk.js',
            'pns_ai_mcp/static/src/js/ai_provider_action_buttons.js',
            'pns_ai_mcp/static/src/js/ai_provider_role_action_buttons.js',
            'pns_ai_mcp/static/src/js/ai_agent_action_buttons.js',
            'pns_ai_mcp/static/src/js/whitelist_action_buttons.js',
            'pns_ai_mcp/static/src/js/external_server_action_buttons.js',
            'pns_ai_mcp/static/src/js/mcp_log_action_buttons.js',
            'pns_ai_mcp/static/src/js/safe_operation_action_buttons.js',
            'pns_ai_mcp/static/src/js/ai_grant_action_buttons.js',
            # CSS: compact action menu cog for mcp_context list view (Odoo 17+)
            'pns_ai_mcp/static/src/css/mcp_context_list.css',
            'pns_ai_mcp/static/src/js/context_window_combo.js',
            'pns_ai_mcp/static/src/js/mcp_iso_datetime_widget.js',
            'pns_ai_mcp/static/src/js/mcp_agent_cache_widget.js',
            # QWeb templates (qweb key removed in Odoo 17+)
            'pns_ai_mcp/static/src/xml/mcp_field_widgets.xml',
        ],
    },
    'data': [
        'security/security_groups.xml',
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ai_provider_role_data.xml',
        'views/mcp_api_key_wizard_views.xml',
        'views/mcp_user_views.xml',
        'views/mcp_oauth_views.xml',
        'views/ai_grant_views.xml',
        'views/safe_operation_views.xml',
        'wizard/operation_result_views.xml',
        'wizard/config_backup_wizard_views.xml',
        'wizard/artifact_bundle_wizard_views.xml',
        'wizard/context_import_wizard_views.xml',
        'wizard/import_servers_wizard_views.xml',
        'wizard/import_agents_wizard_views.xml',
        'wizard/ai_provider_tools_wizard_views.xml',
        'wizard/ai_provider_role_tools_wizard_views.xml',
        'wizard/import_provider_roles_wizard_views.xml',
        'wizard/ai_provider_usage_wizard_views.xml',
        'wizard/import_users_wizard_views.xml',
        'wizard/import_whitelist_wizard_views.xml',
        'wizard/import_external_servers_wizard_views.xml',
        'wizard/json_export_wizard_views.xml',
        'wizard/ai_provider_catalogue_copy_views.xml',
        'wizard/context_stats_wizard_views.xml',
        'wizard/mcp_context_tools_wizard_views.xml',
        'wizard/bundle_compose_wizard_views.xml',
        'wizard/bundle_cache_rebuild_wizard_views.xml',
        'wizard/bundle_import_wizard_views.xml',
        'wizard/skill_import_wizard_views.xml',
        'wizard/skill_tools_wizard_views.xml',
        'wizard/skill_capture_wizard_views.xml',
        'wizard/agent_context_import_wizard_views.xml',
        'wizard/agent_skill_import_wizard_views.xml',
        'wizard/ai_agent_tools_wizard_views.xml',
        'wizard/mcp_user_tools_wizard_views.xml',
        'wizard/whitelist_tools_wizard_views.xml',
        'wizard/external_server_tools_wizard_views.xml',
        'wizard/openapi_spec_generate_wizard_views.xml',
        'wizard/mcp_log_tools_wizard_views.xml',
        'wizard/safe_tools_wizard_views.xml',
        'wizard/ai_grant_tools_wizard_views.xml',
        'views/ai_context_views.xml',
        'views/ai_domain_index_views.xml',
        'views/ai_change_journal_views.xml',
        'views/ai_log_views.xml',
        'views/mcp_log_delete_menu_views.xml',
        'views/ai_provider_views.xml',
        'views/ai_provider_role_views.xml',
        'views/ai_model_price_views.xml',
        'views/ai_agent_views.xml',
        'views/url_whitelist_views.xml',
        'views/ai_fx_source_views.xml',
        'views/ai_skill_views.xml',
        'views/ai_operator_menus.xml',
        'views/external_server_views.xml',
        'views/res_config_settings_views.xml',
        'data/ai_agent_data.xml',
        'data/ai_agent_conversational.xml',
        'views/ai_menus.xml',
        'data/mcp_data.xml',
        'data/fx_source_data.xml',
        'data/model_price_data.xml',
        'data/fetch_cache_cron.xml',
        'data/api_result_cache_cron.xml',
        'data/ai_log_cron.xml',
        'data/journal_trash_cron.xml',
        'data/key_list_cron.xml',
        'data/safe_operation_cron.xml',
        'data/trusted_actions_system.xml',
    ],
    # qweb key removed in Odoo 17+ - QWeb templates now go in assets > web.assets_backend
    'installable': True,
    'application': True,
    'auto_install': False,

    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
}

