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
dispatch the eight fixed specialist subagents. The compat `/literature-research`
invocation remains for development/diagnostics but is **not** an equivalent security
boundary; production research should use the agent entrypoint.

The MCP process is launched by `.mcp.json` through `scripts/mcp_launcher.js`, a thin
cross-platform Node bootstrap that resolves a Python interpreter (preferring the
Skill-local `.venv`, then platform-appropriate system fallbacks) and spawns
`scripts/mcp_server.py` with inherited stdio and env. The launcher contains no MCP
schema, no research logic, and no credentials. `mcp_server.py` re-execs into the
Skill-local virtual environment as defense-in-depth. Normal production agents do not
invoke either script directly. The command-line adapter below remains for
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
research_get_reading_result  research_apply_mutation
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

## Developer / CLI compatibility appendix

Invoke commands through the single Python entrypoint:

```text
python "<SKILL_DIR>/scripts/harness.py" --workspace PATH COMMAND [OPTIONS]
```

`harness.py` resolves the bundled Runtime itself; if a Skill-local `.venv`
exists (created by `python scripts/setup.py`), it switches to that interpreter
automatically before executing the command, so all research logic runs through
one Python entry point with the bundled dependencies available. Commands are
otherwise platform-neutral — the same invocation works on Windows PowerShell,
Linux, and macOS. `CLAUDE_SKILL_DIR` is an optional override of the Skill root;
otherwise `harness.py` resolves it from its own location.

The adapter writes exactly one JSON object. Success goes to stdout with `"ok": true`.
Errors go to stderr with `"ok": false`, an error type, and a safe message; exit status is
nonzero and no traceback is printed. Credentials are never command arguments.

`configure-token` is a workspace-independent configuration command. It does not take
`--workspace`, `--run-id`, or `--expected-revision` because the DeepXiv credential is a
user-level install setting, not part of any ResearchRun. It prompts for the token with
`getpass` (no echo), stores it at `~/.literature-research/deepxiv-token`, and returns
only a success flag and the credential file path — never the token itself:

```text
python "<SKILL_DIR>/scripts/harness.py" configure-token
```

The Harness reads that file back when `DEEPXIV_TOKEN` is not already in the
process environment, so the DeepXiv providers read it from `DEEPXIV_TOKEN`
without additional adapter configuration. An explicit `DEEPXIV_TOKEN`
environment variable always takes precedence and is never overwritten.

Commands that accept semantic structures use `--input FILE`. The file must contain one
JSON object with exactly the documented fields. This is typed command input, not JSON
Patch or raw state replacement. Write every input file inside the chosen `--workspace`:
pre-run inputs (before a `run_id` exists) go in `<workspace>/scratch/`, and per-run inputs
go in `<workspace>/scratch/<run_id>/inputs/`. Never point `--input` at `/tmp`, the project
root, the repository root, or anywhere under the Skill directory.

The adapter writes exactly one JSON object to stdout and nothing else. Capturing that
output to a file is an explicit caller choice, not the default; when you do, write it to
`<workspace>/scratch/<run_id>/captures/`. The `scratch/` tree is disposable working area,
not a second knowledge store — deleting it must not change `state.json`, `events.jsonl`,
or `artifacts/`.

## Environment and observation

```text
doctor
view --run-id RUN
inspect --run-id RUN --expected-revision REV --refs REF [REF ...]
audit-history --run-id RUN
wiki-projection
wiki-inspect --run-id RUN --refs REF [REF ...]
wiki-query --query TEXT [--limit N]
```

`view` accepts optional `--input` containing a continuation object with
`state_revision`, `section`, and `after`. Wiki results are non-authoritative observations.

## Create and search

`create-run --input FILE`:

```json
{
  "mission": "Map the field",
  "requirements": ["Compare major routes", "Cover recent work"],
  "scope": "Peer-reviewed and arXiv primary literature",
  "deliverable_description": "Chinese technical-route survey",
  "required_artifacts": ["REPORT"]
}
```

`search-papers` requires `--run-id`, `--expected-revision`, and `--query`; it supports
`--limit`, `--offset`, `--date-from`, and `--date-to`. The legacy flag supplies a snapshot
basis for CLI compatibility; it does not authorize or cause a State mutation. MCP names
this optional value `basis_revision`. Dates use `YYYY-MM-DD`. Search output is
observation-only, exposes `observed_revision` and the provider-reported `total_count`,
and contains all provider-neutral hit fields. Each hit exposes `publication_date`
(`YYYY-MM-DD`) and `publication_year` when available.

`retain-papers --input FILE` accepts either `{"hits": [...]}` or one complete prior
search result object containing a `hits` array. Each hit uses the fields emitted by
`search-papers`. Search hits remain observations. Retain changes state; search alone does
not add papers, while an explicit retain preserves both date fields on `PaperSource`.
Apply materiality independently of reading-wave selection: retain every surfaced
candidate whose loss could plausibly change a Contract-facing judgment, then select the
next small complementary wave from the unresolved retained Frontier. Do not retain every
hit, but do not leave a material candidate transient merely because it is not read next.

