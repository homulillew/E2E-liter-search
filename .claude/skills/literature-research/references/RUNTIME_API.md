# Runtime Adapter API

The production Claude path is the project-scoped stdio MCP server named
`literature_research`. It binds one workspace at process startup and exposes typed,
role-scoped tools; callers never pass an arbitrary filesystem path. Main Researcher uses
`research_*`, the paper-local subagent uses only `reader_*`, and independent Completion
and Delivery roles use their corresponding tools. Tool results are structured objects,
and application failures are returned as sanitized MCP tool errors.

The production entrypoint is:

```text
claude --agent main-researcher
```

`main-researcher` preloads the `literature-research` skill via `skills:` frontmatter
and holds only Research tools, narrow Delivery Orchestrator tools, and the right to
dispatch the fixed specialist subagents. The compat `/literature-research`
invocation remains for development/diagnostics but is **not** an equivalent security
boundary; production research should use the agent entrypoint.

The MCP process is launched by `.mcp.json` through `scripts/mcp_launcher.js`, a thin
cross-platform Node bootstrap that resolves a Python interpreter (preferring the
Skill-local `.venv`, then platform-appropriate system fallbacks) and spawns
`scripts/mcp_server.py` with inherited stdio and env. The launcher contains no MCP
schema, no research logic, and no credentials. `mcp_server.py` re-execs into the
Skill-local virtual environment as defense-in-depth. Normal production agents do not
invoke either script directly. The [CLI adapter](CLI_API.md) remains for
development, tests, diagnostics, and compatibility; both adapters call the same
`LocalV1Runtime` capability composition.

### Terminology: MCP server tool name vs Claude Code host tool name

The MCP adapter exposes tools under **bare** names (e.g. `research_view`) — this is
the *MCP server tool name*. Claude Code's host renames each to a **host tool name** of
the form `mcp__literature_research__<tool>` (i.e. `mcp__<server>__<tool>`). Therefore
`.claude/agents/*.md` `tools:` allowlists must use the fully-qualified host form
(`mcp__literature_research__research_view`), never the bare form. The bare names below
are the adapter contract; the host form is what an agent allowlist must list.

Key Research/Reader MCP tools are:

```text
research_create_run          research_view
research_search_papers       research_retain_papers
research_inspect_source      research_read_source
research_create_reading_assignment
research_get_reading_result  research_list_reading_work
research_apply_mutation
research_reconcile_paper_identity
research_request_completion  research_audit_history
orchestrator_run_status

reader_get_assignment        reader_inspect_source
reader_read_source           reader_submit_result
```

`research_inspect` and `completion_inspect` use `basis_revision`: they are read-only snapshot bindings, not CAS.
MCP uses `expected_revision` for semantic commits. Search, inspect, and source operations
use `basis_revision` and return
`observed_revision`; they reserve operational usage independently and never change
`state_revision`.

## Production Completion and Delivery MCP

Fixed role profiles use only these canonical tools:

```text
completion_view             completion_inspect
completion_read_source      completion_submit

constructor_get_input       constructor_inspect
constructor_read_source     constructor_submit_brief
constructor_request_research_reopen

authoring_get_input         authoring_inspect
authoring_read_source       authoring_submit_manuscript
authoring_submit_brief_insufficient

blind_reader_get_input      blind_reader_submit
brief_check_get_input       brief_check_submit

integrity_get_input         integrity_inspect
integrity_read_source       integrity_submit

delivery_orchestrator_status
delivery_orchestrator_reopen_research
delivery_orchestrator_render_certified
delivery_orchestrator_publish_certified
delivery_orchestrator_validate
delivery_orchestrator_close
```

`orchestrator_run_status(run_id)` is the Main-only restart entry point. Its exact result
contains only `run_id`, `lifecycle`, `state_revision`,
`pending_completion_check_ref`, `delivery_stage`, and `pending_delivery_action`.
It never returns Research semantics, Completion projection, report-session content, or
source evidence.

