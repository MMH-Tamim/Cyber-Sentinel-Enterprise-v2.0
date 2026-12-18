"""Run the release validation gate for Cyber Sentinel Enterprise v2.0."""
from __future__ import annotations

import argparse
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(label: str, command: list[str], *, optional: bool = False, strict: bool = False) -> bool:
    print(f"\n== {label} ==", flush=True)
    executable = shutil.which(command[0]) if command[0] != sys.executable else sys.executable
    if executable is None:
        message = f"Tool not found: {command[0]}"
        if optional:
            print(f"WARNING: {message}; optional check skipped.", flush=True)
            return not strict
        print(f"FAILED: {message}", flush=True)
        return False
    if optional and command[0] == sys.executable and "-m" in command:
        module_name = command[command.index("-m") + 1]
        if importlib.util.find_spec(module_name) is None:
            print(f"WARNING: Optional module '{module_name}' is not installed; check skipped.", flush=True)
            return not strict
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode:
        print(f"FAILED: {label} (exit {result.returncode})", flush=True)
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Cyber Sentinel Enterprise v2.0 before packaging.")
    parser.add_argument("--strict", action="store_true", help="Require optional lint/security tools to be installed.")
    args = parser.parse_args()
    checks = [
        ("Python regression suite and 80% core coverage", [sys.executable, "-m", "pytest", "--cov=cyber_sentinel", "--cov=app", "--cov-branch", "--cov-report=term-missing", "--cov-fail-under=80", "-q"], False),
        ("Python bytecode compilation", [sys.executable, "-m", "compileall", "-q", "app", "cyber_sentinel", "training", "tests", "scripts"], False),
    ]
    ok = True
    for label, command, optional in checks:
        ok = run(label, command, optional=optional, strict=args.strict) and ok

    node = shutil.which("node")
    if node:
        ok = run("Browser JavaScript syntax", [node, "--check", "app/static/js/app.js"], strict=args.strict) and ok
    elif args.strict:
        print("WARNING: Node.js is required by the strict release gate but is not installed.")
        ok = False
    else:
        print("WARNING: Node.js is not installed; browser JavaScript syntax check skipped.")

    for label, command in [
        ("Ruff lint", [sys.executable, "-m", "ruff", "check", "."]),
        ("Bandit source security scan", [sys.executable, "-m", "bandit", "-q", "-r", "app", "cyber_sentinel", "training", "scripts"]),
        ("Dependency vulnerability audit", [sys.executable, "-m", "pip_audit", "-r", "requirements.txt"]),
    ]:
        ok = run(label, command, optional=True, strict=args.strict) and ok

    if ok:
        print("\nRELEASE CHECKS PASSED. Review any optional-tool warnings above before publication.")
        return 0
    print("\nRELEASE CHECKS FAILED. Do not package this build as a release.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