## Harness-discovered paper promotion

All production discovery flows through `search-papers` (DeepXiv MCP / CLI). When a
candidate outside the provider's reachable set must be considered as an optional
host extension, construct the same provider-neutral hit shape for `retain-papers`
from metadata verified on the candidate's canonical page; optional fields may be
omitted. In the local production path there is no such extension: do not fabricate
hits, and record an open provider-coverage Gap when the provider cannot surface a
material candidate.

```json
{
  "hits": [
    {
      "title": "Method A for Task T",
      "publication_year": 2025,
      "publication_date": "2025-01-15",
      "canonical_url": "https://example.org/papers/method-a",
      "other_identifiers": {},
      "categories": []
    }
  ]
}
```

This input promotes bibliographic identity into authoritative State; it does not promote
a snippet or page into technical evidence. Use `inspect-source` and `read-source`
before synthesis. Do not invent missing authors, dates, identifiers, abstracts, or venue
metadata, and do not create host-level audit events in the Harness.

## Research evidence

```text
inspect-source --run-id RUN --expected-revision REV --paper-ref PAPER
read-source --run-id RUN --expected-revision REV --paper-ref PAPER
            [--locator-kind KIND --locator-value VALUE]
```

Source output is ephemeral and stays in context, never on disk. Persist selected
meaning with the following commands; do not write raw source text into `scratch/`.

### Reading assignment handoff

Production orchestration creates one immutable work order per retained ACTIVE paper:

```text
research_create_reading_assignment(run_id, paper_ref, basis_revision, focus, context)
→ assignment_ref

reader_get_assignment(assignment_ref)
reader_inspect_source(assignment_ref)
reader_read_source(assignment_ref, locator?)
reader_submit_result(assignment_ref, result)

research_get_reading_result(run_id, assignment_ref)
```

CLI parity is available as `create-reading-assignment`, `reader-get-assignment`,
`reader-inspect-source`, `reader-read-source`, `reader-submit-result`, and
`get-reading-result`. Assignment creation requires the exact current basis revision and
binds the run, paper, focus, and context. The Reader capability cannot search, retain,
mutate, or access another paper. The first result write succeeds, an exact canonical
retry is idempotent, and a different second payload conflicts. Assignment and result
files live under `scratch/<run_id>/reading/<assignment_ref>/`; they are recoverable
coordination records, not Research State, and none of these operations advances
`state_revision`.

### Reading work recovery

After an interruption, recover outstanding reading work without touching Research
State:

```text
research_list_reading_work(run_id, cursor?, limit?)
→ { assignments: [ { assignment_ref, paper_ref, basis_revision, focus,
                     has_result, result_digest } ], next_cursor }

CLI: list-reading-work --run-id RUN [--cursor CURSOR] [--limit N]
```

The listing is read-only, bounded (default 20, max 100 per page), and paginated by
`cursor`. `limit` values outside 1..100 or an unknown `run_id` fail closed. Each entry
reports whether a result was already submitted (`has_result`) plus a `result_digest`,
so a resuming orchestrator can re-dispatch only the assignments still missing and reuse
already-submitted results. When the reading directory is absent the listing is empty.
Listing reading work never advances `state_revision`.

`put-paper-analysis --input FILE`:

```json
{
  "paper_ref": "paper_...",
  "summary": "...",
  "relevance_to_run": "...",
  "contributions": [
    {
      "statement": "Uses an external evaluator to score partial trajectories.",
      "locators": [{"kind": "section", "value": "3.2"}]
    }
  ],
  "key_results": [
    {
      "statement": "Improves metric M on task T under budget B.",
      "locators": [{"kind": "table", "value": "2"}]
    }
  ],
  "limitations": [
    {"statement": "The evaluation covers one task family.", "locators": []}
  ]
}
```

Each contribution, result, and limitation is a `GroundedStatement`: a paper-local
statement with zero or more direct Primary Source locators. `key_locators` is accepted
only as a backward-compatibility fallback for persisted V1 State. New Research Loop V2
writes should attach locators directly to the `GroundedStatement` they support and
should not dual-write `key_locators`. The adapter still accepts the real V1 string-array
shape and upgrades it to locator-free `GroundedStatement` values; newly persisted State
writes statement collections as V2 objects.

`put-approach-family --input FILE` accepts `name`, `core_idea`,
`representative_paper_refs`, and optional `approach_ref` for update. Each representative
paper must be `ACTIVE` and have a `PaperAnalysis`; a RETIRED or unanalyzed paper is
rejected, so landscape evidence rests on primary-source understanding rather than search
metadata.

`merge-approach-family` is deprecated and rejects calls. Approach merge/split is a
semantic interpretation: use `apply-research-mutation` to state the complete desired
Approach, Finding, OpenProblem, and Gap reference graph. Python validates that final
graph but never unions representatives or rewrites semantic refs automatically. Paper
identity reconciliation remains a separate deterministic identity operation.

