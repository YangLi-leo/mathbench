"""Offline Python execution tool (sympy/numpy available, network blocked)."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"

GUARD = '''\
# --- MathBench sandbox: network access is disabled ---
import socket as _mb_socket


def _mb_blocked(*args, **kwargs):
    raise RuntimeError("network access is disabled in this sandbox")


_mb_socket.socket = _mb_blocked
_mb_socket.create_connection = _mb_blocked
_mb_socket.getaddrinfo = _mb_blocked
_mb_socket.gethostbyname = _mb_blocked
_mb_socket.gethostbyname_ex = _mb_blocked
# --- end sandbox guard ---
'''


def python_executable() -> str:
    return str(VENV_PY) if VENV_PY.exists() else sys.executable


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [truncated {len(text) - limit} chars]"


def run_python(
    code: str,
    *,
    workdir: Path,
    timeout: int = 300,
    max_output: int = 20000,
) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    script = workdir / "_mb_exec.py"
    script.write_text(GUARD + code, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "LANG"}}
    env["PYTHONIOENCODING"] = "utf-8"
    started = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            [python_executable(), "-X", "utf8", "-I", str(script.resolve())],
            cwd=str(workdir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        stdout, stderr, exit_code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
        stderr = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr or b"").decode("utf-8", "replace")
        exit_code = -1
    seconds = round(time.time() - started, 2)

    parts = [f"exit_code: {exit_code}"]
    if timed_out:
        parts.append(f"timed_out: true (limit {timeout}s)")
    parts.append("stdout:")
    parts.append(_clip(stdout, max_output) if stdout.strip() else "(empty)")
    if stderr.strip():
        parts.append("stderr:")
        parts.append(_clip(stderr, max_output))
    return {
        "ok": exit_code == 0 and not timed_out,
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "seconds": seconds,
        "timed_out": timed_out,
        "text": "\n".join(parts),
    }
