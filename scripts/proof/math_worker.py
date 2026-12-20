"""Local math jobs. Checkpoints are data, never Python pickles or client paths."""

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cpp_box

from mathbench.tools import GUARD, python_executable

MODULES = set(
    ["math", "decimal", "fractions", "functools", "itertools", "operator", "collections", "random", "statistics", "mpmath", "numpy", "sympy", "sympy.matrices.normalforms", "sympy.polys.matrices", "sympy.polys.domains", "sympy.polys.matrices.normalforms", "time", "bisect", "heapq", "array", "pprint", "copy", "typing", "dataclasses", "sympy.ntheory", "sympy.ntheory.modular", "sympy.polys", "sympy.utilities.iterables", "sympy.combinatorics", "networkx", "networkx.algorithms", "networkx.generators", "scipy", "scipy.integrate", "scipy.special", "scipy.optimize", "scipy.linalg", "scipy.sparse", "scipy.spatial", "scipy.stats", "scipy.signal", "scipy.interpolate"]
)
BLOCK = set(
    ["open", "exec", "eval", "compile", "globals", "locals", "input", "breakpoint", "getattr", "setattr", "delattr", "dir", "help", "memoryview", "import_module", "system", "popen", "environ", "load", "save", "loadtxt", "savetxt", "fromfile", "tofile", "memmap", "genfromtxt", "dump", "dumps", "savefig", "show", "write", "read", "spawn", "fork", "ctypes", "cdll", "os", "sys", "subprocess", "requests", "socket", "shutil", "Path", "environ", "walk", "builtins", "print_tree", "readwrite", "io", "to_pickle", "from_pickle"]
)

SHADOW = {
    "vars",
    "dir",
    "input",
    "open",
    "help",
    "globals",
    "locals",
    "compile",
    "eval",
    "exec",
    "getattr",
    "setattr",
    "delattr",
    "breakpoint",
    "memoryview",
}


def denial(code):
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ""
    bound = {
        x.id
        for x in ast.walk(tree)
        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)
    }
    bound.update(x.arg for x in ast.walk(tree) if isinstance(x, ast.arg))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name not in MODULES:
                    return "module " + a.name
        if isinstance(node, ast.ImportFrom) and (
            node.level or node.module not in MODULES
        ):
            return "module " + str(node.module)
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in BLOCK | SHADOW
        ):
            return "restricted call " + node.func.id
        if isinstance(node, (ast.Name, ast.Attribute, ast.alias)):
            a = (
                node.id
                if isinstance(node, ast.Name)
                else node.attr
                if isinstance(node, ast.Attribute)
                else node.name
            )
            if isinstance(node, ast.Name) and a in bound and a in BLOCK | SHADOW:
                continue
            if (
                a in BLOCK | SHADOW
                or a.startswith("__")
                and a not in ("__name__", "__version__")
            ):
                return "restricted name " + a
            if isinstance(node, ast.Attribute) and (
                a.startswith("_")
                and a not in ("__name__", "__version__")
                or a.startswith(("read_", "write_", "save_", "load_"))
            ):
                return "restricted attribute " + a
            if a.startswith("_mb_"):
                return "reserved name"
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and ("__import__" in node.value or ".__" in node.value)
        ):
            return "restricted access"
    return ""