All source-content tools enforce the same server-side bound. MCP Python SDK 2.1.1 exposes
arbitrary Tool `_meta`, and Claude Code 2.1.237 recognizes
`_meta["anthropic/maxResultSizeChars"]`; production source tools declare 48,000 and enforce
that same 48,000-character Runtime limit.
Small and exactly-near-limit results remain inline; over-limit results fail closed with
`source result exceeds the MCP output bound; choose a narrower locator`. Agents narrow
the locator and retry without `Read` or filesystem authority.

Each `*_get_input` returns a bounded role DTO plus an `input_digest`; each role submit
requires that exact digest and recomputes it against the latest session while holding the
per-run Delivery lock. The version-sensitive bases are:

| Role | DTO | Digest basis |
|---|---|---|
| Constructor | `ReportConstructionInput` | Delivery basis, construction semantic projection, current/repair Brief digest and normalized feedback |
| Author | `ReportAuthoringInput` | Delivery basis, Brief digest, authoring projection, current/repair Manuscript digest and feedback |
| Blind Reader | `BlindReaderInput` | Manuscript digest, rendered Reader Surface, audience and deliverable projection |
| Brief-check Reader | `BriefCheckInput` | frozen Blind Read digest, Brief digest, Manuscript digest, Contract/basis |
| Integrity | `IntegrityReviewInput` | Delivery basis, Brief/Manuscript digests, accepted Delivery context |

Information isolation is structural. `BlindReaderInput` has no Brief/State/evidence;
`BriefCheckInput` has no Manuscript/Reader Surface/State/source; Integrity input has no
Fresh Reader reasoning; Constructor and Author inputs omit paper/source inventories by
default. Phase 1 and Phase 2 are different fresh fixed Agents, with the frozen Blind Read
as their only bridge.

Every `report_session.json` read-modify-write is serialized by
`runs/<run_id>/delivery/.report_session.lock`. Runtime loads the latest session, validates
pending action, basis and digests, applies the mutation, validates the result, then writes
through a unique same-directory temporary file, `fsync`, and `os.replace`. No Agent,
provider, network, or long source read occurs under this lock. These work products remain
non-authoritative and never advance Research `state_revision`.

The session also stores run-local minimal submission receipts keyed by action and
`input_digest`. Exact
`input_digest + canonical payload` retries return the original semantic status, including
a Blind retry after Phase 2 staging has begun. The same input with a different payload
conflicts; a different stale input remains invalid. Production MCP does not expose
`put_report_brief`, `put_report_manuscript`, `submit_brief_insufficient`,
`submit_blind_review`, `submit_reader_review`, or `submit_integrity_review`, because
their former auto-current-digest behavior could rebind stale work. Hyphenated CLI
commands remain developer compatibility only. Production MCP additionally omits generic
`delivery_*`, report-session, reader-preview, render/publish/validate/close, and reopen
compatibility tools; only role-scoped operations and `delivery_orchestrator_*` cross the
production authority boundary.

## Research payload conventions

Use MCP tool schemas for exact fields and defaults. `research_apply_mutation`
accepts typed operations; transaction-local `@aliases` refer to objects created in
the same mutation. The Runtime validates the final graph and commits one semantic
revision. Paper identity reconciliation remains separate. Research decisions and
retirement criteria are in [RESEARCH_PROTOCOL.md](RESEARCH_PROTOCOL.md).

Deep Readers load one assignment and submit `DeepReadResult`; Runtime binds run,
paper, assignment and revision. `research_list_reading_work` is a bounded paginated
inventory for recovery; `research_get_reading_result` retrieves persisted results.
Neither changes State. Statement-local `GroundedStatement.locators` ground new
analyses; `key_locators` only supports legacy persisted State.

## Manuscript tokens and rendering

