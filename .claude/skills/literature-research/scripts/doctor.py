#!/usr/bin/env python3
"""Check a project or standalone literature-research Skill installation."""

from __future__ import annotations

import argparse
import importlib.util
import importlib.metadata
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path


def _skill_dir() -> Path:
    configured = os.environ.get("CLAUDE_SKILL_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[1]


def _bootstrap_runtime(skill: Path) -> None:
    bundled = skill / "runtime" / "src"
    project = skill.parents[2] / "src" if len(skill.parents) >= 3 else Path()
    for candidate in (bundled, project):
        if (candidate / "my_search_harness").is_dir():
            sys.path.insert(0, str(candidate))
            return


def _reexec_skill_venv(skill: Path) -> None:
    # Cross-platform venv Python discovery: Windows uses Scripts\python.exe,
    # POSIX uses bin/python. Try both so the same doctor works regardless of
    # which shell created the venv.
    candidates = (
        skill / ".venv" / "Scripts" / "python.exe",
        skill / ".venv" / "bin" / "python",
    )
    venv_python = next((path for path in candidates if path.is_file()), None)
    if venv_python is None:
        return
    if Path(sys.executable).resolve() == venv_python.resolve():
        return
    # os.execv replaces the process cleanly on POSIX. On Windows execv does not
    # fully replace the running image, so spawn the venv Python as a child and
    # forward its exit code, preserving all original argv.
    if os.name == "posix":
        os.execv(
            str(venv_python),
            [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]],
        )
    else:
        import subprocess

        result = subprocess.run(
            [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]]
        )
        raise SystemExit(result.returncode)


def _workspace_writable(workspace: Path) -> bool:
    try:
        workspace.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=workspace):
            pass
        return True
    except OSError:
        return False


def _math_renderer_status(skill: Path) -> dict[str, object]:
    """Probe the MathJax validator used by the math renderability preflight."""
    math_dir = (
        skill / "runtime" / "src" / "my_search_harness" / "runtime" / "math"
    )
    package_json = math_dir / "package.json"
    validator = math_dir / "validate.js"
    node = shutil.which("node")
    node_ok = node is not None
    package_ok = package_json.is_file()
    script_ok = validator.is_file()
    mathjax_ok = (math_dir / "node_modules" / "mathjax-full").is_dir()
    # The configured MathJax renderer is usable only when all components are
    # present. A manuscript without math short-circuits the preflight, but the
    # renderer is still a required dependency of a fully ready installation:
    # the doctor reports unhealthy when it is missing (node, the bundled
    # package.json/validate.js assets, or the installed mathjax-full), so
    # operators know the math renderability preflight cannot certify
    # math-bearing manuscripts. This mirrors setup.py's fail-closed contract.
    ok = bool(node_ok and package_ok and script_ok and mathjax_ok)
    return {
        "ok": ok,
        "node": node_ok,
        "package": package_ok,
        "script": script_ok,
        "mathjax": mathjax_ok,
    }


def _parse_agent_tools(path: Path) -> list[str]:
    """Extract the tools list from an agent markdown frontmatter (offline)."""

    import re

    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not match:
        return []
    tools: list[str] = []
    lines = match.group(1).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("tools:"):
            rest = line[len("tools:"):].strip()
            if rest:
                tools.extend(t.strip() for t in rest.split(",") if t.strip())
                i += 1
            else:
                i += 1
                while i < len(lines) and lines[i].lstrip().startswith("- "):
                    tools.append(lines[i].lstrip()[2:].strip())
                    i += 1
            continue
        i += 1
    return tools


def _parse_agent_skills(path: Path) -> list[str]:
    """Extract the skills list from an agent markdown frontmatter (offline)."""

    import re

    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not match:
        return []
    skills: list[str] = []
    lines = match.group(1).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("skills:"):
            rest = line[len("skills:"):].strip()
            if rest:
                skills.extend(s.strip() for s in rest.split(",") if s.strip())
                i += 1
            else:
                i += 1
                while i < len(lines) and lines[i].lstrip().startswith("- "):
                    skills.append(lines[i].lstrip()[2:].strip())
                    i += 1
            continue
        i += 1
    return skills


# Prefix that turns a bare MCP server tool name into a Claude Code host tool
# name. Shared with the test suite so doctor and tests derive host inventory
# the same way.
HOST_PREFIX = "mcp__literature_research__"


