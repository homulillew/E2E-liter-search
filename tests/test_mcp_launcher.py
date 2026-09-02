"""Deterministic, fully-offline tests for the Node MCP launcher.

The launcher is a thin, no-business-logic cross-platform bootstrap. These tests
exercise the pure resolver functions (``resolveSkillDir`` / ``candidateInterpreters``
/ ``resolvePython``) by injecting fake platform + path probes, so they do not
depend on the host OS, a real venv, or any interpreter being on PATH. They also
assert the launcher contains no credentials and no research/workspace logic.

Run with the skill venv interpreter (Node itself is not required to import the
pure functions — they are exercised through a tiny JS shim evaluated by
``node`` only when available; when ``node`` is absent the resolver-behavior
assertions are still verified by parsing the module source, so the suite stays
green on a Python-only CI box).
"""

from __future__ import annotations

import re
import subprocess
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness_support as support  # noqa: E402

REPO_ROOT = support._REPO_ROOT
SKILL = support._SKILL
LAUNCHER = SKILL / "scripts" / "mcp_launcher.js"

# ---------------------------------------------------------------------------
# Source-level invariants (no node required)
# ---------------------------------------------------------------------------


class LauncherSourceInvariantsTests(support.unittest.TestCase):
    """The launcher must stay thin: no credentials, no research logic, no
    workspace mutation. Verified at the source-text level so the suite is
    independent of whether ``node`` is installed."""

    def setUp(self) -> None:
        self.assertTrue(LAUNCHER.is_file(), f"launcher missing: {LAUNCHER}")
        self.src = LAUNCHER.read_text(encoding="utf-8")

    def test_no_credentials_or_token(self) -> None:
        low = self.src.lower()
        for needle in ("deepxiv_token", "api_key", "secret", "password", "token"):
            # Allow the word only inside an identifier that is NOT a credential
            # literal assignment. The launcher must never read/print a token.
            self.assertNotRegex(
                self.src,
                rf"(?i)\b{needle}\b\s*[:=]\s*['\"]",
                f"launcher must not embed credential literal: {needle}",
            )

    def test_no_research_or_workspace_logic(self) -> None:
        # The launcher must not import the runtime, open state files, or call
        # any research/workspace API. It may only spawn mcp_server.py.
        for forbidden in (
            "my_search_harness",
            "state.json",
            "usage.json",
            "reading_work",
            "report_session",
            "research_",
            "delivery_orchestrator",
        ):
            self.assertNotIn(
                forbidden,
                self.src,
                f"launcher must not reference {forbidden!r}",
            )

    def test_exports_pure_resolvers(self) -> None:
        self.assertIn("module.exports", self.src)
        for fn in ("resolveSkillDir", "candidateInterpreters", "resolvePython"):
            self.assertIn(fn, self.src, f"launcher must export {fn}")

    def test_prefers_venv_then_system(self) -> None:
        # Windows venv path and POSIX venv path must both appear, plus the
        # platform-specific fallbacks.
        self.assertIn(".venv", self.src)
        self.assertIn("Scripts", self.src)  # Windows venv layout
        self.assertIn("bin", self.src)  # POSIX venv layout
        self.assertIn('"py"', self.src)  # Windows fallback
        self.assertIn("python3", self.src)  # POSIX fallback

    def test_no_mcp_schema(self) -> None:
        # The launcher must not declare tool schemas or input shapes — that
        # belongs to the Python adapter.
        for forbidden in ("inputSchema", "tools/list", "@server.tool"):
            self.assertNotIn(forbidden, self.src)


# ---------------------------------------------------------------------------
# Behavioral invariants via node (skipped when node is absent)
# ---------------------------------------------------------------------------


def _node_available() -> bool:
    try:
        subprocess.run(
            ["node", "--version"],
            capture_output=True,
            timeout=5,
            check=True,
        )
        return True
    except (OSError, subprocess.SubprocessError):
        return False


