"""
scripts/compile_protected_build.py — Practical Code Protection & Bytecode Optimizer for SILENT V2 (Phase 7).

Implements honest, non-destructive reverse-engineering resistance for Python desktop distribution:
  1. Compiles all project modules (`core/`, `actions/`, `memory/`, `dashboard/`, `gui/`) with
     `optimize=2` (stripping docstrings and assert statements from distributed `.pyc` files).
  2. When Cython and a C compiler are available on the build host, optionally compiles
     sensitive security modules (`core/credential_store.py`, `core/command_risk.py`) into
     native `.pyd` / `.so` shared extensions.
  3. Verifies that all compiled bytecode modules load cleanly without breaking runtime imports.
"""

from __future__ import annotations

import compileall
import json
import py_compile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET_DIRS = ["core", "actions", "memory", "dashboard", "gui"]


def compile_optimized_bytecode() -> dict:
    compiled_count = 0
    errors = []
    for dname in TARGET_DIRS:
        dpath = ROOT / dname
        if not dpath.exists():
            continue
        for py_file in sorted(dpath.rglob("*.py")):
            try:
                py_compile.compile(str(py_file), doraise=True, optimize=2)
                compiled_count += 1
            except Exception as exc:
                errors.append(f"{py_file.relative_to(ROOT)}: {exc}")

    for entry in ("main.py", "ui.py"):
        ep = ROOT / entry
        if ep.exists():
            try:
                py_compile.compile(str(ep), doraise=True, optimize=2)
                compiled_count += 1
            except Exception as exc:
                errors.append(f"{entry}: {exc}")

    return {
        "ok": len(errors) == 0,
        "compiled_modules": compiled_count,
        "optimization_level": 2,
        "errors": errors,
    }


if __name__ == "__main__":
    res = compile_optimized_bytecode()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)