def _host_integration_checks(project_dir: Path, skill: Path) -> dict[str, object]:
    """Deterministic offline Claude Code Host integration check.

    Splits the bare MCP-server inventory (``research_view``) from the host
    inventory (``mcp__literature_research__research_view``). Agent ``tools:``
    allowlists are checked against the *host* inventory, and bare-name leaks
    are reported separately.

    Fail closed: any missing file, unparseable config, allowlist drift, or
    over-privileged agent makes the check unhealthy. Never touches the
    network and never approves workspace/MCP trust.
    """

    import asyncio

    agent_names = (
        "main-researcher",
        "deep-reader",
        "completion-checker",
        "report-constructor",
        "report-author",
        "report-reader-blind",
        "report-reader-brief-check",
        "integrity-reviewer",
        "wiki-builder",
        "wiki-validator",
    )
    specialist_only_submits = {
        "reader_submit_result",
        "completion_submit",
        "constructor_submit_brief",
        "authoring_submit_manuscript",
        "blind_reader_submit",
        "brief_check_submit",
        "integrity_submit",
    }
    wiki_role_tools = {
        "wiki-builder": {
            "publish_wiki", "wiki_query", "wiki_projection", "wiki_inspect",
            "wiki_build_context", "wiki_active_constraints", "prepare_wiki_validation",
        },
        "wiki-validator": {
            "wiki_semantic_validation_input", "submit_wiki_semantic_validation",
        },
    }
    wiki_tools = set().union(*wiki_role_tools.values())
    forbidden = {"Bash", "Write", "Edit", "WebSearch", "WebFetch"}

    mcp_json_path = project_dir / ".mcp.json"
    mcp_json: dict | None = None
    mcp_json_error: str | None = None
    try:
        mcp_json = json.loads(mcp_json_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        mcp_json_error = ".mcp.json not found at project root"
    except (OSError, json.JSONDecodeError) as exc:
        mcp_json_error = f".mcp.json unreadable: {exc}"

    server_ok = False
    entrypoint_ok = False
    entrypoint: str | None = None
    uses_node_launcher = False
    uses_default_bearing_dir = False
    bare_project_dir_drift = False
    if isinstance(mcp_json, dict):
        server = (mcp_json.get("mcpServers") or {}).get("literature_research")
        if not isinstance(server, dict):
            mcp_json_error = mcp_json_error or "literature_research server missing"
        else:
            server_ok = server.get("type") in (None, "stdio") and bool(
                server.get("command")
            )
            uses_node_launcher = server.get("command") == "node"
            for arg in server.get("args") or []:
                if isinstance(arg, str) and "mcp_launcher.js" in arg:
                    entrypoint = arg
                    rel = arg.replace("${CLAUDE_PROJECT_DIR:-.}/", "")
                    entrypoint_ok = (project_dir / rel).is_file()
                    uses_default_bearing_dir = "${CLAUDE_PROJECT_DIR:-.}" in arg
                    break
            if entrypoint is None:
                mcp_json_error = mcp_json_error or "no mcp_launcher.js in server args"
            # Detect bare ${CLAUDE_PROJECT_DIR} (without :-. default) drift.
            raw = mcp_json_path.read_text(encoding="utf-8")
            bare_project_dir_drift = (
                "${CLAUDE_PROJECT_DIR}/" in raw
                or '"${CLAUDE_PROJECT_DIR}"' in raw
            )

    agents_present: dict[str, bool] = {
        name: (project_dir / ".claude" / "agents" / f"{name}.md").is_file()
        for name in agent_names
    }
    agent_tools: dict[str, list[str]] = {}
    agent_skills: dict[str, list[str]] = {}
    for name, present in agents_present.items():
        agent_path = project_dir / ".claude" / "agents" / f"{name}.md"
        agent_tools[name] = _parse_agent_tools(agent_path) if present else []
        agent_skills[name] = _parse_agent_skills(agent_path) if present else []

    # The bare inventory is the real adapter's list_tools() — not a copy.
    bare_inventory: set[str] = set()
    inventory_error: str | None = None
    try:
        from my_search_harness.runtime.local_runtime import LocalV1Runtime
        from my_search_harness.runtime.mcp_adapter import create_mcp_server

        async def _list_tools() -> set[str]:
            with tempfile.TemporaryDirectory() as tmp:
                runtime = LocalV1Runtime(
                    Path(tmp),
                    paper_search_provider=None,
                    source_access_provider=None,
                )
                server = create_mcp_server(runtime)
                return {tool.name for tool in await server.list_tools()}

        bare_inventory = asyncio.run(_list_tools())
    except Exception as exc:  # noqa: BLE001 — fail closed with the reason
        inventory_error = f"could not build MCP inventory: {exc}"
    host_inventory = {f"{HOST_PREFIX}{n}" for n in bare_inventory}

    allowlist_drift: list[str] = []
    bare_name_leak: list[str] = []
    over_privilege: list[str] = []
    skill_preload_issues: list[str] = []
    if bare_inventory:
        for name, tools in agent_tools.items():
            # Host-form MCP tools the agent declares.
            host_tools = {t for t in tools if t.startswith(HOST_PREFIX)}
            # Bare-name leak: tools that look like MCP tool names (lowercase
            # identifiers with underscores) but lack the host prefix. Agent /
            # Read are host-native and excluded.
            native = {t for t in tools if t.startswith(("Agent", "Read"))}
            bare_ish = set(tools) - host_tools - native
            if bare_ish:
                bare_name_leak.append(
                    f"{name}: bare-name MCP tools (need {HOST_PREFIX} prefix): "
                    f"{sorted(bare_ish)}"
                )
            # Unknown host tools: declared but not in the real host inventory.
            unknown = host_tools - host_inventory
            if unknown:
                allowlist_drift.append(
                    f"{name}: nonexistent host tools {sorted(unknown)}"
                )
            if forbidden & set(tools):
                over_privilege.append(
                    f"{name}: forbidden tools {sorted(forbidden & set(tools))}"
                )
            # Derive bare names from host tools for role-boundary checks.
            bare_declared = {t[len(HOST_PREFIX):] for t in host_tools}
            if name in wiki_role_tools:
                extra = bare_declared - wiki_role_tools[name]
                missing = wiki_role_tools[name] - bare_declared
                if extra:
                    over_privilege.append(f"{name}: tools outside role {sorted(extra)}")
                if missing:
                    allowlist_drift.append(f"{name}: missing role tools {sorted(missing)}")
            if name == "main-researcher":
                leaked = bare_declared & specialist_only_submits
                if leaked:
                    over_privilege.append(
                        f"main-researcher: specialist submit tools {sorted(leaked)}"
                    )
                wiki_leak = bare_declared & wiki_tools
                if wiki_leak:
                    over_privilege.append(
                        f"main-researcher: Wiki tools belong to Wiki specialists "
                        f"{sorted(wiki_leak)}"
                    )
                if "literature-research" not in agent_skills.get(name, []):
                    skill_preload_issues.append(
                        "main-researcher: must preload literature-research skill"
                    )
            else:
                if any(t.startswith("Agent") for t in tools) or "Read" in tools:
                    over_privilege.append(
                        f"{name}: must not dispatch agents or read files"
                    )
                if "literature-research" in agent_skills.get(name, []):
                    skill_preload_issues.append(
                        f"{name}: must NOT preload literature-research skill "
                        f"(Main only)"
                    )

    ok = (
        mcp_json is not None
        and mcp_json_error is None
        and server_ok
        and entrypoint_ok
        and uses_node_launcher
        and uses_default_bearing_dir
        and not bare_project_dir_drift
        and all(agents_present.values())
        and inventory_error is None
        and not allowlist_drift
        and not bare_name_leak
        and not over_privilege
        and not skill_preload_issues
    )
    return {
        "ok": bool(ok),
        "project_dir": str(project_dir),
        "mcp_json": {
            "present": mcp_json is not None or mcp_json_path.is_file(),
            "parses": mcp_json is not None,
            "server": server_ok,
            "uses_node_launcher": uses_node_launcher,
            "uses_default_bearing_dir": uses_default_bearing_dir,
            "bare_project_dir_drift": bare_project_dir_drift,
            "entrypoint": entrypoint,
            "entrypoint_exists": entrypoint_ok,
            "error": mcp_json_error,
        },
        "agents_present": agents_present,
        "main_preloads_skill": (
            "literature-research" in agent_skills.get("main-researcher", [])
        ),
        "bare_inventory_count": len(bare_inventory),
        "host_inventory_count": len(host_inventory),
        "inventory_error": inventory_error,
        "allowlist_drift": allowlist_drift,
        "bare_name_leak": bare_name_leak,
        "over_privilege": over_privilege,
        "skill_preload_issues": skill_preload_issues,
    }


def run_checks(
    workspace: Path, skill: Path | None = None, project_dir: Path | None = None
) -> dict[str, object]:
    skill = _skill_dir() if skill is None else skill
    _bootstrap_runtime(skill)
    try:
        import my_search_harness  # noqa: F401

        harness_importable = True
    except ImportError:
        harness_importable = False
    references = (
        "RESEARCH_PROTOCOL.md",
        "RUNTIME_API.md",
        "CLI_API.md",
        "COMPLETION_GUIDE.md",
        "DELIVERY_WORKFLOW.md",
        "REPORT_CONSTRUCTION_GUIDE.md",
        "REPORT_WRITING_GUIDE.md",
        "REPORT_REVIEW_GUIDE.md",
        "RESEARCH_INTEGRITY_GUIDE.md",
        "WIKI_BUILD_GUIDE.md",
    )
    reference_results = {
        name: (skill / "references" / name).is_file() for name in references
    }
    from my_search_harness.runtime.credentials import resolve_deepxiv_token

    token = resolve_deepxiv_token()
    mcp_importable = importlib.util.find_spec("mcp") is not None
    filelock_importable = importlib.util.find_spec("filelock") is not None
    html_runtime = skill / "runtime" / "src" / "my_search_harness" / "runtime"
    html_dependencies = {
        name: importlib.util.find_spec(name) is not None
        for name in ("markdown_it", "mdit_py_plugins")
    }
    html_assets = {
        name: (html_runtime / name).is_file()
        for name in ("html_report.py", "reading_guide.py", "reading_guide_html.py", "report_assets/report.css", "report_assets/report.js", "math/render.js")
    }
    try:
        from my_search_harness.runtime.mcp_adapter import create_mcp_server

        mcp_adapter_importable = callable(create_mcp_server)
    except ImportError:
        mcp_adapter_importable = False
    checks: dict[str, object] = {
        "python": {
            "ok": sys.version_info >= (3, 11),
            "version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        },
        "my_search_harness": {"importable": harness_importable},
        "deepxiv_sdk": {
            "importable": importlib.util.find_spec("deepxiv_sdk") is not None
        },
        "mcp_sdk": {
            "importable": mcp_importable,
            "version": (
                importlib.metadata.version("mcp") if mcp_importable else None
            ),
        },
        "filelock": {
            "importable": filelock_importable,
            "version": (
                importlib.metadata.version("filelock")
                if filelock_importable
                else None
            ),
        },
        "mcp_server": {
            "script": (skill / "scripts" / "mcp_server.py").is_file(),
            "adapter_importable": mcp_adapter_importable,
        },
        "deepxiv_token": {
            "present": token is not None,
        },
        "workspace": {
            "path": str(workspace),
            "writable": _workspace_writable(workspace),
        },
        "writing_guide": {"exists": reference_results["REPORT_WRITING_GUIDE.md"]},
        "research_integrity_guide": {
            "exists": reference_results["RESEARCH_INTEGRITY_GUIDE.md"]
        },
        "references": reference_results,
        "math_renderer": _math_renderer_status(skill),
        "html_renderer": {
            "ok": all(html_dependencies.values()) and all(html_assets.values()),
            "dependencies": html_dependencies,
            "assets": html_assets,
        },
    }
    ok = (
        checks["python"]["ok"]  # type: ignore[index]
        and harness_importable
        and checks["deepxiv_sdk"]["importable"]  # type: ignore[index]
        and checks["mcp_sdk"]["importable"]  # type: ignore[index]
        and checks["filelock"]["importable"]  # type: ignore[index]
        and checks["mcp_server"]["script"]  # type: ignore[index]
        and checks["mcp_server"]["adapter_importable"]  # type: ignore[index]
        and checks["deepxiv_token"]["present"]  # type: ignore[index]
        and checks["workspace"]["writable"]  # type: ignore[index]
        and all(reference_results.values())
        and checks["math_renderer"]["ok"]  # type: ignore[index]
        and checks["html_renderer"]["ok"]  # type: ignore[index]
    )
    if project_dir is not None:
        checks["host_integration"] = _host_integration_checks(project_dir, skill)
        ok = ok and bool(checks["host_integration"]["ok"])  # type: ignore[index]
    return {"healthy": bool(ok), "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", default="workspace")
    parser.add_argument(
        "--project-dir",
        default=None,
        help=(
            "Repository root of the project-scoped integration. When given, "
            "also verifies the Claude Code Host integration (.mcp.json, "
            "agent files, allowlist/MCP inventory alignment). Omit to run the "
            "standalone Skill doctor only."
        ),
    )
    args = parser.parse_args()
    project_dir = (
        Path(args.project_dir).expanduser().resolve()
        if args.project_dir
        else None
    )
    result = run_checks(
        Path(args.workspace).expanduser().resolve(),
        project_dir=project_dir,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result["healthy"] else 1


if __name__ == "__main__":
    _reexec_skill_venv(_skill_dir())
    raise SystemExit(main())
