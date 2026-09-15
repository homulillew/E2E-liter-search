"""Host contract tests: .mcp.json, agent allowlists, and MCP inventory.

Deterministic and fully offline (hard rule: no network access anywhere in
this suite). Two inventories are kept distinct:

* ``bare_mcp_inventory``  — tool names from the real MCP adapter
  (``create_mcp_server`` + ``server.list_tools()``), e.g. ``research_view``.
  This is the *MCP server tool name* contract.
* ``host_mcp_inventory`` — the same names in their Claude Code *host tool
  name* form, ``mcp__literature_research__<tool>``. This is what an agent
  ``tools:`` allowlist must use.

The agent allowlists are parsed from the committed ``.claude/agents/*.md``
frontmatter files. Semantic markers assert that each agent body matches the
canonical Runtime input/output contract (not a prose snapshot).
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

# Prefix that turns a bare MCP server tool name into a Claude Code host tool
# name. Kept as a constant so doctor and tests share the same derivation rule.
HOST_PREFIX = "mcp__literature_research__"


def _bare_mcp_inventory() -> set[str]:
    """Bare tool names from the real server instance (single source of truth)."""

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


def _host_mcp_inventory() -> set[str]:
    """Host tool names: ``mcp__literature_research__<bare>`` for every bare
    tool. Derived from the bare inventory, never hand-written."""
    return {f"{HOST_PREFIX}{name}" for name in _bare_mcp_inventory()}


def _parse_agent_markdown(path: Path) -> tuple[dict[str, object], list[str]]:
    """Parse YAML-ish frontmatter (name/description/model/skills) + tools list.

    Supports both inline comma form and block list form for ``tools``.
    ``skills`` is parsed as a list (inline comma or block list).
    """

    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not match:
        raise AssertionError(f"{path.name}: missing frontmatter")
    frontmatter = match.group(1)

    fields: dict[str, object] = {}
    tools: list[str] = []
    skills: list[str] = []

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
        if line.startswith("skills:"):
            rest = line[len("skills:"):].strip()
            if rest:
                skills = [s.strip() for s in rest.split(",") if s.strip()]
                i += 1
            else:
                i += 1
                while i < len(lines) and lines[i].lstrip().startswith("- "):
                    skills.append(lines[i].lstrip()[2:].strip())
                    i += 1
            fields["skills"] = skills
            continue
        m = re.match(r"^(\w[\w-]*):\s*(.*)$", line)
        if m:
            fields[m.group(1)] = m.group(2).strip().strip('"')
        i += 1
    return fields, tools


# Bare-name allowlists (the MCP-server contract). Host allowlists are derived
# by prefixing each with HOST_PREFIX. These mirror the Runtime role façades.
SPECIALIST_BARE_ALLOWLISTS: dict[str, set[str]] = {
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
        "wiki_build_context",
        "wiki_active_constraints",
        "prepare_wiki_validation",
    },
    "wiki-validator": {
        "wiki_semantic_validation_input",
        "submit_wiki_semantic_validation",
    },
}

# Host-form allowlists: each bare name prefixed with HOST_PREFIX.
SPECIALIST_HOST_ALLOWLISTS: dict[str, set[str]] = {
    name: {f"{HOST_PREFIX}{t}" for t in bare}
    for name, bare in SPECIALIST_BARE_ALLOWLISTS.items()
}

MAIN_RESEARCHER = "main-researcher"
ALL_AGENT_NAMES = [MAIN_RESEARCHER, *SPECIALIST_BARE_ALLOWLISTS]

# Bare submit tools only specialists may hold (Main must never submit on
# their behalf). Compared against the bare names extracted from agent tools.
SPECIALIST_ONLY_SUBMIT_BARE = {
    "reader_submit_result",
    "completion_submit",
    "constructor_submit_brief",
    "authoring_submit_manuscript",
    "blind_reader_submit",
    "brief_check_submit",
    "integrity_submit",
}

# Wiki tools — Main must NOT hold these (Wiki authority → wiki-builder /
# wiki-validator only).
WIKI_BARE_TOOLS = {
    "publish_wiki",
    "wiki_query",
    "wiki_projection",
    "wiki_inspect",
    "wiki_build_context",
    "wiki_active_constraints",
    "prepare_wiki_validation",
    "wiki_semantic_validation_input",
    "submit_wiki_semantic_validation",
}

FORBIDDEN_EVERYWHERE = {"Bash", "Write", "Edit", "WebSearch", "WebFetch"}


def _bare_names_from_agent_tools(tools: list[str]) -> set[str]:
    """Extract the bare MCP tool names from an agent's host-form tools list."""
    bare: set[str] = set()
    for t in tools:
        if t.startswith(HOST_PREFIX):
            bare.add(t[len(HOST_PREFIX):])
    return bare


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

    def test_mcp_json_uses_node_launcher_with_default(self) -> None:
        config = json.loads(MCP_JSON.read_text(encoding="utf-8"))
        server = config["mcpServers"]["literature_research"]
        self.assertEqual(server["command"], "node")
        args = server["args"]
        self.assertTrue(args, "launcher args must be present")
        joined = " ".join(args)
        self.assertIn("${CLAUDE_PROJECT_DIR:-.}", joined)
        self.assertTrue(
            any("mcp_launcher.js" in a for a in args),
            f"args must reference mcp_launcher.js: {args}",
        )

    def test_mcp_json_no_bare_project_dir(self) -> None:
        raw = MCP_JSON.read_text(encoding="utf-8")
        # A bare ${CLAUDE_PROJECT_DIR} (without :-. default) is drift.
        self.assertNotIn("${CLAUDE_PROJECT_DIR}/", raw)
        self.assertNotIn('"${CLAUDE_PROJECT_DIR}"', raw)

    def test_mcp_json_env_uses_default_bearing_form(self) -> None:
        config = json.loads(MCP_JSON.read_text(encoding="utf-8"))
        env = config["mcpServers"]["literature_research"].get("env", {})
        for value in env.values():
            self.assertTrue(
                value.startswith("${CLAUDE_PROJECT_DIR:-.}"),
                f"env value not default-bearing project-relative: {value}",
            )