`put-finding --input FILE` and `put-open-problem --input FILE` accept `statement`,
optional `approach_refs`, optional `sources`, and optional existing `finding_ref` or
`problem_ref`. Each `source.paper_ref` must be `ACTIVE` and have a `PaperAnalysis`; a
RETIRED or unanalyzed source paper is rejected. A source object is:

```json
{
  "paper_ref": "paper_...",
  "relation": "SUPPORTS",
  "locator": {"kind": "section", "value": "Experiments"}
}
```

`retire-finding --finding-ref REF --reason TEXT` and
`retire-open-problem --problem-ref REF --reason TEXT` retract their targets from the
current best field model and record the semantic reason in audit history.

`put-gap --input FILE` accepts `description`, optional `requirement_refs`, optional
`related_refs`, and optional `gap_ref`. `related_refs` may contain Paper, ApproachFamily,
LandscapeFinding, and OpenProblem refs; Gap and CompletionCheck refs are rejected.
Legacy input using `approach_refs` is accepted as a local compatibility shape.
`resolve-gap` uses `--gap-ref` and `--resolution`; `reopen-gap` uses `--gap-ref`.

### Atomic global synthesis

`apply-research-mutation --input FILE` is the primary write boundary after a reading
wave. Its `mutations` array describes the desired semantic changes as one set, not an
imperative edit sequence. The Runtime allocates all transaction-local aliases first,
applies creates and updates, then resolutions, dispositions, and retractions, validates
the final `ResearchRun`, and commits exactly one revision.

```json
{
  "reason": "The previous route conflated two distinct mechanisms.",
  "mutations": [
    {
      "type": "put_approach_family",
      "approach_ref": "@mechanism_b",
      "name": "Mechanism B",
      "core_idea": "Assigns credit through an external trajectory evaluator.",
      "representative_paper_refs": ["paper_..."]
    },
    {
      "type": "put_landscape_finding",
      "finding_ref": "@conditional_gain",
      "statement": "The gain appears under long-horizon conditions.",
      "approach_refs": ["@mechanism_b"],
      "sources": [
        {
          "paper_ref": "paper_...",
          "relation": "SUPPORTS",
          "locator": {"kind": "table", "value": "2"}
        }
      ]
    },
    {
      "type": "put_investigation_gap",
      "gap_ref": "@boundary_gap",
      "description": "Determine whether the gain survives shorter horizons.",
      "requirement_refs": ["requirement_..."],
      "related_refs": ["@conditional_gain"]
    },
    {
      "type": "set_gap_resolution",
      "gap_ref": "gap_...",
      "resolution": "The answer is now materialized in finding_...."
    }
  ]
}
```

Supported mutation types are `put_paper_analysis`, `put_approach_family`,
`retract_approach_family`, `put_landscape_finding`,
`retract_landscape_finding`, `put_open_problem`, `retract_open_problem`,
`put_investigation_gap`, `set_gap_resolution`, and
`set_paper_research_status`. A `put_*` ref may be an existing stable ref, a local
`@alias`, or omitted for an unreferenced create. The result returns `created_refs` for
declared aliases. Aliases exist only in that command input/result.

Retractions and paper retirement require a non-empty top-level semantic `reason`.
Paper retirement additionally carries its durable per-paper `retirement_reason`.
If the final graph has a dangling ref, or a retired Paper remains cited by current
Landscape objects or a Gap's `related_refs`, the whole mutation is rejected without
advancing revision.

On `RevisionConflictError`, reload the latest view, reassess/re-synthesize, and submit a
new batch with the current revision. The Runtime never performs a semantic merge.

`set-paper-status --paper-ref REF --status ACTIVE|RETIRED [--reason TEXT]` changes
explicit research status. `--status RETIRED` requires a non-empty `--reason`, which is
persisted as the paper's durable `retirement_reason` (why this run no longer investigates
or cites it) so a fresh Completion Checker and a resumed session can see candidate
closure. `--status ACTIVE` clears any prior `retirement_reason`. A paper still cited by
the landscape — as an ApproachFamily representative or a Finding / OpenProblem source —
or by a Gap's `related_refs` cannot be retired until the referencing object is updated;
the call is rejected listing the referencing refs.

All research mutations also require `--run-id` and `--expected-revision`.

## Completion

```text
request-completion --run-id RUN --expected-revision REV --rationale TEXT
completion-view --run-id RUN
completion-inspect --run-id RUN --expected-revision REV --refs REF [REF ...]
completion-read-source --run-id RUN --expected-revision REV --paper-ref PAPER
                       [--locator-kind KIND --locator-value VALUE]
submit-completion --run-id RUN --expected-revision REV --input FILE
```

The CLI retains `--expected-revision` on read-only Completion commands as a legacy flag.
The production `completion_inspect` MCP schema and Python Capability call this snapshot
binding `basis_revision`; only `completion_submit` uses semantic CAS
`expected_revision`.

