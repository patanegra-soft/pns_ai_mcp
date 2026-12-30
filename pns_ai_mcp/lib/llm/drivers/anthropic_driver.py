# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright (C) 2025-2026 Patanegra Soft <https://patanegra.com>
"""Anthropic Claude Messages API driver (OpenAI-shaped responses to the orchestrator)."""

import json
import logging
import requests
import uuid
from .base import CACHE_MARK, LLMDriver, split_system
from ..utils.errors import ProviderHTTPError
from ..utils.timeouts import LLM_HTTP_DEFAULT, LLM_HTTP_RETRY  # noqa: F401 (LLM_HTTP_RETRY available for callers)

_logger = logging.getLogger(__name__)

try:
    from odoo import _
except ImportError:
    def _(text):
        return text


def _usage_from(raw):
    """OpenAI-shaped usage from an Anthropic ``usage`` object.

    Anthropic's ``input_tokens`` leaves out what was written to and read
    from the prompt cache; ``prompt_tokens`` here is all three, so it means
    what the model read, as in the OpenAI shape.
    """
    raw = raw if isinstance(raw, dict) else {}
    written = int(raw.get('cache_creation_input_tokens') or 0)
    read = int(raw.get('cache_read_input_tokens') or 0)
    prompt = int(raw.get('input_tokens') or 0) + written + read
    completion = int(raw.get('output_tokens') or 0)
    usage = {
        'prompt_tokens': prompt,
        'completion_tokens': completion,
        'total_tokens': prompt + completion,
    }
    if read:
        usage['cached_tokens'] = read
    if written:
        usage['cache_creation_tokens'] = written
    return usage