Certified publication always renders `report.md` and an interactive, offline
`report.html` with the same manuscript and citations. No extra HTML tool or model
output is required. `render_certified` adds `html_content_sha256` to its receipt;
`publish_certified` adds `html_path` and `html_content_sha256` to the publication
result. The HTML's section cards follow manuscript H2 headings; its paper cards
follow citations within each section. Citation numbers jump to the bibliography,
where canonical source links and declared citation locations are available.
Presentation details and recovery are in [DELIVERY_WORKFLOW.md](DELIVERY_WORKFLOW.md#interactive-html-delivery).

Use ordinary Markdown headings, paragraphs, lists, tables, code, and the supported
math delimiters. Raw HTML is escaped. External images become explicit source links
in the offline page; retain the necessary explanation in text so the report remains
self-contained. The Markdown file preserves the original image references.

The author submits `markdown` and optional `citations`. For example:

```json
{
  "markdown": "# Methods\n\n{{paper:method|Method Name}} supports this conditional result. {{cite:method}}",
  "citations": [
    {
      "citation_id": "method",
      "paper_ref": "paper_...",
      "locator": {"kind": "section", "value": "results"}
    }
  ]
}
```

This is the manuscript value inside the typed submit call, not the complete call;
use the current `run_id` and exact `input_digest` returned to Author. A citation's
locator is optional when no targeted location applies.

Use `{{cite:id}}` for claim support. On formally introducing a named method with
canonical paper navigation, use `{{paper:id|Method Name}}` alongside its citation.
Both tokens must match a citation declaration; ordinary citations need no paper
navigation token. Runtime resolves canonical URLs and bibliography. The first
paper token becomes a link; without one, the first citation links to the source.
Later citations are numbered and locator details remain hidden from the surface.

Use ATX headings (`#`, `##`, `###`) and supported math delimiters (`$...$`, `$$...$$`,
`\(...\)`, `\[...\]`). Presentation checks citation bindings, leaked stable refs,
unsupported tokens, fences, math delimiters and configured MathJax parsing before
Blind Read; code spans/blocks remain literal. It does not score prose or enforce a
heading outline. `blind_reader_get_input` returns the rendered Reader Surface,
never raw internal tokens. [DELIVERY_WORKFLOW.md](DELIVERY_WORKFLOW.md) owns sequencing.

## Wiki MCP

Builder normally starts with `wiki_build_context`, which returns the accepted
projection and OPEN Error Book constraints together. `wiki_projection` fetches
only the projection; `wiki_active_constraints` fetches only active constraints;
`wiki_query` searches the published Wiki. These are alternative focused reads,
not a mandatory sequence. `wiki_inspect` retrieves selected accepted objects.

`prepare_wiki_validation(areas, repair_of_attempt_id?)` returns:

```json
{
  "attempt_id": "va-...",
  "status": "PENDING_SEMANTIC",
  "structural_error_categories": []
}
```

`STRUCTURAL_BLOCKED` instead returns the distinct recorded structural categories
for that attempt. Builder repairs before handoff; it need not call a Validator
tool to learn whether preparation passed. This bounded response contains no draft,
source universe, or raw Error Book observations. The existing `attempt_id` remains
the persistent reference used by Validator and publication.

Main dispatches Validator with `attempt_id` after structural success. Validator uses
`wiki_semantic_validation_input` and `submit_wiki_semantic_validation`; Builder
uses `publish_wiki(attempt_id)` only after CLEAN. The stored draft and accepted
projection must still match their digests. The semantic issue `page_path` includes
the `areas/` prefix, for example `areas/retrieval/methods.md`; issue provenance is
limited to that page's own refs. Full construction and repair rules are in
[WIKI_BUILD_GUIDE.md](WIKI_BUILD_GUIDE.md). CLI payload examples remain in
[CLI_API.md](CLI_API.md#wiki-projection-and-publication).

## Failures and developer reference

On `RevisionConflictError`, reload the lifecycle-appropriate view and reassess
before committing. External attempts reserve usage independently; exhausted limits
are operational constraints, not new semantic revisions. DeepXiv failures provide
sanitized `failure_kind` and `reason`; raw responses and credentials are not emitted
or persisted. Diagnose their research consequence through the Research Protocol.

For setup, `configure-token`, manual diagnostics, legacy submission names, report
regeneration with `reopen-delivery`, and all hyphenated CLI commands, read
[CLI_API.md](CLI_API.md). The CLI uses the same Runtime; its broader developer
surface does not grant production agents additional permissions.