`request-completion` is rejected if any retained paper is `ACTIVE` without a
`PaperAnalysis` — the Reading Frontier must be closed first (analyze or retire each
unresolved candidate). This is a hard gate on corpus closure, not a paper count or
sufficiency score. The rejection lists the unresolved paper refs.

`completion-view` exposes the contract-facing projection: approach families, findings,
open problems, open gaps, and a `papers` tuple carrying every retained paper's closure
summary — `research_status`, `has_analysis`, and `retirement_reason` — not only the
representative papers. Detailed `PaperAnalysis` stays behind `completion-inspect`; the
per-paper summary lets the fresh checker judge candidate closure across the whole corpus.
The checker judges current Primary Source grounding and verifiability through
`completion-inspect` / `completion-read-source`; it does not audit whether the Researcher
historically invoked the corresponding research tools.
For each representative Paper, `evidence_diagnostics.analysis_locator_count` uses V2
statement-local locators when any exist; only a locator-free V1 analysis falls back to
legacy `key_locators`. This is an inspection hint, not a quality score or threshold.

Submission input contains `completion_check_ref`, `verdict`, `reasons`, and optional
`blocking_gaps`. A new blocking gap contains `description`, `requirement_refs`, and
`related_refs`; a reopened gap contains only `gap_ref`.

### Delivery CLI commands

```text
delivery-view --run-id RUN
report-construction-input --run-id RUN
report-authoring-context --run-id RUN
report-session-view --run-id RUN
delivery-inspect --run-id RUN --expected-revision REV --refs REF [REF ...]
delivery-read-source --run-id RUN --expected-revision REV --paper-ref PAPER ...
put-report-brief --run-id RUN --input FILE
submit-brief-insufficient --run-id RUN --input FILE
put-report-manuscript --run-id RUN --input FILE
render-reader-preview --run-id RUN
submit-blind-review --run-id RUN --input FILE
submit-reader-review --run-id RUN --input FILE
submit-integrity-review --run-id RUN --input FILE
render-certified-report --run-id RUN
publish-certified-report --run-id RUN --expected-revision REV
validate-delivery --run-id RUN
reopen-research --run-id RUN --expected-revision REV
reopen-delivery --run-id RUN --expected-revision REV
close-run --run-id RUN --expected-revision REV
```

These are CLI-only developer/compatibility aliases over the same Runtime and are absent
from the production MCP `tools/list`. Production fixed Agents use the role-scoped MCP
tools above. No direct manuscript-to-publication command is
exposed: arbitrary text cannot cross the artifact boundary without matching current
Reader and Integrity certifications.

`put-report-brief` accepts the Lean Report Brief schema. Required fields are
`audience`, `promise`, `frame`, `arc`, `focus` — each a non-empty string. The
Brief declares intended reader cognition: `audience` names the target reader
and starting assumptions, `promise` the important understanding to deliver,
`frame` the explanatory vantage, `arc` the cognitive dependency/progression,
and `focus` the allocation of attention and emphasis. It is not an outline or
material plan: `arc` is not a section-order contract and `focus` is not
Research scope. Accepting a new Brief binds it to the current `DeliveryBasis`
and invalidates all downstream work. These fields have no compatibility
migration.

`report-construction-input` is the Constructor's default production input. Its
`context` contains Contract and accepted approach/finding/open-problem/gap semantics
with stable refs, but excludes paper inventory, representative-paper refs and source
inventories. Its optional `repair` is non-null only for a pending BRIEF rebuild and
contains the previous Brief plus neutral `problem`, optional `location`, and optional
`attribution_note`. Reader-originated feedback builds `problem` from frozen Phase 1
observation and reader effect, preserves Phase 1 location, and uses Phase 2 rationale
only as the attribution note. Call it
before initial construction and again before rebuilding a Brief. Targeted evidence
remains available through `delivery-inspect` and `delivery-read-source`.

`report-authoring-context` is Authoring's read-only production input. It returns a
thin accepted field-semantics projection of the current run: `state_revision`,
`lifecycle`, `contract`, `delivery_basis`, `approach_families`, `findings`, and
`open_problems`. It deliberately excludes paper inventory, representative-paper refs,
source inventories, authors, DOI, canonical URL, raw evidence locators, and open gaps.
It is narrower than the construction context: Authoring realizes the Brief, it does
not re-derive it. Use `delivery-inspect` for targeted Paper/PaperAnalysis detail and
`delivery-read-source` for an exact number, condition, equation, algorithm step,
author-stated limitation, or other necessary source detail. Targeted source access may
realize accepted semantics but may not create new substantive Research semantics.

`report-session-view` is a Runtime-owned, read-only projection of the current persisted
Delivery session for host resume and recovery. It returns current typed Brief,
Manuscript, frozen Blind Read, Reader Review/PASS, Integrity Review/PASS, their digests,
the Delivery basis key, render presence, and the existing Runtime-only pending action.
It does not mutate `ResearchRun` or `report_session.json`, change `state_revision` or
lifecycle, write captures/audit, add certification, or represent a new lifecycle stage.
It is an orchestration surface, not direct Fresh Reader input. Phase 1 still receives
only deliverable description, Audience, Review Guide, rendered Reader Surface, and
manuscript digest; Phase 2 still receives only frozen Blind Read, current Brief,
Contract, and Review Guide. Role isolation remains the Skill host's responsibility.

