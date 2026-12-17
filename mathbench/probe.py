"""Probe which request options and auth headers the configured provider accepts."""

from __future__ import annotations

from . import api

VARIANTS: list[tuple[str, dict, int]] = [
    ("plain", {}, 128),
    ("thinking-budget", {"thinking": {"type": "enabled", "budget_tokens": 1024}}, 2048),
    ("thinking-adaptive", {"thinking": {"type": "adaptive"}}, 2048),
    ("thinking-adaptive-effort", {"thinking": {"type": "adaptive", "effort": "max"}}, 2048),
    ("output-config-effort", {"output_config": {"effort": "max"}}, 128),
    ("top-level-effort", {"effort": "max"}, 128),
    ("reasoning-effort", {"reasoning_effort": "max"}, 128),
]

AUTH_STYLES = ("x-api-key", "bearer", "both")

TOOL = {
    "name": "python",
    "description": "Run Python 3 code offline and return stdout/stderr.",
    "schema": {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    },
}

PING = [{"role": "user", "content": "Reply with the single word OK."}]


def _auth_sweep(client: api.Client) -> str | None:
    """Try each auth header style once; return the first one the provider accepts."""
    for style in AUTH_STYLES:
        client.auth_style = style
        client.max_tokens = 128
        client.extra_body = {}
        try:
            response = client.complete(system=None, messages=PING, tools=None)
        except api.ApiError as exc:
            print(f"  auth {style}: FAIL {str(exc)[:160]}")
            continue
        print(f"  auth {style}: OK text={response['text'][:20]!r}")
        return style
    return None


def run_probe(
    model_ref: str | None = None,
    *,
    config_path: str | None = None,
    base_url: str | None = None,
    protocol: str | None = None,
    auth_style: str | None = None,
) -> int:
    client = api.Client(
        model_ref,
        config_path=config_path,
        base_url=base_url,
        protocol=protocol,
        auth_style=auth_style,
        max_tokens=128,
        max_retries=2,
    )
    print(f"model: {client.model_ref} ({client.protocol}) {client.base_url}")
    if client.api_key:
        print("auth styles:")
        original = client.auth_style
        chosen = _auth_sweep(client)
        if chosen:
            client.auth_style = chosen
            print(f"  -> using auth style '{chosen}'")
        else:
            client.auth_style = original
            print("  -> no auth style was accepted")
    for name, extra, max_tokens in VARIANTS:
        client.max_tokens = max_tokens
        client.extra_body = extra
        try:
            response = client.complete(system=None, messages=PING, tools=None)
            print(
                f"  {name}: OK text={response['text'][:30]!r} "
                f"usage={response['usage']} thinking={'yes' if response['thinking'] else 'no'}"
            )
        except api.ApiError as exc:
            print(f"  {name}: FAIL {str(exc)[:220]}")
    client.extra_body = {}
    client.max_tokens = 512
    try:
        response = client.complete(
            system=None,
            messages=[
                {
                    "role": "user",
                    "content": "Use the python tool to compute 2+2, then report the result.",
                }
            ],
            tools=[TOOL],
        )
        print(
            f"  tools: OK calls={[c['name'] for c in response['tool_calls']]} "
            f"stop={response['stop_reason']}"
        )
    except api.ApiError as exc:
        print(f"  tools: FAIL {str(exc)[:220]}")
    return 0
