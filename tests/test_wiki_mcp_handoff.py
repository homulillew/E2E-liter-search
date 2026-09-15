"""Exercise Wiki handoff through real MCP calls with offline providers.

Builder must distinguish structural failure from readiness without using a
Validator tool or receiving persisted drafts and Error Book observations.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict, replace

import harness_support as support
from test_self_evolving_wiki import _drive_run_to_delivery, _make_clean_areas

from my_search_harness.runtime.mcp_adapter import create_mcp_server


class WikiMcpHandoffTests(support.TempWorkspaceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.refs = _drive_run_to_delivery(self.runtime)
        self.areas = _make_clean_areas(*self.refs)
        self.server = create_mcp_server(self.runtime)

    def call(self, name: str, **arguments: object) -> dict:
        result = asyncio.run(self.server.call_tool(name, arguments))
        self.assertFalse(result.is_error)
        self.assertIsInstance(result.structured_content, dict)
        return result.structured_content

    def prepare(self, areas: tuple, **kwargs: object) -> dict:
        return self.call(
            "prepare_wiki_validation",
            areas=[asdict(area) for area in areas],
            **kwargs,
        )

    def test_clean_preparation_routes_to_validator_then_publishes(self) -> None:
        state_path = self.workspace / "runs" / self.refs[0] / "state.json"
        before = state_path.read_bytes()
        prepared = self.prepare(self.areas)
        self.assertEqual(prepared["status"], "PENDING_SEMANTIC")
        self.assertEqual(prepared["structural_error_categories"], [])
        attempt_id = prepared["attempt_id"]
        self.assertEqual(
            self.runtime.wiki.validation_attempt(attempt_id).status.value,
            prepared["status"],
        )
        self.call("wiki_semantic_validation_input", attempt_id=attempt_id)
        self.call("submit_wiki_semantic_validation", attempt_id=attempt_id, issues=[])
        self.call("publish_wiki", attempt_id=attempt_id)
        self.assertEqual(
            self.runtime.wiki.validation_attempt(attempt_id).status.value, "PUBLISHED"
        )
        self.assertEqual(state_path.read_bytes(), before)

    def test_structural_failure_returns_bounded_feedback_and_can_be_repaired(self) -> None:
        page = self.areas[0].pages[0]
        bad_area = replace(self.areas[0], pages=(page, page))
        prepared = self.prepare((bad_area,))
        self.assertEqual(prepared["status"], "STRUCTURAL_BLOCKED")
        self.assertIn("DUPLICATE_SLUG", prepared["structural_error_categories"])
        self.assertEqual(
            set(prepared), {"attempt_id", "status", "structural_error_categories"}
        )
        self.assertEqual(
            len(prepared["structural_error_categories"]),
            len(set(prepared["structural_error_categories"])),
        )
        self.assertFalse((self.workspace / "wiki" / "current.json").exists())
        repaired = self.prepare(
            self.areas, repair_of_attempt_id=prepared["attempt_id"]
        )
        self.assertEqual(repaired["status"], "PENDING_SEMANTIC")
        self.assertNotEqual(repaired["attempt_id"], prepared["attempt_id"])
        self.assertEqual(
            self.runtime.wiki.validation_attempt(repaired["attempt_id"]).repair_of_attempt_id,
            prepared["attempt_id"],
        )