`submit-brief-insufficient` is Authoring's staged return path when the current Brief
cannot be faithfully realized. It requires an existing current Brief and accepts:

```json
{
  "feedback": [
    {
      "problem": "The comparison boundary is not realizable",
      "location": "Comparison"
    }
  ]
}
```

`location` is optional. Feedback describes the problem, not exact headings or a
prescribed structure. The command preserves the current Brief, clears any Manuscript and
all downstream review/render certification, and sets `BRIEF_REBUILD_REQUIRED`.
`report-construction-input` then returns the previous Brief plus this neutral feedback.
The exact same Brief digest cannot clear the obligation. This is operational session
state only and never mutates `ResearchRun`.

`put-report-manuscript` input contains `markdown` and optional `citations`. Markdown uses
tokens such as `{{cite:method}}`; each citation declares `citation_id`, `paper_ref`, and
optional `locator`. A new manuscript invalidates Blind, Reader, Integrity, and render
results. The Lean Brief carries no heading contract, so Python performs no heading-count,
heading-depth, or heading-order check and does not match the manuscript title against the
Brief. Authoring owns heading text, order, depth, and parent-child structure.

Authoring should use ATX syntax for the report title and every section heading (`# Title`,
`## Section`, `### Subsection`). Setext headings are outside this protocol.

When the report first formally introduces a named method/system whose retained primary
paper has canonical navigation, Authoring should write
`{{paper:method|Method Name}}` alongside `{{cite:method}}`. The identifier must have a
citation declaration and a matching structured citation token; navigation never replaces
claim support. Ordinary citations are not mechanically required to carry a navigation
token because not every cited paper introduces a named method/system.

`render-reader-preview` is read-only, deterministic, and available after the current
Brief and Manuscript are accepted. It renders internal citation/navigation tokens to the
same reader surface used for final delivery. A structured paper token becomes
`[Method Name](canonical_url)` on the paper's first navigation use. Without one, the
first rendered citation falls back to `[n](canonical_url)`; later citations are `[n]` and
locator text remains hidden. It returns the
source Brief and Manuscript digests, and does not persist an artifact, add a digest
authority, or create certification. The fresh Reader must receive this preview rather
than raw `{{cite:id}}` tokens; its results remain bound to the returned source
`manuscript_digest`.

Before Reader review, `put-report-manuscript` and preview run deterministic Presentation
preflight: citation declarations/tokens, internal-ref leakage, unsupported deterministic
tokens, fenced-block closure, and the supported mechanical Markdown-LaTeX delimiter
invariants. Presentation rejects rather than semantically rewriting content. It performs
no heading or outline check.

`submit-blind-review` accepts `received_understanding`, `manuscript_digest`, and
optional `blocking_issues`. Each blocking issue is a `ReaderIssue` with `observation`,
`reader_effect`, and optional `location`; it has no repair target and no
resolution condition. An issue blocks only when it materially damages primary cognitive
delivery or materially prevents the required professional finished-product quality;
isolated wording preferences do not block. Python freezes the complete result and
returns `blind_read_digest`.

`submit-reader-review` accepts the returned `blind_read_digest`, current `brief_digest`,
current `manuscript_digest`, a top-level `repair_target` (`MANUSCRIPT`, `BRIEF`, or
`null`), and a `rationale` (which may be empty for a PASS). Phase 2 receives the
frozen Blind Read result, the current Brief, the Contract, and the review guide —
it does not receive the manuscript or reader surface. The Contract lets Phase 2
detect a Brief that is internally coherent but omits a required delivery concern.
Phase 2 carries no `blocking_issues` — the frozen Blind Read owns the blockers. A mismatched Blind digest
is rejected. `repair_target = null` is a Reader PASS (rationale may be empty); a non-null
`repair_target` requires a non-empty `rationale`. If the frozen Blind Read has blockers,
Phase 2 cannot PASS: the guard examines the frozen Blind Read, not a Phase-2 issue
collection. Conversely, Phase 2 cannot create a repair target when Phase 1 reported no
blocking issue. A `MANUSCRIPT` or `BRIEF` repair target creates a pending repair obligation
that only a changed digest at that layer can clear. The compatibility runner does not
auto-converge: a `MANUSCRIPT` target is a resource stop (re-author and re-run), not an
auto-revise. Reader cannot attribute RESEARCH. Route `MANUSCRIPT` when the Brief already
correctly declares the needed cognition but the manuscript fails to make the target
reader form it, or when the manuscript has a material finished-product defect not caused
by Brief design. Route `BRIEF` when the Brief itself omits, distorts, or wrongly
organizes Contract-required cognition. The fresh reviewer, not Python, owns this
semantic attribution. Constructor then decides whether accepted semantics support a
Brief rebuild or Research must be reopened.