class AgentContractTests(support.unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bare_inventory = _bare_mcp_inventory()
        cls.host_inventory = _host_mcp_inventory()
        cls.parsed = {
            name: _parse_agent_markdown(AGENTS_DIR / f"{name}.md")
            for name in ALL_AGENT_NAMES
        }

    def test_all_ten_agents_exist_with_model_inherit(self) -> None:
        self.assertTrue(AGENTS_DIR.is_dir(), ".claude/agents must exist")
        for name in ALL_AGENT_NAMES:
            path = AGENTS_DIR / f"{name}.md"
            self.assertTrue(path.is_file(), f"agent file missing: {name}.md")
        for name, (fields, _) in self.parsed.items():
            self.assertEqual(
                fields.get("model"), "inherit", f"{name}: model must be inherit"
            )
            self.assertTrue(fields.get("description"), f"{name}: description needed")

    def test_main_researcher_preloads_skill(self) -> None:
        fields, _ = self.parsed[MAIN_RESEARCHER]
        skills = fields.get("skills", [])
        self.assertIn(
            "literature-research",
            skills,
            "main-researcher must preload literature-research skill",
        )

    def test_specialists_do_not_preload_skill(self) -> None:
        for name in SPECIALIST_BARE_ALLOWLISTS:
            fields, _ = self.parsed[name]
            skills = fields.get("skills", [])
            self.assertNotIn(
                "literature-research",
                skills,
                f"{name}: must NOT preload the skill (Main only)",
            )

    def test_main_researcher_allowlist(self) -> None:
        _, tools = self.parsed[MAIN_RESEARCHER]
        # All MCP tools must be host-form and exist in the host inventory.
        mcp_tools = {t for t in tools if t.startswith(HOST_PREFIX)}
        unknown = mcp_tools - self.host_inventory
        self.assertEqual(unknown, set(), f"Main allowlists nonexistent tools: {unknown}")
        # No bare-name leak: every MCP tool must carry the host prefix.
        bare_leak = {
            t for t in tools
            if not t.startswith(HOST_PREFIX)
            and not t.startswith(("Agent", "Read"))
        }
        self.assertEqual(bare_leak, set(), f"Main has bare-name MCP tools: {bare_leak}")
        # Main must not hold specialist submit tools.
        bare = _bare_names_from_agent_tools(tools)
        leaked = bare & SPECIALIST_ONLY_SUBMIT_BARE
        self.assertEqual(
            leaked, set(), f"Main must not hold specialist submit tools: {leaked}"
        )
        # Main must NOT hold Wiki tools (Wiki authority → wiki-builder only).
        wiki_leak = bare & WIKI_BARE_TOOLS
        self.assertEqual(wiki_leak, set(), f"Main must not hold Wiki tools: {wiki_leak}")
        # Agent allowlist covers exactly the nine specialists, no more.
        m = re.search(r"Agent\(([^)]*)\)", "\n".join(tools))
        self.assertIsNotNone(m, "Main must restrict Agent to fixed types")
        listed = {t.strip() for t in m.group(1).split(",")}
        self.assertEqual(listed, set(SPECIALIST_BARE_ALLOWLISTS))
        # Main gets no Web/Bash/Write/Edit.
        self.assertEqual(set(tools) & FORBIDDEN_EVERYWHERE, set())

    def test_specialists_hold_exactly_their_host_allowlist(self) -> None:
        for name, expected_host in SPECIALIST_HOST_ALLOWLISTS.items():
            _, tools = self.parsed[name]
            self.assertEqual(
                set(tools),
                expected_host,
                f"{name}: allowlist must be exactly its role tools (host-form)",
            )
            # Every tool must be host-form and exist.
            unknown = expected_host - self.host_inventory
            self.assertEqual(
                unknown, set(), f"{name}: allowlists nonexistent tools: {unknown}"
            )
            # No bare-name leak.
            bare_leak = {
                t for t in tools if not t.startswith(HOST_PREFIX)
            }
            self.assertEqual(bare_leak, set(), f"{name}: bare-name leak: {bare_leak}")
            leaked = set(tools) & FORBIDDEN_EVERYWHERE
            self.assertEqual(leaked, set(), f"{name}: forbidden tools {leaked}")
            # No specialist may dispatch further subagents or read arbitrary files.
            self.assertFalse(
                any(t.startswith("Agent") for t in tools),
                f"{name}: must not dispatch subagents",
            )
            self.assertNotIn("Read", tools, f"{name}: must not have generic Read")

    def test_specialists_do_not_cross_roles(self) -> None:
        for name, expected_host in SPECIALIST_HOST_ALLOWLISTS.items():
            _, tools = self.parsed[name]
            for other, other_host in SPECIALIST_HOST_ALLOWLISTS.items():
                if other == name:
                    continue
                cross = set(tools) & other_host
                self.assertEqual(
                    cross, set(), f"{name}: crosses into {other}'s tools: {cross}"
                )
            bare = _bare_names_from_agent_tools(tools)
            research_tools = {t for t in bare if t.startswith("research_")}
            self.assertEqual(
                research_tools, set(), f"{name}: must not hold research_* tools"
            )

    def test_production_inventory_contains_core_tools(self) -> None:
        expected_core_bare = {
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
        missing = expected_core_bare - self.bare_inventory
        self.assertEqual(missing, set(), f"inventory lost core tools: {missing}")


class SemanticMarkerTests(support.unittest.TestCase):
    """Deterministic semantic markers: each agent body must match the canonical
    Runtime input/output contract. These check for the presence/absence of
    specific drift signatures, not a prose snapshot."""

    @staticmethod
    def _body(name: str) -> str:
        return (AGENTS_DIR / f"{name}.md").read_text(encoding="utf-8")

    # --- Report Constructor (§12) ----------------------------------------

    def test_constructor_brief_is_five_fields(self) -> None:
        text = self._body("report-constructor")
        for field in ("audience", "promise", "frame", "arc", "focus"):
            self.assertIn(field, text, f"Constructor Brief missing field: {field}")

    def test_constructor_arc_is_not_outline(self) -> None:
        text = self._body("report-constructor")
        # Must state arc is NOT a section outline / section order. The word
        # "arc" and "not" and "outline"/"section order" must co-occur.
        low = text.lower()
        self.assertTrue(
            ("arc" in low)
            and ("not" in low)
            and ("outline" in low or "section order" in low),
            "Constructor must state arc is NOT a section outline",
        )

    def test_constructor_focus_is_not_inventory(self) -> None:
        text = self._body("report-constructor")
        low = text.lower()
        self.assertTrue(
            "focus" in low and "not" in low
            and ("inventory" in low or "material" in low),
            "Constructor must state focus is NOT a material inventory",
        )

    def test_constructor_does_not_define_brief_as_section_plan(self) -> None:
        text = self._body("report-constructor")
        # The drift was defining the Brief's *content* as "section plan /
        # per-section claims / evidence bindings". Those phrases may still
        # appear in *prohibition* sentences ("NOT a section plan", "Do NOT
        # produce ..."). A positive definitional use is one where the phrase
        # is listed as what the Brief *is* or *contains*. Assert every
        # occurrence of these drift phrases sits in a negation context.
        for drift in ("section plan", "per-section claims", "evidence bindings"):
            for m in re.finditer(re.escape(drift), text, re.IGNORECASE):
                window = text[max(0, m.start() - 60): m.end() + 20].lower()
                self.assertTrue(
                    any(neg in window for neg in
                        ("not", "never", "do not", "no ")),
                    f"Constructor defines Brief as {drift!r} without negation: "
                    f"{window!r}",
                )

    # --- Report Author (§13) ---------------------------------------------

    def test_author_owns_content_within_fixed_reader_sections(self) -> None:
        text = self._body("report-author")
        # The page contract fixes sections; Author still chooses and explains
        # the research material instead of deriving prose after certification.
        for marker in ("reading_guide", "six-section contract", "representative papers",
                       "learning sequence", "logic paragraph", "contribution note"):
            self.assertIn(
                marker,
                text,
                f"Author must own content within the reader guide ({marker})",
            )

    def test_author_does_not_respect_brief_structure(self) -> None:
        text = self._body("report-author")
        # The drift "respect the brief's structure" must be gone.
        self.assertNotIn(
            "Respect the brief's structure",
            text,
            "Author must not defer section structure to the Brief",
        )

    # --- Blind Reader (§14) ----------------------------------------------

    def test_blind_reader_input_is_reader_surface(self) -> None:
        text = self._body("report-reader-blind")
        self.assertIn(
            "Reader Surface",
            text,
            "Blind Reader input must be a Reader Surface, not raw manuscript only",
        )

    def test_blind_reader_no_brief(self) -> None:
        text = self._body("report-reader-blind")
        self.assertRegex(
            text, r"(?i)no.{0,20}brief",
            "Blind Reader must state it sees no Brief",
        )

    # --- Brief-Check Reader (§15, MOST SEVERE) ---------------------------

    def test_brief_check_no_manuscript(self) -> None:
        text = self._body("report-reader-brief-check")
        self.assertRegex(
            text, r"(?i)no.{0,20}manuscript|no.{0,20}reader surface",
            "Brief-Check must state NO manuscript / NO Reader Surface",
        )

    def test_brief_check_does_not_say_receive_manuscript(self) -> None:
        text = self._body("report-reader-brief-check")
        # The drift phrase must be gone.
        self.assertNotIn(
            "receive the finished manuscript",
            text,
            "Brief-Check must not claim it receives the manuscript",
        )

    def test_brief_check_attribution_only(self) -> None:
        text = self._body("report-reader-brief-check")
        self.assertIn(
            "attribution",
            text.lower() if "attribution" not in text else text,
            "Brief-Check must state attribution-only scope",
        )

    # --- Integrity Reviewer (§16) ----------------------------------------

    def test_integrity_no_verbatim_superlative_rule(self) -> None:
        text = self._body("integrity-reviewer")
        # The mechanical rule "must be supported verbatim" must be gone.
        self.assertNotIn(
            "must be supported verbatim",
            text,
            "Integrity must not use the mechanical verbatim-superlative rule",
        )

    def test_integrity_evidence_vs_claim_strength(self) -> None:
        text = self._body("integrity-reviewer")
        self.assertIn(
            "evidence strength",
            text.lower() if "evidence strength" not in text else text,
            "Integrity must judge evidence-strength vs claim-strength",
        )

    # --- Wiki Builder (§17) ----------------------------------------------

    def test_wiki_allows_delivery(self) -> None:
        text = self._body("wiki-builder")
        self.assertIn(
            "DELIVERY",
            text,
            "Wiki must allow DELIVERY runs (not closed-only)",
        )

    def test_wiki_not_closed_only(self) -> None:
        text = self._body("wiki-builder")
        # The drift "Only closed runs may be projected" must be gone.
        self.assertNotIn(
            "Only closed runs may be projected",
            text,
            "Wiki must not be closed-only",
        )

    # --- Wiki Validator (§13: Builder/Validator role separation) ---------

    def test_wiki_validator_has_no_publish_authority(self) -> None:
        text = self._body("wiki-validator")
        # The Validator must not claim publish authority.
        for m in re.finditer(r"publish_wiki", text):
            window = text[max(0, m.start() - 80): m.end() + 20].lower()
            self.assertTrue(
                any(neg in window for neg in
                    ("not", "never", "do not", "no ")),
                f"wiki-validator references publish_wiki without negation: {window!r}",
            )

    def test_wiki_validator_no_research_mutation(self) -> None:
        text = self._body("wiki-validator")
        # The Validator must not claim research mutation authority. Mentions
        # are allowed only when negated (e.g., "No research_apply_mutation").
        for m in re.finditer(r"research_apply_mutation", text):
            window = text[max(0, m.start() - 80): m.end() + 20].lower()
            self.assertTrue(
                any(neg in window for neg in
                    ("not", "never", "do not", "no ")),
                f"wiki-validator references research_apply_mutation without negation: {window!r}",
            )

    # --- Main Researcher (§9) --------------------------------------------

    def test_main_no_wiki_authority(self) -> None:
        text = self._body("main-researcher")
        # Main may mention publish_wiki only in a negation ("do NOT hold").
        # A positive authority claim would list it among tools Main uses.
        for m in re.finditer(r"publish_wiki", text):
            window = text[max(0, m.start() - 80): m.end() + 20].lower()
            self.assertTrue(
                any(neg in window for neg in
                    ("not", "never", "do not", "no ")),
                f"Main references publish_wiki without negation: {window!r}",
            )

    def test_main_dispatches_wiki_builder(self) -> None:
        text = self._body("main-researcher")
        self.assertIn("wiki-builder", text, "Main must dispatch wiki-builder")

    def test_main_dispatches_wiki_validator(self) -> None:
        text = self._body("main-researcher")
        self.assertIn("wiki-validator", text, "Main must dispatch wiki-validator")

    # --- Docs / production entrypoint ------------------------------------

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

    def test_main_researcher_states_max_four_policy(self) -> None:
        text = (AGENTS_DIR / "main-researcher.md").read_text(encoding="utf-8")
        self.assertIn("4", text)
        self.assertRegex(
            text,
            r"(?i)max(imum)?\s*4|at most\s*4|most\s*4\s*(concurrently\s*)?active",
        )


if __name__ == "__main__":
    support.unittest.main()
