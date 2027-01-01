# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Import AI agents from JSON."""

import json
import logging

from odoo import api, models, fields, _
from odoo.exceptions import UserError

from ..utils import mcp_ui
from ..utils.compat import binary_bytes
from ..utils.config_backup import AGENT_IMPORT_SKIP, AGENT_KEY_ALIASES
from ..utils.portable_io import import_vals_from_dict

_logger = logging.getLogger(__name__)


class ImportAgentsWizard(models.TransientModel):
    _name = 'ai.import.agents.wizard'
    _inherit = ['pns.operation.report.wizard']
    _description = 'Wizard to import AI Agents from JSON'

    json_file = fields.Binary(string='JSON File', required=True, attachment=True)
    filename = fields.Char(string='File name')
    replace_existing = fields.Boolean(
        string='Replace existing',
        default=True,
        help='If checked, agents with the same code will be updated (including their '
             'provider chain). Otherwise, existing agents are skipped.'
    )
    def action_import(self):
        """Process the JSON file and import/update the AI agents."""
        self.ensure_one()
        if not self.json_file:
            raise UserError(_("Please upload a JSON file."))

        try:
            json_content = binary_bytes(self.json_file)
            json_data, extract_warnings = mcp_ui.extract_json_from_upload(json_content)
        except (ValueError, Exception) as e:
            raise UserError(_("Error reading the file: %s") % e)

        Agent = self.env['ai.agent']
        Provider = self.env['ai.provider']
        Assignment = self.env['ai.agent.provider']

        imported_count = 0
        updated_count = 0
        skipped_count = 0
        created_names = []
        updated_names = []
        skipped_names = []
        missing_providers = set()
        errors = []
        warnings = list(extract_warnings)

        for agent_data in json_data:
            if not isinstance(agent_data, dict):
                errors.append(_("Non-object entry skipped."))
                continue
            code = (agent_data.get('code') or '').strip()
            if not code:
                errors.append(_("Entry without 'code' field skipped."))
                continue
            try:
                existing = Agent.with_context(active_test=False).search(
                    [('code', '=', code)], limit=1
                )
                if existing and not self.replace_existing:
                    skipped_count += 1
                    skipped_names.append(code)
                    continue

                vals, warns = import_vals_from_dict(
                    Agent, agent_data,
                    skip_fields=AGENT_IMPORT_SKIP,
                    key_aliases=AGENT_KEY_ALIASES,
                )
                warnings.extend('%s: %s' % (code, w) for w in warns)

                with self.env.cr.savepoint():
                    if existing:
                        existing.write(vals)
                        agent_rec = existing
                        if 'failovers' in agent_data:
                            Assignment.with_context(active_test=False).search(
                                [('agent_id', '=', agent_rec.id)]
                            ).unlink()
                    else:
                        agent_rec = Agent.create(dict(
                            vals, code=code, name=vals.get('name') or code,
                        ))
                if existing:
                    updated_count += 1
                    updated_names.append(code)
                else:
                    imported_count += 1
                    created_names.append(code)

                for failover_entry in agent_data.get('failovers') or []:
                    provider_name = failover_entry.get('provider')
                    provider = Provider.with_context(active_test=False).search(
                        [('name', '=', provider_name)], limit=1
                    )
                    if not provider:
                        missing_providers.add(provider_name or '?')
                        continue
                    link, warns = import_vals_from_dict(
                        Assignment, failover_entry, skip_fields={'provider'},
                    )
                    warnings.extend('%s, %s: %s' % (code, provider_name, w) for w in warns)
                    try:
                        with self.env.cr.savepoint():
                            Assignment.create(dict(
                                link, agent_id=agent_rec.id, provider_id=provider.id,
                            ))
                    except Exception as e:
                        errors.append('%s, %s: %s' % (code, provider_name, e))

            except Exception as e:
                error_msg = "%s: %s" % (code or _('No code'), str(e))
                errors.append(error_msg)
                _logger.error("MCP: Error importing agent: %s", error_msg)

        return self._apply_operation_result(
            view_xmlid='pns_ai_mcp.view_import_agents_result_form',
            created=imported_count,
            updated=updated_count,
            skipped=skipped_count,
            errors=errors,
            warnings=warnings,
            created_names=created_names,
            updated_names=updated_names,
            skipped_names=skipped_names,
            detail=', '.join(sorted(missing_providers)) if missing_providers else None,
        )