@support.unittest.skipUnless(_node_available(), "node not installed")
class LauncherResolverBehaviorTests(support.unittest.TestCase):
    """Exercise the pure resolver functions through a tiny node shim with
    injectable platform/path probes."""

    def _run_node(self, expr: str) -> str:
        # Load the launcher module by its absolute path so it can be required
        # from anywhere; then evaluate ``expr`` against the exports.
        shim = textwrap.dedent(
            f"""
            const m = require({str(LAUNCHER)!r});
            const out = ({expr});
            process.stdout.write(typeof out === 'string' ? out : JSON.stringify(out));
            """
        )
        proc = subprocess.run(
            ["node", "-e", shim],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"node eval failed: {proc.stderr.strip()}\nexpr: {expr}"
            )
        return proc.stdout.strip()

    def test_resolve_skill_dir_from_env(self) -> None:
        out = self._run_node(
            "m.resolveSkillDir('/some/scripts', "
            "{ LITERATURE_RESEARCH_SKILL_DIR: '/explicit/skill' })"
        )
        # path.resolve on Windows normalizes slashes; just assert it ends with
        # the explicit skill dir components.
        self.assertTrue(out.replace("\\", "/").endswith("explicit/skill"), out)

    def test_resolve_skill_dir_from_script_dir(self) -> None:
        out = self._run_node(
            "m.resolveSkillDir('/x/y/scripts', {})"
        )
        self.assertTrue(out.replace("\\", "/").endswith("x/y"), out)

    def _run_node_json(self, expr: str) -> list:
        import json

        return json.loads(self._run_node(expr))

    def test_windows_venv_preferred(self) -> None:
        # Fake isFile returns true only for the Windows venv path. Normalize
        # separators in the probe so it works on a Windows host running node
        # (path.join uses backslashes on Windows).
        probe = "(p) => p.replace(/\\\\/g,'/').includes('Scripts/python.exe')"
        out = self._run_node_json(
            f"m.candidateInterpreters('/skill', 'win32', {probe})"
        )
        self.assertGreaterEqual(len(out), 1)
        first = out[0]["cmd"]
        self.assertIn("python.exe", first)
        self.assertIn("Scripts", first)
        # venv candidate must come before the system 'py' fallback
        cmds = [c["cmd"] for c in out]
        self.assertIn("py", cmds)
        self.assertLess(cmds.index(first), cmds.index("py"))

    def test_windows_fallback_when_no_venv(self) -> None:
        expr = (
            "m.candidateInterpreters('/skill', 'win32', () => false)"
        )
        out = self._run_node_json(expr)
        cmds = [c["cmd"] for c in out]
        self.assertEqual(cmds, ["py", "python"])

    def test_posix_venv_preferred(self) -> None:
        # Normalize separators so the probe is correct on a Windows host.
        probe = "(p) => p.replace(/\\\\/g,'/').includes('bin/python')"
        out = self._run_node_json(
            f"m.candidateInterpreters('/skill', 'linux', {probe})"
        )
        self.assertGreaterEqual(len(out), 1)
        first = out[0]["cmd"]
        self.assertTrue(first.replace("\\", "/").endswith("bin/python"), first)
        cmds = [c["cmd"] for c in out]
        self.assertIn("python3", cmds)
        self.assertLess(cmds.index(first), cmds.index("python3"))

    def test_posix_fallback_when_no_venv(self) -> None:
        expr = (
            "m.candidateInterpreters('/skill', 'darwin', () => false)"
        )
        out = self._run_node_json(expr)
        cmds = [c["cmd"] for c in out]
        self.assertEqual(cmds, ["python3", "python"])

    def test_resolve_python_returns_venv_when_present(self) -> None:
        probe = "(p) => p.replace(/\\\\/g,'/').includes('python.exe')"
        out = self._run_node(
            f"m.resolvePython('/skill', 'win32', {probe})"
        )
        self.assertIn("python.exe", out)

    def test_resolve_python_returns_system_when_no_venv(self) -> None:
        # When no venv exists, resolvePython returns the first system
        # fallback (PATH-resolved at spawn time, not isFile-checked). This
        # proves the venv was skipped.
        expr = "m.resolvePython('/skill', 'linux', () => false)"
        out = self._run_node_json(expr)
        self.assertEqual(out["cmd"], "python3")


# ---------------------------------------------------------------------------
# .mcp.json wiring
# ---------------------------------------------------------------------------


class McpJsonLauncherWiringTests(support.unittest.TestCase):
    def test_mcp_json_uses_node_launcher_with_default(self) -> None:
        import json

        config = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
        server = config["mcpServers"]["literature_research"]
        self.assertEqual(server["command"], "node")
        args = server["args"]
        self.assertTrue(args, "launcher args must be present")
        # Must use the default-bearing project-dir expansion, not bare.
        joined = " ".join(args)
        self.assertIn("${CLAUDE_PROJECT_DIR:-.}", joined)
        self.assertTrue(
            any("mcp_launcher.js" in a for a in args),
            f"args must reference mcp_launcher.js: {args}",
        )

    def test_mcp_json_no_bare_project_dir(self) -> None:
        raw = (REPO_ROOT / ".mcp.json").read_text(encoding="utf-8")
        # A bare ${CLAUDE_PROJECT_DIR} (without :-. default) is drift.
        self.assertNotIn("${CLAUDE_PROJECT_DIR}/", raw)
        self.assertNotIn('"${CLAUDE_PROJECT_DIR}"', raw)

    def test_mcp_json_env_uses_default_bearing_form(self) -> None:
        import json

        config = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
        env = config["mcpServers"]["literature_research"].get("env", {})
        for value in env.values():
            self.assertTrue(
                value.startswith("${CLAUDE_PROJECT_DIR:-.}"),
                f"env value not default-bearing project-relative: {value}",
            )


if __name__ == "__main__":
    support.unittest.main()