Once a Blind Read is frozen and before the matching Reader Review is submitted, no
semantic mutation may proceed — the frozen Blind must reach Phase 2. `put-report-brief`,
`put-report-manuscript`, `submit-brief-insufficient`, `submit-integrity-review`,
`render-certified-report`, and `publish-certified-report` are blocked until
`submit-reader-review` completes (read-only inspection and `submit-reader-review` itself
remain allowed). This is implemented on existing session facts; no new persisted stage
is introduced.

`submit-integrity-review` accepts `disposition`, `issues`, and optional `revise_target`.
It requires a matching current Reader PASS. `PASS` creates the version-bound Integrity
certification; `REVISE_DELIVERY` requires a `MANUSCRIPT` or `BRIEF` target;
`REOPEN_RESEARCH` confirms insufficiency but lifecycle transition remains the explicit
`reopen-research` command. A failed Integrity result cannot be overwritten with PASS on
the same versions: MANUSCRIPT repair requires a changed manuscript followed by Blind and
Reader again; BRIEF repair requires a changed Brief; REOPEN_RESEARCH blocks report
certification until the explicit transition. Integrity judges current research fidelity,
grounding, and verifiability against available Primary Source evidence; it does not audit
whether a historical `delivery-inspect` or `delivery-read-source` command was called.
This wording describes evidence, not a new persisted `Evidence` Domain entity.

`render-certified-report` revalidates the current DeliveryBasis, Brief, Manuscript,
Reader PASS, and Integrity PASS before running the deterministic citation renderer.
`publish-certified-report` revalidates those dependencies and the rendered content at
the artifact boundary. Integrity PASS freezes Brief and Manuscript; after publish only
validate and close are legal in that Delivery pass. Artifact metadata binds
`content_sha256`, DeliveryBasis, `publication_state_revision`, `brief_digest`,
`manuscript_digest`, and deterministic Reader/Integrity certification identities. These
certification digests prove role/version binding; they are not digests of private reviewer
reasoning. Validation checks content, provenance self-consistency, and exact equality
between publication revision and the current Delivery pass. The artifact is a pass-scoped
immutable certified snapshot; validation/close do
not authenticate an unpublished later draft. Runtime-owned sequencing and certification data live at
`workspace/runs/<run_id>/delivery/report_session.json`; this file has execution authority
but no Research semantic authority, never enters `state.json` / `ResearchRun` or
`ArtifactKind`, and must not be hand-edited. Non-authoritative observability captures
remain removable at `workspace/scratch/<run_id>/captures/report/`. Validate the
published artifact before closing.

`report_session.json` uses schema version 7. Any older Delivery session cannot continue
as a current certified session; older incompatible Delivery session schemas must rebuild
the Report Brief with `put-report-brief`, and missing semantics are never fabricated.
`ResearchRun`, `state.json`, and `DeliveryBasis` are not migrated or changed.

`reopen-delivery` returns a CLOSED run directly to DELIVERY, reusing the already
accepted Research State and the existing `DeliveryBasis`. It preserves the basis and
Research State and clears `outcome`, but starts a fresh mutable report-session pass;
prior published session certification cannot authorize a new render. The old canonical
artifact remains on disk but its `publication_state_revision` is stale for the reopened
pass, so `validate-delivery` and `close-run` reject it. Reopening does not create a
CompletionCheck or rerun Completion policy. A new full role certification and publication
at the reopened revision supersedes the canonical report and restores validation/closure.
Artifact content and metadata files are committed with unique same-directory temporary
files, `fsync`, and `os.replace`; no fixed `.tmp` name is shared by concurrent writers.

## Wiki projection and publication

```text
wiki-projection
wiki-build-context
wiki-active-constraints
wiki-inspect --run-id RUN --refs REF [REF ...]
prepare-wiki-validation --input FILE
wiki-semantic-validation-input --attempt-id ATTEMPT
submit-wiki-semantic-validation --input FILE
publish-wiki --attempt-id ATTEMPT
wiki-query --query TEXT [--limit N]
```

The Wiki is a rebuildable, non-authoritative prior over accepted Research State, not a
run artifact or a second research runtime. It never enters the lifecycle and is not a
required artifact. A run is eligible in `DELIVERY` or `CLOSED` only when its
`DeliveryBasis` is a `CompletionPassBasis`; partial authorization, `RESEARCH`, and
`COMPLETION_CHECK` are excluded. Wiki failure does not invalidate the report, mutate the
run, reopen Research, or replace a previously valid Wiki.

The Wiki subsystem additionally runs a **non-parametric self-correction loop**: build
failures are persisted to a Wiki Error Book (compiler failure memory only), which
projects OPEN entries as Active Constraints that shape the next build. The Error Book
never enters `ResearchRun` JSON or `WikiProjection`; it lives at
`<workspace>/wiki/error_book.json` with an append-only
`<workspace>/wiki/repair_ledger.jsonl`. A missing `error_book.json` initializes empty
(first-time / backward compat); a corrupt file fails closed
(`CorruptErrorBookError`) rather than silently resetting.

