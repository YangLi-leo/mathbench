"""Stateless adapters. Only operator-supplied configuration selects endpoints or commands."""

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from urllib.parse import urlsplit

HTTP = {"chat-completions": "chat/completions", "responses": "responses", "anthropic": "messages"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def endpoint(base, kind):
    url = urlsplit(base)
    if not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Invalid base URL")
    if url.scheme != "https" and not (
        url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost", "::1"}
    ):
        raise ValueError("Use HTTPS or a loopback HTTP endpoint")
    return base.rstrip("/") + "/" + HTTP[kind]


def decode(text):
    if not isinstance(text, str):
        raise ValueError("Expected a JSON response")
    text = text.strip()
    fence = re.fullmatch(r"\x60{3}(?:json)?\s*(.*?)\s*\x60{3}", text, re.S)
    return json.loads(fence[1] if fence else text)


def request_payload(spec, task):
    kind = spec["type"]
    options = spec.get("options", {})
    if not isinstance(options, dict) or options.keys() & {
        "model",
        "messages",
        "system",
        "input",
        "instructions",
        "stream",
        "tools",
        "api_key",
        "authorization",
    }:
        raise ValueError("Invalid or reserved generation options")
    user = json.dumps({k: v for k, v in task.items() if k != "instructions"}, ensure_ascii=False)
    system = task["instructions"]
    msg = {"role": "user", "content": user}
    body = dict(options, model=spec["model"])
    if kind == "responses":
        body.update(instructions=system, input=user)
    elif kind == "anthropic":
        body.update(system=system, messages=[msg])
        body.setdefault("max_tokens", 8192)
    else:
        body["messages"] = [{"role": "system", "content": system}, msg]
    return body


def parse_response(kind, obj):
    if obj.get("error"):
        raise ValueError("Provider reported an error")
    if kind == "chat-completions":
        choice = obj["choices"][0]
        if choice.get("finish_reason") not in (None, "stop"):
            raise ValueError("Incomplete completion")
        text = choice["message"]["content"]
    elif kind == "anthropic":
        if obj.get("stop_reason") not in (None, "end_turn", "stop_sequence"):
            raise ValueError("Incomplete message")
        text = "".join(x["text"] for x in obj["content"] if x["type"] == "text")
    else:
        if obj.get("status") != "completed":
            raise ValueError("Incomplete response")
        text = "".join(
            c["text"]
            for x in obj["output"]
            if x.get("type") == "message"
            for c in x["content"]
            if c.get("type") == "output_text"
        )
    # Keep only numerical counters, never the raw provider payload.
    usage = {
        k: v
        for k, v in (obj.get("usage") or {}).items()
        if k
        in ("prompt_tokens", "completion_tokens", "input_tokens", "output_tokens", "total_tokens")
        and type(v) is int
    }
    return decode(text), usage


def call(spec, task):
    kind = spec["type"]
    timeout = spec.get("timeout", 600)
    if kind == "command":
        argv = spec["argv"]
        if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
            raise ValueError("argv must be a non-empty string array")
        if argv[0].lower().endswith((".bat", ".cmd")):
            raise ValueError("Use a direct executable, not a shell script on Windows")
        keys = [
            "PATH",
            "HOME",
            "LANG",
            "SYSTEMROOT",
            "TEMP",
            "TMP",
            "USERPROFILE",
            *spec.get("pass_env", []),
        ]
        env = {k: os.environ[k] for k in keys if k in os.environ}
        try:
            result = subprocess.run(
                argv,
                check=False,
                input=json.dumps(task, ensure_ascii=False).encode(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                shell=False,
                env=env,
            )
        except subprocess.TimeoutExpired:
            raise ValueError("Agent command timed out") from None
        if result.returncode:
            raise ValueError(f"Agent command exited with status {result.returncode}")
        return decode(result.stdout.decode("utf-8-sig")), {}
    if kind not in HTTP:
        raise ValueError("Unknown adapter")
    url = endpoint(spec["base_url"], kind)
    headers = {"Content-Type": "application/json"}
    if kind == "anthropic":
        headers["anthropic-version"] = spec.get("version", "2023-06-01")
    if spec.get("key_env"):
        token = os.environ.get(spec["key_env"])
        if not token:
            raise ValueError(f"Missing environment variable {spec['key_env']}")
        if kind == "anthropic":
            headers["x-api-key"] = token
        else:
            headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(
        url, headers=headers, data=json.dumps(request_payload(spec, task)).encode()
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            return parse_response(kind, json.load(response))
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Provider HTTP {exc.code}") from None


def env_config():
    """Do not inherit a shared key when a role points to a different endpoint."""
    shared = os.getenv("QL_BASE_URL")
    result = {}
    for role in (
        "reader",
        "designer",
        "critic",
        "author",
        "reviewer",
        "verifier",
        "calculator",
        "crosschecker",
    ):
        prefix = "QL_" + role.upper() + "_"
        base = os.getenv(prefix + "BASE_URL", shared)
        model = os.getenv(prefix + "MODEL", os.getenv("QL_MODEL"))
        if base and model:
            spec = dict(
                type=os.getenv(prefix + "PROTOCOL", os.getenv("QL_PROTOCOL", "chat-completions")),
                model=model,
                base_url=base,
            )
            if os.getenv(prefix + "API_KEY"):
                spec["key_env"] = prefix + "API_KEY"
            elif base == shared and os.getenv("QL_API_KEY"):
                spec["key_env"] = "QL_API_KEY"
            result[role] = spec
    return result
