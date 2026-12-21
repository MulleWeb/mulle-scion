#!/usr/bin/env python3
"""Run the mulle-scion test suite from test/ against a built executable."""

import difflib
import os
import pathlib
import subprocess
import sys


root = pathlib.Path(__file__).resolve().parents[2] / "test"
exe = pathlib.Path(sys.argv[1]).resolve()
env = dict(os.environ)


def find_up(start, name):
    d = start.resolve()
    while True:
        p = d / name
        if p.is_file():
            return p
        if d == root.resolve() or d.parent == d:
            return None
        d = d.parent


def expected(dir_, base, kind):
    p = dir_ / (base + "." + kind)
    if p.is_file():
        return p
    p = dir_ / "expect" / (base + "." + kind)
    if p.is_file():
        return p
    p = dir_ / ("default." + kind)
    if p.is_file():
        return p
    return None


def norm(data):
    return data.replace(b"\r\n", b"\n")


def run(args, stdin=b""):
    return subprocess.run(
        [str(exe)] + args,
        cwd=str(root),
        input=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        timeout=30,
    )


failures = []

# README smoke tests.
p = run(["-", "args", "-", "VALUE=VfL Bochum 1848"], b"***{{ VALUE }}***\n")
if p.returncode != 0 or norm(p.stdout) != b"***VfL Bochum 1848***\n":
    failures.append(("README smoke test", f"rc={p.returncode}", p.stdout, p.stderr))

p = run(["-", "none", "-", "VfL Bochum 1848"], b"***{{ __ARGV__[ 0]}}***\n")
if p.returncode != 0 or norm(p.stdout) != b"***VfL Bochum 1848***\n":
    failures.append(("__ARGV__ smoke test", f"rc={p.returncode}", p.stdout, p.stderr))

tests = []
for dirpath, dirnames, filenames in os.walk(root):
    dirnames[:] = sorted(
        d for d in dirnames if not d.startswith("_") and not d.startswith(".")
    )
    d = pathlib.Path(dirpath)
    for f in sorted(filenames):
        if f.startswith("_"):
            continue
        if f.endswith(".scion"):
            tests.append(d / f)

for tmpl in tests:
    d = tmpl.parent
    base = tmpl.name[: -len(".scion")]
    plist = find_up(d, base + ".plist")
    if plist is None:
        plist = find_up(d, "default.plist")
    plistarg = "none" if plist is None else pathlib.Path(os.path.relpath(plist, d)).as_posix()
    stdin = d / (base + ".stdin")
    if not stdin.is_file():
        stdin = d / "provide" / (base + ".stdin")
    if not stdin.is_file():
        stdin = d / "default.stdin"
    if not stdin.is_file():
        stdin = None
    outexp = expected(d, base, "stdout")
    errexp = expected(d, base, "stderr")
    errors = d / (base + ".errors")
    stdin_data = stdin.read_bytes() if stdin else b""
    try:
        p = subprocess.run(
            [str(exe), tmpl.name, plistarg],
            cwd=str(d),
            input=stdin_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        failures.append((str(tmpl.relative_to(root)), "TIMEOUT", b"", b""))
        continue
    rel = tmpl.relative_to(root)
    if errors.is_file():
        if p.returncode == 0:
            failures.append((str(rel), "EXPECTED FAILURE but rc=0", p.stdout, p.stderr))
            continue
        etext = p.stderr.decode("utf-8", "replace")
        missing = [l for l in errors.read_text(encoding="utf-8").splitlines() if l and l not in etext]
        if missing:
            failures.append((str(rel), "MISSING ERROR TEXT: " + repr(missing), p.stdout, p.stderr))
        continue
    if p.returncode != 0:
        failures.append((str(rel), f"rc={p.returncode}", p.stdout, p.stderr))
        continue
    if outexp:
        actual = norm(p.stdout)
        exp = norm(outexp.read_bytes())
        if actual != exp:
            diff = "\n".join(
                difflib.unified_diff(
                    exp.decode("utf-8", "replace").splitlines(),
                    actual.decode("utf-8", "replace").splitlines(),
                    fromfile="expect",
                    tofile="actual",
                    lineterm="",
                )
            )
            failures.append((str(rel), "STDOUT MISMATCH\n" + diff, p.stdout, p.stderr))
            continue
    if errexp:
        actual = norm(p.stderr)
        exp = norm(errexp.read_bytes())
        if actual != exp:
            failures.append((str(rel), "STDERR MISMATCH", p.stdout, p.stderr))
            continue

print(f"Ran {len(tests)} template tests plus 2 smoke tests, {len(failures)} failures")
for name, msg, out, err in failures[:30]:
    print("FAIL", name, msg)
    if err:
        print("  STDERR:", err.decode("utf-8", "replace")[:2000].replace("\n", "\n    "))

sys.exit(1 if failures else 0)