`wiki-build-context` returns the current authoritative projection **plus** active
constraints (OPEN Error Book entries only) in one call. CLOSED entries are absent. Use
this as the primary entry point for a build so the Builder sees both accepted cognition
and the protocol guards from past recurring failure categories.

`wiki-active-constraints` returns only the OPEN constraints, without the projection,
for lightweight re-checks.

`wiki-projection` returns the current authoritative projection of eligible runs. It
omits process, delivery, report, and full-analysis data. Each run carries its accepted
approaches, findings, open problems, and every retained Paper as compact metadata,
including `research_status` and `has_analysis`. `source_runs` identifies each source as
`(run_id, completion_check_ref)`, so report-only revisions, closure, and
`reopen-delivery` do not make accepted Research stale. `existing_layout` contains only
published Area/Page slugs, paths, titles, and Area scopes; it never contains old prose.

Use `wiki-inspect --run-id RUN --refs ...` for targeted depth after planning from the
compact projection. It reuses the stable-ref inspection primitive and permits Paper
(including its `PaperAnalysis`), ApproachFamily, LandscapeFinding, and OpenProblem from
an eligible source. It has no `expected_revision`, search, mutation, primary-source
read, or other side effect. Wiki prose remains only a prior: current Research must
re-establish evidence through its own Search and Primary Source Read.

`prepare-wiki-validation --input FILE` is the Builder's entry point to the
validation lifecycle. The Builder submits the draft `areas` (and optionally
`repair_of_attempt_id` to link a repair to a prior blocked attempt, §11). The
Runtime mints an opaque `attempt_id` (the caller cannot forge one, Problem C),
computes `draft_digest` (canonical SHA-256 over Area/Page slug/title/scope +
Page markdown/contributing_refs) and `projection_digest` (binds the authoritative
Wiki input — source_runs + approaches/findings/open_problems/papers, EXCLUDING
existing_layout prose), and runs a structural precheck. If structural issues are
found, the attempt is persisted as `STRUCTURAL_BLOCKED` with recorded samples
and the issues go to the Error Book; if structurally clean, the attempt is
`PENDING_SEMANTIC`, ready for the Validator. Input shape:

```json
{
  "areas": [
    {
      "slug": "retrieval",
      "title": "Retrieval",
      "scope": "Methods for retrieving relevant literature.",
      "pages": [
        {
          "slug": "methods",
          "title": "Methods",
          "markdown": "# Methods\n\nAccepted cross-run knowledge.",
          "contributing_refs": [
            {"run_id": "run_...", "research_ref": "finding_..."}
          ]
        }
      ]
    }
  ],
  "repair_of_attempt_id": "va-..."
}
```

`publish-wiki --attempt-id ATTEMPT` publishes the certified wiki build from a
CLEAN validation attempt. The Runtime takes only the persisted `attempt_id` —
the stored draft (the exact `areas` bound at `prepare-wiki-validation` time by
`draft_digest` + `projection_digest`) is the authority, eliminating the
validate-Draft-A / publish-Draft-B TOCTOU. The Runtime recomputes the current
projection and verifies the attempt's `projection_digest` still matches the live
universe; if the accepted source universe has changed since prepare time, the
attempt is marked STALE and publish is rejected (`StaleCertificationError`).

The `source_runs` and `areas` are no longer caller-supplied at publish time;
they come from the stored attempt. The original `areas` input shape (used at
`prepare-wiki-validation` time) is:

```json
{
  "areas": [
    {
      "slug": "retrieval",
      "title": "Retrieval",
      "scope": "Methods for retrieving relevant literature.",
      "pages": [
        {
          "slug": "methods",
          "title": "Methods",
          "markdown": "# Methods\n\nAccepted cross-run knowledge.",
          "contributing_refs": [
            {"run_id": "run_...", "research_ref": "finding_..."}
          ]
        }
      ]
    }
  ]
}
```

Area and Page slugs use `[a-z0-9]+(?:-[a-z0-9]+)*`. Each Page needs provenance to a
real approach, finding, open problem, or Paper in the matched projection. Internal
relative links may address Pages, Area indexes, or the root index, including cross-Area
links and fragments; they must resolve to a Markdown file inside the build. HTTP(S)
links are allowed, path escape and missing targets are rejected, and stable refs may
not leak into prose.

Python deterministically renders root and Area `INDEX.md` files and a compact
`papers.json` containing one record per retained Paper occurrence per run. Cross-run
duplicates are preserved. Manifest schema 2 records source bases, Area metadata, Page
paths/digests/provenance, and the `papers.json` digest. Publication uses a versioned
build plus atomic `current.json` pointer; any failed validation or swap preserves the
previous current build.

`wiki-query --query TEXT [--limit N]` reads the currently published Wiki and returns
grouped `area_hits`, `page_hits`, and `paper_hits`. Matching is deterministic
case-insensitive substring search over Area title/scope, Page title/body, and Paper
title/authors/DOI/arXiv. `limit` applies independently to each group. Query never calls
an LLM and never mutates run state.

