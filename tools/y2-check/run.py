# SPDX-License-Identifier: GPL-2.0-or-later
"""Run offline in a disposable directory. No player or data files required."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
    raise SystemExit("Python assertions must be enabled")
if sys.argv[1:] not in ([], ["--full"]):
    raise SystemExit("Usage: python3 -B tools/y2-check/run.py [--full]")
full = len(sys.argv) > 1
here = Path(__file__).resolve().parent
root = here.parents[1]
with tempfile.TemporaryDirectory(prefix="y2-check-") as tmp:
    work = Path(tmp)
    for file in here.iterdir():
        if file.suffix in (".h", ".py", ".c") and file.name != "run.py":
            (work / file.name).write_bytes(file.read_bytes())
    def run(file, *args, **extra):
        print(file, *args, extra, flush=True)
        env = {k: v for k, v in os.environ.items() if k not in
               ("REPLACE", "REBUILD", "SHORT", "CRASH", "FAIL_WRITE", "FAIL_SYNC",
                "FAIL_RENAME", "BAD_READ", "BAD_OPEN", "BAD_SEEK", "PYTHONPATH")}
        subprocess.run([sys.executable, "-B", work / file, *args], cwd=root,
                       env=dict(env, CHECK_ROOT=str(root), **extra), check=True)
    for file in ["profile.py", "roots.py", "book_tests.py", "chapters.py", "inject.py", "build.py"]:
        run(file)
    run("test.py", "--count", "11000" if full else "20")
    if full:
        run("crash.py")
        run("crash.py", REBUILD="1")
        run("crash.py", REPLACE="1")
        run("fault.py")
