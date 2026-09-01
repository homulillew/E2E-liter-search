"""Host contract tests: .mcp.json, agent allowlists, and MCP inventory.

Deterministic and fully offline (hard rule: no network access anywhere in
this suite). The MCP inventory is read from the real adapter —
``create_mcp_server`` + ``server.list_tools()`` — never from a hand-written
second schema. The agent allowlists are parsed from the committed
``.claude/agents/*.md`` frontmatter files.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness_support as support  # noqa: E402


REPO_ROOT = support._REPO_ROOT
AGENTS_DIR = REPO_ROOT / ".claude" / "agents"
MCP_JSON = REPO_ROOT / ".mcp.json"


def _real_mcp_inventory() -> set[str]:
    """Tool names from the real server instance (single source of truth)."""

    import asyncio

    from my_search_harness.runtime.local_runtime import LocalV1Runtime
    from my_search_harness.runtime.mcp_adapter import create_mcp_server

    async def run() -> set[str]:
        runtime = LocalV1Runtime(
            support.Path(support.tempfile.mkdtemp()),
            paper_search_provider=None,
            source_access_provider=None,
        )
        server = create_mcp_server(runtime)
        tools = await server.list_tools()
        return {tool.name for tool in tools}

    return asyncio.run(run())


def _parse_agent_markdown(path: Path) -> tuple[dict[str, str], list[str]]:
    """Parse YAML-ish frontmatter (name/description/model) + tools list.

    Supports both inline comma form and block list form for ``tools``.
    """

    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not match:
        raise AssertionError(f"{path.name}: missing frontmatter")
    frontmatter = match.group(1)

    fields: dict[str, str] = {}
    tools: list[str] = []

    lines = frontmatter.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("tools:"):
            rest = line[len("tools:"):].strip()
            if rest:
                tools = [t.strip() for t in rest.split(",") if t.strip()]
                i += 1
            else:
                i += 1
                while i < len(lines) and lines[i].lstrip().startswith("- "):
                    tools.append(lines[i].lstrip()[2:].strip())
                    i += 1
            continue
        m = re.match(r"^(\w[\w-]*):\s*(.*)$", line)
        if m:
            fields[m.group(1)] = m.group(2).strip().strip('"')
        i += 1
    return fields, tools


SPECIALIST_ALLOWLISTS: dict[str, set[str]] = {
    "deep-reader": {
        "reader_get_assignment",
        "reader_inspect_source",
        "reader_read_source",
        "reader_submit_result",
    },
    "completion-checker": {
        "completion_view",
        "completion_inspect",
        "completion_read_source",
        "completion_submit",
    },
    "report-constructor": {
        "constructor_get_input",
        "constructor_inspect",
        "constructor_read_source",
        "constructor_submit_brief",
        "constructor_request_research_reopen",
    },
    "report-author": {
        "authoring_get_input",
        "authoring_inspect",
        "authoring_read_source",
        "authoring_submit_manuscript",
        "authoring_submit_brief_insufficient",
    },
    "report-reader-blind": {
        "blind_reader_get_input",
        "blind_reader_submit",
    },
    "report-reader-brief-check": {
        "brief_check_get_input",
        "brief_check_submit",
    },
    "integrity-reviewer": {
        "integrity_get_input",
        "integrity_inspect",
        "integrity_read_source",
        "integrity_submit",
    },
    "wiki-builder": {
        "wiki_query",
        "wiki_projection",
        "wiki_inspect",
        "publish_wiki",
    },
}

MAIN_RESEARCHER = "main-researcher"
ALL_AGENT_NAMES = [MAIN_RESEARCHER, *SPECIALIST_ALLOWLISTS]

# Tools only specialists may hold (Main must never submit on their behalf).
SPECIALIST_ONLY_SUBMIT_TOOLS = {
    "reader_submit_result",
    "completion_submit",
    "constructor_submit_brief",
    "authoring_submit_manuscript",
    "blind_reader_submit",
    "brief_check_submit",
    "integrity_submit",
}

FORBIDDEN_EVERYWHERE = {"Bash", "Write", "Edit", "WebSearch", "WebFetch"}


class McpJsonContractTests(support.unittest.TestCase):
    def test_mcp_json_exists_and_parses(self) -> None:
        self.assertTrue(MCP_JSON.is_file(), "root .mcp.json must be committed")
        config = json.loads(MCP_JSON.read_text(encoding="utf-8"))
        self.assertIn("mcpServers", config)
        server = config["mcpServers"]["literature_research"]
        self.assertEqual(server["type"], "stdio")
        self.assertIn("command", server)

    def test_mcp_json_has_no_token_or_absolute_user_path(self) -> None:
        raw = MCP_JSON.read_text(encoding="utf-8")
        self.assertNotIn("token", raw.lower())
        self.assertNotIn("DEEPXIV", raw)
        for forbidden in ("C:\\Users", "/home/", "/Users/"):
            self.assertNotIn(forbidden, raw)

    def test_mcp_json_entrypoint_exists(self) -> None:
        config = json.loads(MCP_JSON.read_text(encoding="utf-8"))
        args = config["mcpServers"]["literature_research"]["args"]
        self.assertTrue(any("mcp_server.py" in a for a in args))
        for arg in args:
            if "mcp_server.py" in arg:
                rel = arg.replace("${CLAUDE_PROJECT_DIR}/", "")
                entry = REPO_ROOT / rel
                self.assertTrue(entry.is_file(), f"entrypoint missing: {entry}")

    def test_mcp_json_env_uses_project_dir_only(self) -> None:
        config = json.loads(MCP_JSON.read_text(encoding="utf-8"))
        env = config["mcpServers"]["literature_research"].get("env", {})
        for value in env.values():
            self.assertTrue(
                value.startswith("${CLAUDE_PROJECT_DIR}"),
                f"env value not project-relative: {value}",
            )


class AgentContractTests(support.unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inventory = _real_mcp_inventory()
        cls.parsed = {
            name: _parse_agent_markdown(AGENTS_DIR / f"{name}.md")
            for name in ALL_AGENT_NAMES
        }

    def test_all_nine_agents_exist_with_model_inherit(self) -> None:
        self.assertTrue(AGENTS_DIR.is_dir(), ".claude/agents must exist")
        for name in ALL_AGENT_NAMES:
            path = AGENTS_DIR / f"{name}.md"
            self.assertTrue(path.is_file(), f"agent file missing: {name}.md")
        for name, (fields, _) in self.parsed.items():
            self.assertEqual(
                fields.get("model"), "inherit", f"{name}: model must be inherit"
            )
            self.assertTrue(fields.get("description"), f"{name}: description needed")

    def test_main_researcher_allowlist(self) -> None:
        _, tools = self.parsed[MAIN_RESEARCHER]
        mcp_tools = {t for t in tools if not t.startswith(("Agent", "Read"))}
        unknown = mcp_tools - self.inventory
        self.assertEqual(unknown, set(), f"Main allowlists nonexistent tools: {unknown}")
        leaked = mcp_tools & SPECIALIST_ONLY_SUBMIT_TOOLS
        self.assertEqual(
            leaked, set(), f"Main must not hold specialist submit tools: {leaked}"
        )
        # Agent allowlist covers exactly the eight specialists, no more.
        m = re.search(r"Agent\(([^)]*)\)", "\n".join(tools))
        self.assertIsNotNone(m, "Main must restrict Agent to fixed types")
        listed = {t.strip() for t in m.group(1).split(",")}
        self.assertEqual(listed, set(SPECIALIST_ALLOWLISTS))
        # Main gets no Web/Bash/Write/Edit.
        self.assertEqual(set(tools) & FORBIDDEN_EVERYWHERE, set())

    def test_specialists_hold_exactly_their_allowlist(self) -> None:
        for name, expected in SPECIALIST_ALLOWLISTS.items():
            _, tools = self.parsed[name]
            self.assertEqual(
                set(tools),
                expected,
                f"{name}: allowlist must be exactly its role tools",
            )
            unknown = expected - self.inventory
            self.assertEqual(
                unknown, set(), f"{name}: allowlists nonexistent tools: {unknown}"
            )
            leaked = set(tools) & FORBIDDEN_EVERYWHERE
            self.assertEqual(leaked, set(), f"{name}: forbidden tools {leaked}")
            # No specialist may dispatch further subagents or read arbitrary files.
            self.assertFalse(
                any(t.startswith("Agent") for t in tools),
                f"{name}: must not dispatch subagents",
            )
            self.assertNotIn("Read", tools, f"{name}: must not have generic Read")

    def test_specialists_do_not_cross_roles(self) -> None:
        for name, expected in SPECIALIST_ALLOWLISTS.items():
            _, tools = self.parsed[name]
            for other, other_tools in SPECIALIST_ALLOWLISTS.items():
                if other == name:
                    continue
                cross = set(tools) & other_tools
                self.assertEqual(
                    cross, set(), f"{name}: crosses into {other}'s tools: {cross}"
                )
            research_tools = {t for t in tools if t.startswith("research_")}
            self.assertEqual(
                research_tools, set(), f"{name}: must not hold research_* tools"
            )

    def test_production_inventory_contains_core_tools(self) -> None:
        expected_core = {
            # research
            "research_create_run",
            "research_view",
            "research_search_papers",
            "research_retain_papers",
            "research_create_reading_assignment",
            "research_get_reading_result",
            "research_list_reading_work",
            "research_request_completion",
            # reader
            "reader_get_assignment",
            "reader_inspect_source",
            "reader_read_source",
            "reader_submit_result",
            # completion
            "completion_view",
            "completion_submit",
            # delivery routing
            "orchestrator_run_status",
            "delivery_orchestrator_status",
            "delivery_orchestrator_publish_certified",
            # wiki
            "publish_wiki",
        }
        missing = expected_core - self.inventory
        self.assertEqual(missing, set(), f"inventory lost core tools: {missing}")


class PolicyDocsTests(support.unittest.TestCase):
    """GAP-D / GAP-F: committed instructions must state the max-4 policy and
    must not require WebSearch/WebFetch in the local production path."""

    def test_main_researcher_states_max_four_policy(self) -> None:
        text = (AGENTS_DIR / "main-researcher.md").read_text(encoding="utf-8")
        self.assertIn("4", text)
        self.assertRegex(
            text,
            r"(?i)max(imum)?\s*4|at most\s*4|most\s*4\s*(concurrently\s*)?active",
        )

    def test_docs_do_not_require_web_tools_in_production(self) -> None:
        skill_dir = support._SKILL
        targets = [
            skill_dir / "SKILL.md",
            skill_dir / "README.md",
            skill_dir / "references" / "RESEARCH_PROTOCOL.md",
            skill_dir / "references" / "RUNTIME_API.md",
        ]
        for path in targets:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            # A hard requirement would be a MUST/REQUIRED next to WebSearch/WebFetch.
            # Negative statements ("must NOT use WebSearch") are allowed.
            for m in re.finditer(
                r"(?i)(must|required|has to|needs? to)[^.]{0,120}(WebSearch|WebFetch)|"
                r"(WebSearch|WebFetch)[^.]{0,120}(must|required|has to|needs? to)[^.]{0,20}[^.]{0,40}",
                text,
            ):
                if re.search(r"(?i)not|never|forbid|without", m.group(0)):
                    continue
                self.fail(
                    f"{path.name}: Web tool still stated as a hard requirement: "
                    f"{m.group(0)!r}"
                )


if __name__ == "__main__":
    support.unittest.main()