def atomic(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf8")
    tmp.replace(path)


def specs(enable_cpp):
    out = []
    for lang in ["python", "cpp"] if enable_cpp else ["python"]:
        desc = (
            "Offline Python with NumPy, SymPy, NetworkX and SciPy. Use print. No shell, network, files, dynamic code or sys. "
            "For named jobs, resume_state is None initially. Save JSON data via checkpoint(value)."
            if lang == "python"
            else "Offline isolated C++20, g++ -O2. Read one JSON line from stdin (initially null). For named jobs flush a stdout line MB_STATE followed by a space and compact JSON."
        )
        out.append(
            dict(
                name=lang,
                description=desc
                + " Optional job name enables progress snapshots (<=64 KiB each). To continue after timeout send same job with resume=true and omit code. Fresh jobs need code. Default 300s, max 1800s subject to remaining budget.",
                schema={
                    "type": "object",
                    "properties": {
                        "code": {"type": "string"},
                        "job": {"type": "string", "pattern": "^[a-zA-Z0-9_-]{1,48}$"},
                        "resume": {"type": "boolean"},
                        "seconds": {"type": "integer", "minimum": 1, "maximum": 1800},
                    },
                    "additionalProperties": False,
                },
            )
        )
    return out


def run_job(d, req):
    lang = req["lang"]
    name = req.get("job")
    resume = req.get("resume", False)
    seconds = req.get("seconds", 300)
    invalid = "Invalid call. "
    if (
        lang not in ("python", "cpp")
        or type(seconds) != int
        or not 1 <= seconds <= 1800
        or type(resume) != bool
    ):
        return invalid + "Use python or cpp with integer seconds in 1..1800."
    if name is not None and (
        not isinstance(name, str) or not re.fullmatch("[a-zA-Z0-9_-]{1,48}", name)
    ):
        return invalid + "Invalid job name."
    if resume and not name:
        return invalid + "Resume requires a job name."
    key = hashlib.sha256(json.dumps([req["role"], lang, name]).encode()).hexdigest()[
        :32
    ]
    folder = d / "snapshots" / key
    code = req.get("code")
    checkpoint = folder / "state.json"
    source = folder / "source.txt"
    state = None
    if resume:
        if not checkpoint.is_file() or not source.is_file():
            return invalid + "No saved state for this job."
        old = source.read_text(encoding="utf8")
        if code and code != old:
            return invalid + "Source changed. Use a different job name."
        code = old
        state = json.loads(checkpoint.read_bytes())
    if not isinstance(code, str) or not code.strip():
        return invalid + "Missing code."
    if len(code) > 256000:
        return invalid + "Source too large."
    if lang == "python":
        reason = denial(code)
        if reason:
            return (
                "Offline Python policy: " + reason + ". Use local math libraries only."
            )
    if name and not resume:
        if source.exists():
            return invalid + "Job already exists. Resume it or choose another name."
        folder.mkdir(parents=True, exist_ok=True)
        atomic(source, code)
        atomic(
            folder / "job.json",
            json.dumps(dict(role=req["role"], job=name, language=lang)),
        )
        atomic(checkpoint, "null")
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "LANG"}
    }
    if lang == "python":
        cwd = d / "work"
        cwd.mkdir(exist_ok=True)
        path = cwd / "compute.py"
        prelude = (
            "import json as _mb_json\n"
            + "".join(n + "=None\n" for n in sorted(SHADOW))
            + "resume_state=_mb_json.loads("
            + repr(json.dumps(state))
            + ")\n"
            "def checkpoint(value):\n print('MB_STATE '+_mb_json.dumps(value,allow_nan=False,separators=(',',':')),flush=True)\n"
        )
        atomic(path, GUARD + prelude + code)
        cmd = [python_executable(), "-I", "-X", "utf8", "-u", str(path.resolve())]
        payload = b""
    else:
        cwd = ROOT
        cmd = cpp_box.command()
        payload = json.dumps(dict(code=code, state=state, seconds=seconds)).encode()
    start = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=cwd,
        env=env,
    )
    text = bytearray()
    info = {"saved": 0, "bad": 0}

    def reader():
        with proc.stdout:
            while True:
                line = proc.stdout.readline(65538)
                if not line:
                    break
                if name and line.startswith(b"MB_STATE "):
                    try:
                        if len(line) > 65536 or not line.endswith(b"\n"):
                            raise ValueError()
                        value = json.loads(line[9:])
                        atomic(checkpoint, json.dumps(value, allow_nan=False))
                        info["saved"] += 1
                    except (ValueError, RecursionError, OSError):
                        info["bad"] += 1
                elif len(text) < 20000:
                    text.extend(line[: 20000 - len(text)])

    consumer = threading.Thread(target=reader, daemon=True)
    consumer.start()

    def feed():
        try:
            with proc.stdin:
                proc.stdin.write(payload)
        except BrokenPipeError:
            pass

    writer = threading.Thread(target=feed, daemon=True)
    writer.start()
    timeout = False
    while proc.poll() is None:
        if (
            time.monotonic() - start > seconds + (12 if lang == "cpp" else 0)
            or (d / "done").exists()
        ):
            proc.kill()
            timeout = True
            break
        time.sleep(0.1)
    proc.wait()
    consumer.join(3)
    writer.join(1)
    rc = proc.returncode
    if lang == "cpp" and rc == 124:
        timeout = True
    output = text.decode("utf8", "replace")
    if lang == "cpp" and not timeout and not output.startswith("MB_BOX_READY\n"):
        return (
            "tool_status: infrastructure_error\nC++ isolation unavailable. "
            + output[:300]
        )
    if lang == "cpp":
        output = output.removeprefix("MB_BOX_READY\n")
    result = f"exit_code: {-1 if timeout else rc}\n"
    if timeout:
        result += f"timed_out: true (limit {seconds}s)\n"
    elif lang == "cpp" and rc == 122:
        result += "compile_error: true\n"
    if name:
        result += f"job: {name}, resumed: {resume}, saved: {info['saved']}, invalid: {info['bad']}\n"
    return result + "stdout:\n" + (output or "(empty)")


def serve(d):
    while not (d / "done").exists():
        for f in d.glob("*.job"):
            dest = f.with_suffix(".out")
            if dest.exists():
                continue
            try:
                result = run_job(d, json.loads(f.read_bytes()))
            except Exception as exc:
                result = "tool_status: infrastructure_error\n" + type(exc).__name__
            atomic(dest, result)
        time.sleep(0.15)


if __name__ == "__main__":
    serve(Path(sys.argv[1]).resolve())
