#!/usr/bin/env python3
"""Launch the bundled literature-research MCP server over stdio."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def _skill_dir() -> Path:
    configured = os.environ.get("CLAUDE_SKILL_DIR") or os.environ.get(
        "LITERATURE_RESEARCH_SKILL_DIR"
    )
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[1]


def _reexec_skill_venv(skill: Path) -> None:
    candidates = (
        skill / ".venv" / "Scripts" / "python.exe",
        skill / ".venv" / "bin" / "python",
    )
    venv_python = next((path for path in candidates if path.is_file()), None)
    if venv_python is None or Path(sys.executable).resolve() == venv_python.resolve():
        return
    if os.name == "posix":
        os.execv(
            str(venv_python),
            [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]],
        )
    result = subprocess.run(
        [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]]
    )
    raise SystemExit(result.returncode)


def _bootstrap_runtime(skill: Path) -> None:
    bundled = skill / "runtime" / "src"
    project = skill.parents[2] / "src" if len(skill.parents) >= 3 else Path()
    for candidate in (bundled, project):
        if (candidate / "my_search_harness").is_dir():
            sys.path.insert(0, str(candidate))
            return
    raise RuntimeError("bundled my_search_harness runtime was not found")


def main() -> None:
    skill = _skill_dir()
    _reexec_skill_venv(skill)
    _bootstrap_runtime(skill)
    from my_search_harness.runtime.mcp_adapter import main as run_mcp

    run_mcp()


if __name__ == "__main__":
    main()
