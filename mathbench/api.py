"""Chat client with tool support for the providers in config.yaml.

Supports the Anthropic Messages protocol and OpenAI Chat Completions. The
Gemini protocol is not implemented for tool loops.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from http.client import IncompleteRead
from pathlib import Path
from typing import Any

import yaml

NPM_TO_PROTOCOL = {
    "@ai-sdk/anthropic": "anthropic",
    "@ai-sdk/openai": "chat-completions",
    "@ai-sdk/google": "gemini",
}

RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class ApiError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str | None = None):
        super().__init__(message)
        self.status = status
        self.body = body


def default_config_path() -> Path:
    base = os.environ.get("MINIMAX_DATA_DIR") or os.environ.get("__MAVIS_PARENT_DATA_DIR")
    root = Path(base) if base else Path.home() / ".minimax"
    return root / "config.yaml"


class Client:
    def __init__(
        self,
        model_ref: str | None = None,
        *,
        config_path: str | Path | None = None,
        base_url: str | None = None,
        protocol: str | None = None,
        max_tokens: int | None = None,
        thinking_budget: int | None = None,
        extra_body: dict | None = None,
        auth_style: str | None = None,
        timeout: float = 900.0,
        max_retries: int = 6,
        env_prefix: str = "MB_",
    ) -> None:
        """Resolve provider settings.

        Precedence: explicit arguments > prefixed environment variables > config.yaml.
        API keys come from the environment or config.yaml. The prefix lets a caller
        configure an independent client without inheriting the solver's endpoint or key.
        """
        self.config_path = Path(config_path) if config_path else default_config_path()
        self.config: dict = {}
        if self.config_path.exists():
            try:
                self.config = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError):
                raise ApiError(f"could not read provider config: {self.config_path}") from None
            if not isinstance(self.config, dict):
                raise ApiError("provider config must be a mapping")

        base_override = base_url or os.environ.get(f"{env_prefix}BASE_URL")
        key_override = os.environ.get(f"{env_prefix}API_KEY")
        protocol_override = protocol or os.environ.get(f"{env_prefix}PROTOCOL")
        self.model_ref = model_ref or os.environ.get(f"{env_prefix}MODEL") or self.config.get("defaultModel")
        if not self.model_ref:
            raise ApiError(f"no model given (and no defaultModel in config, no {env_prefix}MODEL)")

        if "/" in self.model_ref:
            provider_id, _, model_id = self.model_ref.partition("/")
        elif base_override:
            provider_id, model_id = "custom", self.model_ref
            self.model_ref = f"custom/{model_id}"
        else:
            raise ApiError(
                f"model '{self.model_ref}' has no provider prefix; use provider/model or "
                f"set {env_prefix}BASE_URL"
            )

        providers = self.config.get("provider", {}) or {}
        pconf = providers.get(provider_id) or {}
        mconf = (pconf.get("models") or {}).get(model_id, {}) or {}
        self.provider_id = provider_id
        self.model_id = model_id
        self.pconf = pconf
        self.mconf = mconf
        self.protocol = protocol_override or NPM_TO_PROTOCOL.get(
            pconf.get("npm", ""), "chat-completions"
        )
        style = (auth_style or os.environ.get(f"{env_prefix}AUTH_STYLE") or "").strip().lower()
        if style not in {"", "x-api-key", "bearer", "both"}:
            raise ApiError(f"unknown auth style '{style}' (use x-api-key, bearer or both)")
        self.auth_style = style or ("x-api-key" if self.protocol == "anthropic" else "bearer")
        options = pconf.get("options", {}) or {}
        self.base_url = (base_override or options.get("baseURL") or "").rstrip("/")
        if not self.base_url:
            raise ApiError(
                f"no base URL: set {env_prefix}BASE_URL or configure a provider"
            )
        self.api_key = key_override or options.get("apiKey") or ""
        self.extra_headers = dict(options.get("headers") or {})
        self.extra_headers.update(mconf.get("headers") or {})
        limit = mconf.get("limit") or {}
        self.context_window = limit.get("context")
        self.max_tokens = max_tokens or limit.get("output") or 32000
        self.thinking_budget = thinking_budget
        self.extra_body = extra_body or {}
        self.timeout = timeout
        self.max_retries = max_retries
        self.retries = 0
        self.requests = 0

    # -- public ---------------------------------------------------------------
    def complete(
        self, *, system: str | None, messages: list[dict], tools: list[dict] | None
    ) -> dict:
        if self.protocol == "anthropic":
            return self._anthropic(system, messages, tools)
        if self.protocol == "chat-completions":
            return self._openai(system, messages, tools)
        raise ApiError(
            f"protocol '{self.protocol}' is not supported for tool loops; "
            "use an Anthropic- or OpenAI-compatible provider"
        )

    def tool_result_messages(self, results: list[dict]) -> list[dict]:
        """Messages carrying tool outputs. Each result: {id, text, is_error}."""
        if self.protocol == "anthropic":
            return [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": r["id"],
                            "content": r["text"],
                            "is_error": bool(r.get("is_error")),
                        }
                        for r in results
                    ],
                }
            ]
        return [
            {
                "role": "tool",
                "tool_call_id": r["id"],
                "content": r["text"],
            }
            for r in results
        ]

    # -- protocols ------------------------------------------------------------
    def _anthropic(self, system, messages, tools) -> dict:
        body: dict[str, Any] = {
            "model": self.model_id,
            "max_tokens": self.max_tokens,
            "messages": messages,
        }
        if system:
            body["system"] = system
        if tools:
            body["tools"] = [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "input_schema": t["schema"],
                }
                for t in tools
            ]
        if self.thinking_budget:
            budget = min(self.thinking_budget, max(1024, self.max_tokens - 1024))
            body["thinking"] = {"type": "enabled", "budget_tokens": budget}
        body.update(self.extra_body)

        headers = {
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        headers.update(self.extra_headers)
        if self.api_key:
            if self.auth_style in {"x-api-key", "both"}:
                headers["x-api-key"] = self.api_key
            if self.auth_style in {"bearer", "both"}:
                headers["Authorization"] = f"Bearer {self.api_key}"

        data = self._post(f"{self.base_url}/messages", headers, body)
        content = data.get("content") or []
        usage = data.get("usage") or {}
        return {
            "text": "".join(b.get("text", "") for b in content if b.get("type") == "text"),
            "thinking": "".join(
                b.get("thinking", "") for b in content if b.get("type") == "thinking"
            ),
            "tool_calls": [
                {"id": b.get("id"), "name": b.get("name"), "input": b.get("input") or {}}
                for b in content
                if b.get("type") == "tool_use"
            ],
            "stop_reason": data.get("stop_reason"),
            "assistant_message": {"role": "assistant", "content": content},
            "usage": {
                "input_tokens": usage.get("input_tokens") or 0,
                "output_tokens": usage.get("output_tokens") or 0,
                "cache_read_tokens": usage.get("cache_read_input_tokens") or 0,
                "cache_write_tokens": usage.get("cache_creation_input_tokens") or 0,
            },
            "model": data.get("model"),
        }

    def _openai(self, system, messages, tools) -> dict:
        chat: list[dict] = []
        if system:
            chat.append({"role": "system", "content": system})
        chat.extend(messages)
        body: dict[str, Any] = {
            "model": self.model_id,
            "max_tokens": self.max_tokens,
            "messages": chat,
        }
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": t["schema"],
                    },
                }
                for t in tools
            ]
        body.update(self.extra_body)

        headers = {"Content-Type": "application/json"}
        headers.update(self.extra_headers)
        if self.api_key:
            if self.auth_style in {"bearer", "both"}:
                headers["Authorization"] = f"Bearer {self.api_key}"
            if self.auth_style in {"x-api-key", "both"}:
                headers["x-api-key"] = self.api_key

        data = self._post(f"{self.base_url}/chat/completions", headers, body)
        choices = data.get("choices") or []
        if not choices:
            raise ApiError(f"no choices in response: {json.dumps(data)[:500]}", body=json.dumps(data))
        message = choices[0].get("message") or {}
        usage = data.get("usage") or {}
        tool_calls = []
        for call in message.get("tool_calls") or []:
            fn = call.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError:
                args = {"_raw_arguments": raw_args}
            tool_calls.append({"id": call.get("id"), "name": fn.get("name"), "input": args})
        return {
            "text": message.get("content") or "",
            "thinking": "",
            "tool_calls": tool_calls,
            "stop_reason": choices[0].get("finish_reason"),
            "assistant_message": message,
            "usage": {
                "input_tokens": usage.get("prompt_tokens") or 0,
                "output_tokens": usage.get("completion_tokens") or 0,
                "cache_read_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
                "cache_write_tokens": 0,
            },
            "model": data.get("model"),
        }

    # -- transport ------------------------------------------------------------
    def _post(self, url: str, headers: dict, body: dict) -> dict:
        payload = json.dumps(body).encode("utf-8")
        last: Exception | None = None
        for attempt in range(self.max_retries):
            request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
            self.requests += 1
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8", "replace")
                return json.loads(raw)
            except urllib.error.HTTPError as exc:
                text = exc.read().decode("utf-8", "replace") if exc.fp else ""
                if exc.code in RETRY_STATUS and attempt < self.max_retries - 1:
                    delay = min(60.0, 2.0 * (2**attempt))
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    if retry_after and retry_after.isdigit():
                        delay = max(delay, min(120.0, float(retry_after)))
                    self.retries += 1
                    time.sleep(delay)
                    last = ApiError(f"HTTP {exc.code}: {text[:500]}", exc.code, text)
                    continue
                raise ApiError(f"HTTP {exc.code}: {text[:2000]}", exc.code, text) from exc
            except (urllib.error.URLError, TimeoutError, ConnectionError, IncompleteRead, json.JSONDecodeError) as exc:
                if attempt < self.max_retries - 1:
                    self.retries += 1
                    time.sleep(min(60.0, 2.0 * (2**attempt)))
                    last = exc
                    continue
                raise ApiError(f"request failed: {exc}") from exc
        raise ApiError(f"request failed after {self.max_retries} attempts: {last}")
