# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Import AI providers from JSON (legacy servers wizard)."""

import json
import logging

from odoo import api, models, fields, _
from odoo.exceptions import UserError

from ..utils import mcp_ui
from ..utils.compat import binary_bytes

_logger = logging.getLogger(__name__)


class ImportServersWizard(models.TransientModel):
    _name = 'ai.import.servers.wizard'
    _inherit = ['pns.operation.report.wizard']
    _description = 'Wizard to import AI Servers from JSON'

    json_file = fields.Binary(string='JSON File', required=True, attachment=True)
    filename = fields.Char(string='File name')
    replace_existing = fields.Boolean(
        string='Replace existing',
        default=True,
        help='If checked, providers with the same name will be updated. Otherwise, they will be skipped.'
    )
    def action_import(self):
        """Process the JSON file and import/update the providers."""
        self.ensure_one()
        if not self.json_file:
            raise UserError(_("Please upload a JSON file."))

        try:
            json_content = binary_bytes(self.json_file)
            json_data, extract_warnings = mcp_ui.extract_json_from_upload(json_content)
        except (ValueError, Exception) as e:
            raise UserError(_("Error reading the file: %s") % e)

        imported_count = 0
        updated_count = 0
        skipped_count = 0
        created_names = []
        updated_names = []
        skipped_names = []
        errors = []
        import_warnings = list(extract_warnings)

        server_model = self.env['ai.provider']
        model_fields = server_model._fields
        SPECIAL_KEYS = {
            'name', 'api_key', 'provider_api_key', 'router_api_key', 'is_api_key',
            'available_models', 'available_model_ids',
            'selected_model', 'model_id',
            'failovers', 'agent_provider_ids', 'failover_ids', 'role_failovers',
            'role_failover_ids', 'agent_ids',
            'usage_days', 'usage_day_ids',
        }

        for server_data in json_data:
            if not isinstance(server_data, dict):
                errors.append(_("Non-object entry skipped."))
                continue
            name = server_data.get('name') or _('(no name)')
            try:
                existing = server_model.with_context(active_test=False).search(
                    [('name', '=', server_data.get('name'))], limit=1
                )
                if existing and not self.replace_existing:
                    skipped_count += 1
                    skipped_names.append(name)
                    _logger.info("MCP: Existing server skipped: %s", name)
                    continue

                vals = {'name': name}

                old_api_key = server_data.get('is_api_key', '')
                if isinstance(old_api_key, bool):
                    old_api_key = ''
                api_key = (server_data.get('api_key')
                           or server_data.get('provider_api_key')
                           or server_data.get('router_api_key')
                           or old_api_key)
                if api_key and 'api_key' in model_fields:
                    vals['api_key'] = api_key

                for key, value in server_data.items():
                    if key in SPECIAL_KEYS:
                        continue
                    field = model_fields.get(key)
                    if field is None:
                        import_warnings.append(
                            '%s: %s' % (name, _("Unknown field '%s' skipped.") % key)
                        )
                        continue
                    if field.type in ('one2many', 'many2many', 'many2one'):
                        continue
                    if getattr(field, 'compute', None) and not getattr(field, 'store', False):
                        continue
                    if getattr(field, 'related', None):
                        continue
                    if field.type == 'selection':
                        sel = field.selection
                        if isinstance(sel, (list, tuple)) and value not in [s[0] for s in sel]:
                            import_warnings.append(
                                '%s: %s' % (name, _("Invalid value for '%s' skipped.") % key)
                            )
                            continue
                    vals[key] = value

                roles, role_warns = server_model._roles_from_portable(server_data)
                if roles is not None:
                    vals['role_ids'] = roles
                import_warnings.extend('%s: %s' % (name, w) for w in role_warns)

                with self.env.cr.savepoint():
                    target_server = existing or server_model.create(vals)
                    if existing:
                        existing.write(vals)
                if existing:
                    updated_count += 1
                    updated_names.append(name)
                else:
                    imported_count += 1
                    created_names.append(name)

                sel = server_data.get('selected_model')
                if isinstance(sel, str):
                    sel = sel.strip()
                if sel:
                    with self.env.cr.savepoint():
                        Model = self.env['ai.provider.model']
                        match = target_server.available_model_ids.filtered(
                            lambda m: m.name == sel,
                        )
                        if not match:
                            match = Model.create({
                                'name': sel,
                                'provider_id': target_server.id,
                            })
                        target_server.model_id = match[0].id

            except Exception as e:
                error_msg = "%s: %s" % (name or _('(no name)'), str(e))
                errors.append(error_msg)
                _logger.error("MCP: Error importing server: %s", error_msg)

        return self._apply_operation_result(
            view_xmlid='pns_ai_mcp.view_import_servers_result_form',
            created=imported_count,
            updated=updated_count,
            skipped=skipped_count,
            errors=errors,
            warnings=import_warnings,
            created_names=created_names,
            updated_names=updated_names,
            skipped_names=skipped_names,
        )