### Wiki self-correction: semantic validation and the Error Book

The Wiki self-correction loop adds an independent semantic-validation boundary before
publication and a persistent Error Book that records recurring failure classes. The
Runtime is the authority for typed state, ref/category validation, persistence, and the
publication gate; the host agent supplies the semantic judgment. No external LLM SDK is
introduced.

`wiki-semantic-validation-input --attempt-id ATTEMPT` takes a persisted
`attempt_id` (not a raw `areas` tuple) and returns a provenance-bounded
per-page context: for each Page in the stored draft, its markdown plus the
accepted Research objects behind *its own* `contributing_refs` (resolved through
the Wiki projection's inspect primitive). This is page-local, not
entire-wiki-vs-entire-universe. The accepted objects are serialized via the
codec's canonical per-type serializers. The attempt must be in
`PENDING_SEMANTIC` (structurally clean); if the accepted source universe has
changed since prepare time, the Runtime raises `StaleCertificationError`.

`submit-wiki-semantic-validation --input FILE` takes the `attempt_id` and a
typed `issues` array — no caller-resubmitted `areas` (the stored draft is the
authority). The Runtime validates that each issue's `contributing_refs` belong
to that Page's draft source universe (page-local provenance, §8: each semantic
issue must name `area_slug`, `page_slug`, `page_path`) and that each `category`
is a known SEMANTIC category. Non-empty issues are recorded to the Error Book
and block publication (attempt status `SEMANTIC_BLOCKED`); an empty issues
array marks the attempt clean (status `CLEAN`), which authorizes `publish-wiki`
for that draft. Input shape:

```json
{
  "attempt_id": "va-...",
  "issues": [
    {
      "category": "CONDITIONAL_TO_UNIVERSAL",
      "observation": "Page states the gain is universal, but the source finding is conditional on long-horizon settings.",
      "contributing_refs": [
        {"run_id": "run_...", "research_ref": "finding_..."}
      ],
      "area_slug": "retrieval",
      "page_slug": "methods",
      "page_path": "retrieval/methods.md"
    }
  ]
}
```

The finite, fixed taxonomy is:

```text
STRUCTURAL: INVALID_PROVENANCE, DUPLICATE_SLUG, INTERNAL_REF_LEAK,
            BROKEN_INTERNAL_LINK, MANIFEST_INCONSISTENCY
SEMANTIC:   UNSUPPORTED_SYNTHESIS, CONDITIONAL_TO_UNIVERSAL,
            QUALIFICATION_LOSS, DISAGREEMENT_FLATTENED,
            CROSS_PAGE_CONTRADICTION
```

Structural issues are collected by the Runtime during `prepare-wiki-validation`
(structural precheck) and during `publish-wiki` (staging/manifest validation);
semantic issues are supplied by the host agent through
`submit-wiki-semantic-validation`. Both are recorded to the Error Book as typed
`WikiValidationIssue` values.

`publish-wiki --attempt-id ATTEMPT` requires the named attempt to be in `CLEAN`
status (prior semantic validation passed). It takes only the `attempt_id` —
the stored draft is the authority. The Runtime verifies the attempt's
`draft_digest` and `projection_digest` are consistent before publishing. On a
staging/manifest (infra) failure, it raises `WikiPublicationError` (infra
failures are NOT recorded to the Error Book, §22). On a clean complete build
(structural + prior semantic clean), it atomically publishes and calls
`record_clean` on all checked categories, advancing each OPEN entry's
`pass_count`; when `pass_count` reaches the threshold (default 2 clean cycles),
the entry is `CLOSED`. A `CLOSED` entry that reappears on a later build is
reopened.

The Error Book is **one logical entry per category** (stable `entry_id = "WE-<category>"`),
not per-occurrence: recurrence updates the same entry (`occurrence_count` increments,
`pass_count` resets to 0, a new sample is appended). This keeps the constraint set
finite and bounded.

## Revision and operational-limit failures

Semantic commands use optimistic `expected_revision`. Repository load/check/write runs
inside one per-run file lock, so two writers using the same revision cannot both commit.
On `RevisionConflictError`, view the lifecycle projection again and re-evaluate the
semantic batch.

Search and source access reserve an external attempt in independently locked
`usage.json` before calling the provider. Their success or failure never rewrites
`state.json` and never increments `state_revision`; responses use `observed_revision`.
If an operational limit is exhausted, viewing the run exposes the exact live usage
without manufacturing a semantic revision.

A failed `search-papers` attempt also surfaces the provider's already-sanitized
`failure_kind` (`AUTHENTICATION`, `RATE_LIMIT`, `UNAVAILABLE`, `INVALID_RESPONSE`, or
`OTHER`) and a safe `reason` string in the error JSON, and records both in the
`paper_search_attempt` audit event. The reason is a description of what the provider
returned or how it failed (e.g. "invalid paper search provider response: top-level
status must be success"), never the raw provider response or HTTP body. The raw
response is not persisted into audit or error state.
