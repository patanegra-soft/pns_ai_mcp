# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2026 Patanegra Soft <https://patanegra.com>
"""The error of a provider with its parts, not only its sentence."""


class ProviderHTTPError(RuntimeError):
    """What the provider answered instead of a reply.

    ``status`` is the HTTP code, ``error_type`` the provider's own word for
    it and ``detail`` its message. ``kind`` is set only when the driver
    already knows the cause (see ``utils/provider_errors.py``).
    """

    def __init__(self, message, status=None, error_type='', detail='', kind=''):
        super().__init__(message)
        self.status = status
        self.error_type = str(error_type or '')
        self.detail = str(detail or message or '')
        self.kind = kind
