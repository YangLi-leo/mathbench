"""Native C++ in disposable Linux namespaces, including compilation. No host fallback."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def command():
    if sys.platform == "win32":
        return ["wsl.exe", "--exec", "python3", "-I", "scripts/proof/cpp_box.py"]
    if sys.platform.startswith("linux"):
        return [sys.executable, "-I", str(Path(__file__).resolve())]
    raise RuntimeError("Linux or WSL2 required")


def sandbox(seconds):
    local = ROOT / ".venv/isolation/usr/bin/bwrap"
    binary = str(local) if local.is_file() else shutil.which("bwrap")
    if not binary or not Path("/usr/bin/g++").is_file():
        raise RuntimeError("Need bubblewrap and g++")
    args = [
        "/usr/bin/timeout",
        "-k",
        "2",
        str(seconds),
        binary,
        "--die-with-parent",
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--new-session",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "LC_ALL",
        "C",
        "--cap-drop",
        "ALL",
    ]
    for part in ["bin", "lib", "lib64", "include", "libexec"]:
        loc = "/usr/" + part
        if os.path.isdir(loc):
            args += ["--ro-bind", loc, loc]
    for part in ["bin", "lib", "lib64"]:
        if os.path.exists("/" + part):
            args += ["--symlink", "usr/" + part, "/" + part]
    args += [
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--size",
        "402653184",
        "--tmpfs",
        "/tmp",
        "--chdir",
        "/tmp",
        "--",
        "/usr/bin/prlimit",
        "--as=1610612736",
        "--fsize=33554432",
        "--nproc=128",
        "--nofile=96",
        "--core=0",
        "--",
        "/bin/sh",
        "-c",
        SCRIPT,
    ]
    return args


SCRIPT = r"""
echo MB_BOX_READY
IFS= read -r state || exit 121
printf '%s\n' "$state" > /tmp/state
/usr/bin/g++ -std=c++20 -O2 -pipe -fmax-errors=4 -x c++ -o /tmp/program - || exit 122
exec /tmp/program </tmp/state
"""

if __name__ == "__main__":
    job = json.load(sys.stdin.buffer)
    try:
        cmd = sandbox(job["seconds"])
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(125)
    data = json.dumps(job["state"]) + "\n" + job["code"] + "\n"
    result = subprocess.run(cmd, input=data.encode(), env={"PATH": "/usr/bin:/bin"})
    sys.exit(result.returncode if result.returncode >= 0 else 128 - result.returncode)