class AnthropicDriver(LLMDriver):
    """Driver for Anthropic Claude Messages API.

    This driver handles the Anthropic-specific protocol, which differs from
    OpenAI in several critical ways. All differences are handled internally;
    the orchestrator always sees OpenAI-shaped responses.

    Authentication (different from OpenAI!)
    ----------------------------------------
    Anthropic does NOT use ``Authorization: Bearer``. Instead::

        x-api-key: <api_key>
        anthropic-version: 2023-06-01    ← mandatory, or 400 error

    Both headers are always sent. The version string is hardcoded to the
    latest stable API version.

    Endpoint
    --------
    ``POST /v1/messages`` (not ``/v1/chat/completions``)::

        https://api.anthropic.com/v1/messages          ← Anthropic direct
        https://<router>/v1/messages                   ← via AI Router

    Model listing
    -------------
    Uses the same ``GET /v1/models`` pattern as OpenAI. The ``ai.provider``
    Odoo model derives the URL by stripping ``/messages`` and appending
    ``/models``.

    Temperature quirk
    -----------------
    **Some Anthropic models reject the ``temperature`` parameter entirely**
    (HTTP 400: "temperature ... not supported / deprecated / not allowed").

    This driver includes a ``probe_temperature()`` method that sends a
    minimal 1-token request WITH temperature to detect whether the model
    accepts it. The result is cached in the Odoo ``ai.provider`` record
    as ``temperature_support = 'yes' | 'no' | 'unknown'``.

    When ``config['send_temperature']`` is ``False``, the ``temperature``
    key is omitted from the API request payload entirely.

    Message format conversion
    -------------------------
    Anthropic messages use a different structure than OpenAI:

    **OpenAI format** (what the orchestrator sends)::

        {"role": "user", "content": "Hello!"}

    **Anthropic format** (what this driver converts to)::

        {"role": "user", "content": [{"type": "text", "text": "Hello!"}]}

    The ``system`` role is extracted and sent as a top-level ``system``
    parameter (Anthropic does not accept it inside the messages array).

    Tool format conversion
    ----------------------
    OpenAI tool schema → Anthropic tool schema (different key names).
    Anthropic tool results use ``"type": "tool_result"`` blocks instead of
    OpenAI's ``"role": "tool"`` messages.

    Response normalization
    ----------------------
    Anthropic returns::

        {
            "content": [{"type": "text", "text": "Hello!"}],
            "usage": {"input_tokens": 10, "output_tokens": 5}
        }

    This driver converts it to OpenAI-shaped::

        {
            "choices": [{"message": {"role": "assistant", "content": "Hello!"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        }
    """

    endpoint_path = '/messages'

    def __init__(self):
        super().__init__()
        self.endpoint = ""
        self.protocol = "openai"
        self.api_key = ""
        self.temperature = 0.7
        self.extra_headers = {}

    def initialize(self, config):
        # The base.py LLMDriver requires us to implement this if it was abstract, though base initialize is often just `pass`. 
        # We handle config here.
        # super().initialize(config) # base initialize is abstract but empty usually, let's not call it just in case
        self.protocol = config.get("protocol", "openai")
        self.endpoint = config.get("endpoint", "")
        self.api_key = config.get("api_key", "")
        self.temperature = float(config.get("temperature", 0.7))
        # Some recent models reject `temperature`. The provider caches that
        # capability (probe) and passes it here: if False, the parameter is not sent.
        self.send_temperature = bool(config.get("send_temperature", True))
        self.extra_headers = config.get("extra_headers", {})
        self._model_name_internal = (config.get("model_name") or "").strip()
        self.context_window = int(config.get("context_window", 16384))

    @property
    def driver_name(self) -> str:
        return "AnthropicDriver"

    @property
    def model_name(self) -> str:
        return getattr(self, '_model_name_internal', '')


    def is_loaded(self) -> bool:
        return True

    def format_messages(self, messages, tools=None) -> str:
        # Not used natively since we override chat_completion
        return ""

    def generate(self, prompt, max_tokens=None, temperature=0.0, stop=None):
        # Not used natively since we override chat_completion
        return {}

    def parse_response(self, raw_response):
        # Not used natively since we override chat_completion
        return raw_response

    def models_url(self, endpoint):
        """Anthropic models URL — strips ``/messages`` instead of ``/chat/completions``.

        Example::

            https://api.anthropic.com/v1/messages  →  https://api.anthropic.com/v1/models
        """
        if not endpoint:
            return 'https://api.anthropic.com/v1/models'
        base = endpoint.rstrip('/')
        for path in ('/v1/messages', '/api/v1/chat/completions', '/v1/chat/completions', '/chat/completions'):
            if path in base:
                base = base.split(path)[0].rstrip('/')
        if base.endswith('/v1'):
            return '%s/models' % base
        return '%s/v1/models' % base

    def auth_headers(self, api_key):
        """Anthropic auth — ``x-api-key`` + ``anthropic-version`` (NOT Bearer!).

        Example::

            {'x-api-key': 'sk-ant-...', 'anthropic-version': '2023-06-01'}
        """
        headers = {}
        if api_key:
            headers['x-api-key'] = api_key
        headers['anthropic-version'] = '2023-06-01'
        return headers

    def iter_chat(self, messages, tools=None, **kwargs):
        """Yield each text piece, then the finished message."""
        return self._anthropic_chat(
            messages, tools,
            temperature=kwargs.get('temperature', self.temperature),
            tool_choice=kwargs.get('tool_choice'),
            timeout=kwargs.get('timeout', LLM_HTTP_DEFAULT),
            max_tokens=kwargs.get('max_tokens'),
            images=kwargs.get('images'),
            stream=True,
        )

    def _iter_anthropic_response(self, headers, payload, timeout):
        _logger.info("AnthropicDriver stream to %s model %s", self.endpoint, self.model_name)
        response = requests.post(
            self.endpoint, headers=headers, json=payload,
            timeout=timeout, stream=True,
        )
        if response.status_code == 400 and 'temperature' in payload:
            low = (response.text or '').lower()
            if 'temperature' in low and (
                'deprecated' in low or 'not supported' in low
                or 'unsupported' in low or 'not allowed' in low
            ):
                payload.pop('temperature', None)
                response.close()
                response = requests.post(
                    self.endpoint, headers=headers, json=payload,
                    timeout=timeout, stream=True,
                )
        if response.status_code != 200:
            error = self._http_error(response)
            response.close()
            raise error
        text = ''
        calls = {}
        counted = {}
        try:
            for raw in response.iter_lines():
                if not raw:
                    continue
                line = raw.decode('utf-8', errors='replace').strip()
                if line.startswith('data:'):
                    line = line[5:].strip()
                if not line or line == '[DONE]':
                    continue
                try:
                    chunk = json.loads(line)
                except ValueError:
                    continue
                kind = chunk.get('type')
                if kind == 'error':
                    # The reply was already open: the failure comes inside it.
                    err = chunk.get('error') or {}
                    raise ProviderHTTPError(
                        '%s: %s' % (self.endpoint, err.get('message') or 'error'),
                        error_type=err.get('type') or 'api_error',
                        detail=err.get('message'),
                    )
                if kind == 'content_block_delta':
                    delta = chunk.get('delta') or {}
                    if delta.get('type') == 'text_delta':
                        piece = delta.get('text') or ''
                        if piece:
                            text += piece
                            yield {'text': piece}
                    elif delta.get('type') == 'input_json_delta':
                        idx = chunk.get('index', 0)
                        if idx in calls:
                            calls[idx]['function']['arguments'] += delta.get('partial_json') or ''
                elif kind == 'content_block_start':
                    block = chunk.get('content_block') or {}
                    if block.get('type') == 'tool_use':
                        idx = chunk.get('index', 0)
                        calls[idx] = {
                            'id': block.get('id') or '',
                            'type': 'function',
                            'function': {
                                'name': block.get('name') or '',
                                'arguments': '',
                            },
                        }
                elif kind in ('message_start', 'message_delta'):
                    got = (
                        (chunk.get('message') or {}).get('usage')
                        if kind == 'message_start' else chunk.get('usage')
                    ) or {}
                    counted.update({k: v for k, v in got.items() if v})
        finally:
            response.close()
        message = {'role': 'assistant', 'content': text}
        if calls:
            message['tool_calls'] = [calls[i] for i in sorted(calls)]
        usage = _usage_from(counted) if counted else {}
        yield {'done': True, 'message': message, 'usage': usage}

    def chat_completion(self, messages, tools=None, **kwargs):
        temp = kwargs.get('temperature', self.temperature)
        tool_choice = kwargs.get('tool_choice')
        timeout = kwargs.get('timeout', LLM_HTTP_DEFAULT)
        return self._anthropic_chat(
            messages, tools,
            temperature=temp, tool_choice=tool_choice, timeout=timeout,
            max_tokens=kwargs.get('max_tokens'),
            images=kwargs.get('images'),
            json_schema=kwargs.get('json_schema'),
            disable_thinking=bool(kwargs.get('disable_thinking')),
        )

    def _user_blocks(self, content):
        """Text and images in this protocol's message blocks."""
        blocks = []
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get('type') == 'image_url':
                    url = (part.get('image_url') or {}).get('url') or ''
                    media, data = self.split_image(url)
                    blocks.append({
                        'type': 'image',
                        'source': {
                            'type': 'base64',
                            'media_type': media,
                            'data': data,
                        },
                    })
                    continue
                text = part.get('text') if isinstance(part, dict) else str(part)
                if text and str(text).strip():
                    blocks.append({'type': 'text', 'text': str(text)})
            return blocks
        if isinstance(content, str) and content.strip():
            blocks.append({'type': 'text', 'text': content})
        return blocks

    def probe_temperature(self, timeout=15):
        """Minimal probe: does this model accept the `temperature` parameter?

        Sends a 1-token request with `temperature`. Returns:
          • True  -> the model accepts temperature (HTTP 200).
          • False -> the model rejects it (HTTP 400 'temperature ... deprecated/
                     not supported/unsupported/not allowed').
        For any other failure (credentials, invalid model, network) it raises
        RuntimeError with the real message, so the caller can tell it apart
        from a probe verdict.
        """
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        headers.update(self.extra_headers or {})
        headers = {k: v for k, v in headers.items() if v is not None}
        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": [{"type": "text", "text": "ping"}]}],
            "max_tokens": 1,
            "temperature": self.temperature if self.temperature is not None else 0.0,
        }
        response = requests.post(self.endpoint, headers=headers, json=payload, timeout=timeout)
        if response.status_code == 200:
            return True
        text = (response.text or "").lower()
        if response.status_code == 400 and "temperature" in text and (
            "deprecated" in text
            or "not supported" in text
            or "unsupported" in text
            or "not allowed" in text
        ):
            return False
        # Another error: extract Anthropic's real message and raise it again.
        err_msg = response.text
        try:
            body = response.json()
            if isinstance(body, dict):
                err = body.get("error", body)
                if isinstance(err, dict):
                    err_msg = err.get("message") or response.text
        except Exception:
            pass
        raise RuntimeError("HTTP %s: %s" % (response.status_code, err_msg))

    def _anthropic_chat(
        self, messages, tools, temperature=None, tool_choice=None,
        timeout=LLM_HTTP_DEFAULT, max_tokens=None, images=None,
        stream=False, json_schema=None, disable_thinking=False,
    ):
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "anthropic-beta": "prompt-caching-2024-07-31"
        }
        headers.update(self.extra_headers)
        headers = {k: v for k, v in headers.items() if v is not None}
        
        # Anthropic separates system prompt (built below with split_system)
        anthropic_messages = []
        for msg in messages:
            role = msg.get("role")
            if role == "system":
                continue
            elif role == "user":
                content = msg.get("content", "")
                blocks = self._user_blocks(content)
                if not blocks:
                    continue
                if anthropic_messages and anthropic_messages[-1]["role"] == "user":
                    anthropic_messages[-1]["content"].extend(blocks)
                else:
                    anthropic_messages.append({"role": "user", "content": blocks})
            elif role == "assistant":
                content_blocks = []
                content = msg.get("content", "")
                if content:
                    content_blocks.append({"type": "text", "text": str(content)})
                
                if msg.get("tool_calls"):
                    for tc in msg.get("tool_calls"):
                        if tc.get("type") == "function":
                            fn = tc.get("function", {})
                            import json
                            args_str = fn.get("arguments", "{}")
                            try:
                                input_dict = json.loads(args_str)
                            except:
                                input_dict = {}
                            content_blocks.append({
                                "type": "tool_use",
                                "id": tc.get("id"),
                                "name": fn.get("name"),
                                "input": input_dict
                            })
                # Anthropic rejects text blocks with only whitespace — only add text block if
                # content is non-empty and non-whitespace. If no content and no tool_calls,
                # skip this assistant turn entirely (avoids invalid empty text blocks in history).
                if not content_blocks:
                    continue
                    
                anthropic_messages.append({"role": "assistant", "content": content_blocks})
            elif role == "tool":
                tool_result_content = msg.get("content", "")
                tool_call_id = msg.get("tool_call_id", "")
                
                # Tool content may come as an MCP list: [{"type": "text", "text": "..."}]
                # Extract text from it to get a plain string for Anthropic's tool_result block
                if isinstance(tool_result_content, list):
                    extracted = ""
                    for item in tool_result_content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            extracted += item.get("text", "")
                        else:
                            extracted += str(item)
                    tool_result_content = extracted or " "
                else:
                    tool_result_content = str(tool_result_content) if tool_result_content else " "
                
                block = {
                    "type": "tool_result",
                    "tool_use_id": tool_call_id,
                    "content": str(tool_result_content)
                }
                
                if anthropic_messages and anthropic_messages[-1]["role"] == "user":
                    anthropic_messages[-1]["content"].append(block)
                else:
                    anthropic_messages.append({"role": "user", "content": [block]})
                
        shots = [img for img in (images or []) if img]
        if shots:
            extra = []
            for img in shots:
                media, data = self.split_image(
                    img if str(img).startswith('data:') else (
                        'data:image/png;base64,%s' % img
                    )
                )
                extra.append({
                    'type': 'image',
                    'source': {
                        'type': 'base64',
                        'media_type': media,
                        'data': data,
                    },
                })
            if anthropic_messages and anthropic_messages[-1]['role'] == 'user':
                anthropic_messages[-1]['content'].extend(extra)
            else:
                anthropic_messages.append({'role': 'user', 'content': extra})

        payload = {
            "model": self.model_name,
            "messages": anthropic_messages,
            "max_tokens": int(max_tokens or 4096),
        }
        if getattr(self, "send_temperature", True):
            payload["temperature"] = temperature if temperature is not None else self.temperature
        stable, rest, _others = split_system(messages)
        system_blocks = []
        if stable.strip():
            system_blocks.append({
                "type": "text",
                "text": stable,
                "cache_control": dict(CACHE_MARK),
            })
        if rest.strip():
            system_blocks.append({"type": "text", "text": rest.strip()})
            if len(system_blocks) == 1:
                system_blocks[0]["cache_control"] = dict(CACHE_MARK)
        if system_blocks:
            payload["system"] = system_blocks
        if anthropic_messages and anthropic_messages[-1]["role"] == "user":
            last = anthropic_messages[-1]["content"]
            if last and last[-1].get("type") in ("text", "tool_result"):
                last[-1] = dict(last[-1], cache_control=dict(CACHE_MARK))

        if tools:
            anthropic_tools = []
            for t in tools:
                # Support TWO formats:
                # 1. OpenAI-wrapped: {"type": "function", "function": {"name": ..., "parameters": ...}}
                # 2. Raw MCP format: {"name": ..., "description": ..., "inputSchema": {...}}
                # LocalMCPClient.list_tools() returns format #2.
                if t.get("type") == "function":
                    fn = t.get("function", {})
                    params = fn.get("parameters") or {"type": "object", "properties": {}}
                    if not isinstance(params, dict):
                        params = {"type": "object", "properties": {}}
                    anthropic_tools.append({
                        "name": fn.get("name"),
                        "description": fn.get("description") or "",
                        "input_schema": params
                    })
                elif t.get("name"):
                    # Raw MCP format: {name, description, inputSchema}
                    params = t.get("inputSchema") or t.get("parameters") or {"type": "object", "properties": {}}
                    if not isinstance(params, dict):
                        params = {"type": "object", "properties": {}}
                    anthropic_tools.append({
                        "name": t.get("name"),
                        "description": t.get("description") or "",
                        "input_schema": params
                    })
            
            # Only set tools and tool_choice if list is actually non-empty.
            # Anthropic rejects tool_choice when tools = []
            if anthropic_tools:
                payload["tools"] = anthropic_tools
                if tool_choice:
                    if tool_choice == "required":
                        payload["tool_choice"] = {"type": "any"}
                    elif tool_choice == "auto":
                        payload["tool_choice"] = {"type": "auto"}
                    elif isinstance(tool_choice, dict) and "function" in tool_choice:
                        payload["tool_choice"] = {"type": "tool", "name": tool_choice["function"]["name"]}
            
        if json_schema:
            payload['output_config'] = {
                'format': {'type': 'json_schema', 'schema': json_schema},
            }
        if disable_thinking:
            payload['thinking'] = {'type': 'disabled'}

        if stream:
            payload['stream'] = True
            return self._iter_anthropic_response(headers, payload, timeout)

        _logger.info("AnthropicDriver request to %s model %s", self.endpoint, self.model_name)
        response = requests.post(self.endpoint, headers=headers, json=payload, timeout=timeout)

        # Some recent models (e.g. reasoning ones) reject the `temperature`
        # parameter. Instead of hardcoding which models support it, we detect the
        # rejection and retry once without that field (model-agnostic).
        if response.status_code == 400 and "temperature" in payload:
            _retry_text = (response.text or "").lower()
            if "temperature" in _retry_text and (
                "deprecated" in _retry_text
                or "not supported" in _retry_text
                or "unsupported" in _retry_text
                or "not allowed" in _retry_text
            ):
                _logger.warning(
                    "AnthropicDriver: model %s rejects 'temperature'; retrying without that parameter",
                    self.model_name,
                )
                payload.pop("temperature", None)
                response = requests.post(self.endpoint, headers=headers, json=payload, timeout=timeout)

        if (
            response.status_code == 400 and 'thinking' in payload
            and 'thinking' in (response.text or '').lower()
        ):
            # This model does not let its thinking be turned off: keep it short.
            payload.pop('thinking')
            payload.setdefault('output_config', {})['effort'] = 'low'
            response = requests.post(self.endpoint, headers=headers, json=payload, timeout=timeout)

        if response.status_code != 200:
            raise self._http_error(response)

        data = response.json()
        
        # Translate back to OpenAI format so standard parser works
        return self._translate_anthropic_to_openai(data)

    def _http_error(self, response):
        """Anthropic's own error instead of an opaque «400 Bad Request».

        Shape: ``{"type":"error","error":{"type":"invalid_request_error","message":".."}}``.
        """
        err_type = ""
        err_msg = response.text
        try:
            err_body = response.json()
        except Exception:
            err_body = None
        if isinstance(err_body, dict):
            err = err_body.get("error", err_body)
            if isinstance(err, dict):
                err_type = err.get("type", "") or ""
                err_msg = err.get("message") or response.text
            elif isinstance(err, str):
                err_msg = err or response.text
        status = response.status_code
        _logger.error(
            "AnthropicDriver HTTP %s from %s (model %s): %s",
            status, self.endpoint, self.model_name, err_msg,
        )
        said = {'status': status, 'error_type': err_type, 'detail': err_msg}
        low_text = (err_msg or "").lower()

        # Billing/credit issues are reported by Anthropic as a 400, which is
        # confusing. Give an actionable hint pointing to the account, not the config.
        if "credit balance" in low_text or "billing" in low_text:
            return ProviderHTTPError(_(
                "Anthropic: the account does not have enough credit. "
                "Check Plans & Billing at console.anthropic.com (the API key is valid). "
                "Detail: %s"
            ) % err_msg, kind='credit', **said)

        # Invalid/deprecated model
        if status == 400 and (
            "model" in low_text and ("not found" in low_text or "does not exist" in low_text)
            or (err_type == "invalid_request_error" and self.model_name
                and self.model_name in (err_msg or ""))
        ):
            return ProviderHTTPError(_(
                "Model '%s' is not valid or not available in Anthropic. "
                "Update the provider in Odoo. Detail: %s"
            ) % (self.model_name, err_msg), kind='model', **said)

        return ProviderHTTPError(
            "HTTP %s from %s: %s" % (status, self.endpoint, err_msg), **said
        )

    def _translate_anthropic_to_openai(self, data):
        """Translates Anthropic response to standard OpenAI format"""
        role = data.get("role", "assistant")
        content = ""
        tool_calls = []
        
        for block in data.get("content", []):
            if block.get("type") == "text":
                content += block.get("text", "")
            elif block.get("type") == "tool_use":
                tool_calls.append({
                    "id": block.get("id"),
                    "type": "function",
                    "function": {
                        "name": block.get("name"),
                        "arguments": json.dumps(block.get("input", {}))
                    }
                })
                
        message = {"role": role, "content": content}
        if tool_calls:
            message["tool_calls"] = tool_calls
            
        return {
            "id": data.get("id", str(uuid.uuid4())),
            "model": data.get("model", self.model_name),
            "choices": [{
                "index": 0,
                "message": message,
                "finish_reason": "tool_calls" if tool_calls else "stop"
            }],
            "usage": _usage_from(data.get("usage")),
        }
