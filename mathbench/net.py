from __future__ import annotations

import json
import time
import urllib.request

BASE = "https://mathbench.ai"
UA = (
    "mathbench-local-harness/1.0 "
    "(local benchmark runner; polite sync of CC BY 4.0 items from mathbench.ai)"
)


def get(url: str, *, retries: int = 4, timeout: int = 60) -> str:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": UA, "Accept-Language": "en"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001 - retried below
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed after {retries} tries: {last}")


def get_json(url: str):
    return json.loads(get(url))
