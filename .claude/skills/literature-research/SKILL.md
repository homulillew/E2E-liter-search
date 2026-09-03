---
name: literature-research
description: Conduct deep, recoverable academic literature research with DeepXiv scholarly search, primary-source reading, explicit synthesis, independent completion checking, and cited report delivery.
---

# Literature Research

Use this skill when the user asks for an academic literature review, technical-route
survey, state-of-the-art analysis, research landscape, or evidence-backed technical
report. Claude is the semantic Researcher; the Python Harness is the deterministic
runtime for authority, persistence, stable references, provenance, accounting, and
validation.

Never edit `state.json`, usage ledgers, reading work products, event logs, or report
artifacts directly. All authoritative mutations must go through the Runtime capability
surface; host Web observations remain ephemeral until promoted with
`research_retain_papers`.

## Runtime adapters

The production Claude workflow uses the project-scoped `literature_research` MCP server.
The production entrypoint is `claude --agent main-researcher`; the
`main-researcher` agent preloads this skill via `skills:` frontmatter and holds
only Research tools, narrow Delivery Orchestrator tools, and the right to dispatch
the eight fixed specialist subagents. The compat `/literature-research` invocation
remains for development/diagnostics but is not an equivalent security boundary.
Use its typed `research_*`, `reader_*`, `completion_*`, `constructor_*`,
`authoring_*`, `blind_reader_*`, `brief_check_*`, `integrity_*`, and
`delivery_orchestrator_*` tools. Do not build temporary JSON files or invoke shell
commands for normal Agent operations. Every fixed Agent receives only its role tools.
The CLI is a developer/test compatibility adapter documented in the Developer / CLI
appendix of `RUNTIME_API.md`; it is not the production Agent command language.

The MCP adapter exposes tools under **bare** names (e.g. `research_view`), but
Claude Code's host renames each to a **host tool name** of the form
`mcp__literature_research__<tool>`. Agent `tools:` allowlists in
`.claude/agents/*.md` must use the fully-qualified host form, never the bare form.

## Read the protocol before acting

Read only the supporting material needed for the current stage:

- [Research protocol](references/RESEARCH_PROTOCOL.md): contracts, adaptive search,
  source reading, synthesis, recovery, and the outer loop.
- [Runtime API](references/RUNTIME_API.md): commands, JSON input shapes, revision
  handling, and error behavior.
- [Completion guide](references/COMPLETION_GUIDE.md): the independent completion
  boundary and PASS / CONTINUE / UNCERTAIN criteria.
- [Report construction guide](references/REPORT_CONSTRUCTION_GUIDE.md): the
  Constructor's editorial-design authority over the Lean Report Brief.
- [Report writing guide](references/REPORT_WRITING_GUIDE.md): the authoritative
  realization rules used by Authoring for both WRITE and REVISE actions.
- [Report review guide](references/REPORT_REVIEW_GUIDE.md): the two-phase Reader
  Gate and fault attribution.
- [Research integrity guide](references/RESEARCH_INTEGRITY_GUIDE.md): evidence-strength,
  benchmark, comparison, causality, recency, and high-risk claim checks used by the
  independent Research Integrity Reviewer.

## Start from the request

Treat `$ARGUMENTS` as the user's research request. If it is empty, ask for the topic,
intended audience, scope, and desired deliverable. Otherwise infer a conservative
initial Research Contract and state the important assumptions before creating it.

Convert the request into:

1. a precise mission;
2. independently checkable requirements;
3. an explicit in-scope / out-of-scope boundary;
4. a deliverable description;
5. required artifacts, normally `REPORT` for a written survey.

Do not encode fixed paper counts as completion conditions. Workload expectations can
guide exploration, but coverage, evidence quality, recency, contradiction handling,
and requirement satisfaction determine completion.

Before a production run, ensure setup and Doctor have already passed. In production call
`research_create_run` with the typed Contract fields.

All research work files stay inside the chosen workspace. Nothing the
Researcher writes — command inputs, captured stdout, or scratch notes —
belongs in the project root, the repository root, or the Skill directory.
See the Filesystem discipline section below for the exact layout.

## Filesystem discipline

All research work files are confined to the chosen workspace. Runtime owns authoritative
State, operational accounting, persisted reading work, and Delivery sessions. The
Researcher owns only its other disposable working files. Keep these apart so the project
root, repository root, and Skill directory stay clean.

```text
<workspace>/
├── runs/<run_id>/                 # Runtime-owned persisted run data
│   ├── state.json          # authoritative Research State — never hand-edited
│   ├── usage.json          # Runtime-owned operational accounting
│   ├── events.jsonl        # Runtime-owned audit history
│   ├── artifacts/          # Runtime-owned delivery artifacts (report, etc.)
│   └── delivery/
│       └── report_session.json  # Runtime-owned certification operations
└── scratch/
    ├── research-contract.json      # optional developer CLI input
    └── <run_id>/
        ├── inputs/                 # optional developer CLI inputs
        ├── captures/report/        # non-authoritative observability only
        └── reading/<assignment_ref>/
            ├── assignment.json     # immutable Runtime-owned work order
            └── result.json         # write-once paper-local result
```

Rules:

- Production Agents do not create command-input JSON or capture MCP stdout. Developer
  CLI inputs and captures, when used, remain inside `scratch/`.
- `scratch/` is non-authoritative and may be deleted without changing Research State,
  usage, events, or artifacts. Runtime-owned reading assignments/results are persisted
  there for crash recovery and parallel handoff, but they are still not global research
  cognition. Raw source output remains ephemeral; accept selected meaning into State
  through a `PaperAnalysis` rather than storing source text.
- `delivery/report_session.json` is Runtime-owned operational authority for report
  sequencing and certification. It must never be hand-edited by the Agent. It is not
  Research State, a ResearchRun field, an Artifact, or cross-run knowledge.
- Do not write research files to `/tmp`, the project root, the repository
  root, or anywhere under `<SKILL_DIR>`. The Skill directory ships read-only
  instructions and the Runtime; it never holds run data.

## Own the semantic outer loop

The Harness does not prescribe a fixed research finite-state machine. Claude owns an
adaptive outer loop:

```text
view current State and Contract
→ choose coverage discovery, Gap investigation, frontier challenge, or existing reading
→ apply the Materiality Gate and retain every surfaced material candidate
→ derive the Reading Frontier and select a small complementary reading wave
→ parallel paper-local Deep Read
→ Main Researcher reloads latest State and performs serial global synthesis
→ submit one atomic semantic mutation
→ reassess coverage, contradictions, Frontier, and Gaps from updated State
→ repeat, request completion, or explain a blocker
```

An empty initial Landscape, Gap set, and paper corpus are normal. The first iteration is
**Contract-driven broad discovery**, not a fake Gap such as "understand the whole field."
Use the mission, requirements, and scope to discover canonical terminology, surveys for
navigation, primary mechanism anchors, major alternative routes, recent frontier work,
and direct comparisons or challenges. Several search calls may belong to this cold-start
exploration; SearchHit observations do not need a State write after every call. Retain a
candidate whenever losing it could plausibly change a Contract-facing judgment, then
select a small complementary first wave from the retained Frontier. The Frontier may be
larger than that wave.

After the first synthesis, iterations usually start from a concrete uncertainty, but
Gap-driven search never monopolizes discovery. Three Search impulses remain legitimate:

1. coverage/Contract discovery for cold start, missing routes, terminology, and unknown
   unknowns;
2. Gap-targeted investigation of an uncertainty already visible in State;
3. challenge/frontier search for counter-evidence, negative results, boundaries, and
   recent alternative routes.

Each meaningful reading and synthesis cycle returns to State reassessment. Do not run a
pipeline where one broad discovery phase freezes a candidate corpus for all later work.
Also do not force a State mutation after every Search call: SearchHit is observation, not
research cognition. Choose the next Search or read from current State, not from the
previous action's momentum.

After every state-changing command, use the returned `state_revision` for the next
command. On a revision conflict, discard the stale plan, call `view`, and reason again.

## Keep discovery inside the research loop

A search call is not a research iteration. A cold-start broad sweep may contain several
queries before any State write, but it must produce a material retained Frontier, not a
frozen corpus or a reading-wave-sized retention cap. After each meaningful reading wave
and global synthesis: integrate durable State, reassess uncertainty, inspect the existing
Frontier first, and search again when it cannot answer the next question. Discovery,
Primary Source reading, synthesis, and reassessment interleave throughout the run.

The failure mode to avoid is staged batching: search broadly → retain all → analyze a
fixed corpus → synthesize once → request completion. A reading wave is useful, but it is
an Action between two global syntheses, not a persistent Batch entity, lifecycle state,
fixed paper count, or transaction identity.

### Candidate Promotion Gate

Retention is a semantic promotion decision, not a batch dump and not reading-wave
selection. Between discovery and `research_retain_papers`, apply the Materiality Gate independently:
retain every surfaced candidate whose loss could plausibly change a Contract-facing
judgment. Signals include a major route or distinct mechanism, canonical or representative
primary work, a competing/contradictory or negative result, a material experimental or
deployment condition, a recent frontier development, or evidence likely to change or
close a current Gap or Finding. A paper that merely repeats already adequate evidence in
a crowded region may remain an observation; this does not justify retaining all hits.

This is a semantic policy, not a Python score. The Harness has no `CandidateScore`, no
fixed retention ratio, and no coverage metric; it cannot judge materiality for you. The
gate exists so that every retained paper is one the Researcher is prepared to either
deep-read or explicitly retire — never one that sits unresolved because it was retained
on momentum. Retaining a paper is a commitment to close it (see Inspect before reading);
promote only what is worth that commitment. Conversely, a material candidate must not
remain only a transient SearchHit merely because it is not selected for the next wave.

Do not add or infer `Paper.importance`, an importance score, or a global Paper role.
Keep three decisions separate: Retain answers research materiality; reading-wave
selection answers current epistemic gain; Delivery later answers reader-facing
presentation salience. A retained paper cannot be discarded merely because another
paper now appears more important.

If a newly material search result resolves to an already-RETIRED Paper, `research_retain_papers`
does not reactivate it automatically. Re-examine whether the updated State makes further
investigation necessary, and if it does, explicitly set the paper back to `ACTIVE` with
`research_apply_mutation` before deep-reading or citing it again.

## Search through the local discovery channel

Use DeepXiv through `research_search_papers` as the sole production discovery
channel. Begin broadly, learn canonical routes and terminology, then expand by
mechanism and explicit date windows. This environment has no native
`WebSearch`/`WebFetch` channel in the production path; do not claim a Web
recall step, and never treat the absence of a Web channel as a Completion
blocker. If a host later adds Web tools, they would be an **optional extension**
for candidate discovery — never a Completion gate and never a substitute for
Harness source verification.

```text
foundation and route discovery → DeepXiv recent sweep (explicit date windows)
→ terminology / mechanism expansion from real results
→ route-specific and emerging-term searches → pagination / novelty reassessment
→ retain selected identity → Harness source verification → gap-driven follow-up
```

Keep this adaptive. For explicit latest/current/recent/SOTA requests, use
`date_from`/`date_to` windows in `research_search_papers`, extract real method
names, algorithms, benchmarks, authors, and emerging terms from the recent
results, and use them to drive expansion searches. When DeepXiv provider
coverage is clearly insufficient for the contract, persist a research-coverage
Gap describing the discovery provider's boundary instead of retrying
indefinitely or fabricating coverage.

Search output includes provider-reported `total_count`, and hits include publication
date as well as year when available. Use `total_count`, new unique identities, route
novelty, and recent-paper novelty to decide whether to page; do not mechanically exhaust
all results. A first page is discovery input, not proof of coverage, and local date
sorting of retrieved candidates is not a global latest-paper search.

DeepXiv hits are observations, not evidence. Follow up on any candidate through
the Harness itself: promote an important candidate with
`research_retain_papers`, using only verified provider metadata. Then use
`research_inspect_source` and `research_read_source` before formal analysis or
claims — search metadata never bypasses evidence access. If DeepXiv cannot
inspect a retained paper, record a source coverage gap rather than inventing a
fallback.

### Select the first and later reading waves

The first reading wave optimizes **map formation**, not an importance top-k. Prefer the
smallest complementary set that can reveal the field's structure: a survey or review for
navigation, primary seminal/canonical mechanism anchors, distinct candidate mechanisms,
recent frontier work, and a comparison, negative result, or challenge where available.
A survey supplies terminology and pointers; it does not replace Primary Source authority
for technical claims. This small wave is selected from the retained Frontier; it is not a
rule to retain only that many candidates.

Later waves optimize the value of the next cognitive update. Consider relevance to the
current uncertainty, evidence complementarity, comparability, route and condition
diversity, disconfirmation value, and whether the papers can be synthesized coherently.
Before searching, check whether unresolved retained papers already cover the need. Select
the smallest complementary wave likely to change, validate, or close an important
judgment; do not impose a fixed batch size or retry count.

## External Discovery Failure Closure

A tool invocation is not a usable discovery outcome, and a usable discovery outcome
is not the same as the research objective being satisfied. When DeepXiv fails or
returns a clearly inconclusive result, close the loop
explicitly before deciding whether the research uncertainty is resolved:

```text
failure / inconclusive outcome
→ bounded diagnosis / recovery (semantic, not a fixed retry count)
→ reassess the original research uncertainty
├── resolved → continue (no Gap)
└── unresolved + contract-material → put-gap (describe the research consequence)
```

A failed tool call does **not** automatically create an InvestigationGap. Only an
**unresolved, contract-material research consequence** becomes a Gap — describe the
research consequence, never the tool log. Tool-failure history stays in the host
observation stream and the bounded operational projection (`research_audit_history`), never in
`ResearchRun`. Persist decisions, not trajectories. When DeepXiv coverage itself is
the boundary (the provider cannot reach a part of the field the contract needs),
persist a research-coverage Gap stating exactly which discovery coverage is missing,
rather than retrying indefinitely.

See `references/RESEARCH_PROTOCOL.md` for provider-specific diagnosis and recovery
guidance (DeepXiv `failure_kind` semantics, inconclusive-outcome diagnosis,
known-target control query, and Gap creation / resolution semantics).

## Inspect before reading

For a retained paper, call `research_inspect_source` first to obtain provider-supported
sections. Then call `research_read_source` with a targeted locator for methods,
experiments, limitations,
or another specific need. Read the full source only when the structure is unavailable
or broad context is genuinely necessary.

This is the Primary Evidence Gate: a `PaperAnalysis` with mechanism-level claims,
empirical results, or detailed comparisons must rest on `research_inspect_source` /
`research_read_source` evidence, not on the abstract or search metadata that selected the
paper. A paper may be retained on abstract alone, but its detailed analysis may not
be written from the abstract. If primary-source access fails, record a source coverage
gap rather than manufacturing analysis from discovery metadata. `SourceContent` is
ephemeral; convert the evidence that matters into a concise `PaperAnalysis` whose
contributions, key results, and limitations are `GroundedStatement` values with their
own useful locators. Zero locators is structurally valid when no targeted locator
applies. `key_locators` exists only as a backward-compatibility fallback for persisted
V1 State; do not populate it or dual-write it in new V2 analyses.

### Deep Reading Control Loop

A retained paper has four states, and the loop must drive every retained paper to one
of the two closed states before Completion:

```text
SearchHit (ephemeral observation)
  → ACTIVE + analysis=None   (durable unresolved candidate)
  → ACTIVE + analysis         (integrated: PaperAnalysis written)
  → RETIRED + retirement_reason   (explicitly closed: why this run no longer uses it)
```

The Deep Reading Control Loop is how papers move out of the unresolved middle state.
Select a coherent reading wave from the current Frontier. For each paper, call
`research_create_reading_assignment` with the current basis revision, a specific focus,
and minimal context, then invoke one `deep-reader` with the returned `assignment_ref`.
**At most 4 `deep-reader` Agents may be active at once.** A reading wave may contain
more than 4 papers; dispatch it in batches of ≤ 4 and let each batch converge before
dispatching the next. On overload / rate-limit / provider 503, keep the assignment —
it stays reusable — let active readers converge, then retry with a smaller batch;
never discard an assignment to "restart" it. This LLM-agent dispatch policy is
deliberately separate from `LITERATURE_RESEARCH_PROVIDER_CONCURRENCY`, which only caps
concurrent provider HTTP calls inside the Runtime. Readers run through the shared
project MCP connection. If execution is sequential, preserve the same assignment and
authority boundary.

The immutable assignment and write-once `DeepReadResult` are persisted under Runtime
scratch for recovery and exact paper binding. They are non-authoritative work products,
not Research State. Each Reader reports paper-local understanding, source locations, the
answer to the current uncertainty, and unexpected discoveries, then returns only its
submission receipt. The Main Researcher loads the full result through
`research_get_reading_result`. A Reader never decides global taxonomy, Findings,
OpenProblems, Gap resolution, or Delivery emphasis, and never mutates State.

The unresolved candidates — `ACTIVE + analysis is None` — are the **Reading Frontier**.
It is a derived view of current State, not a persisted queue: ReadingAssignments do not
constitute a second State model or change Frontier membership. At any moment the Frontier is
"every retained paper that is neither integrated nor retired." A material candidate on
the Frontier cannot silently disappear: it must end `ACTIVE+analyzed` or
`RETIRED+reason`. Retiring a paper is itself a research act: a
`research_apply_mutation` paper-status update records a durable `retirement_reason` (why this run no longer
investigates or cites it) so a fresh Completion Checker and a resumed session can see
candidate closure, not an unexplained gap.

Close the loop on every Frontier paper before requesting Completion. Either deep-read
and integrate it, or retire it with a defensible reason tied to the current Contract and
landscape. A paper left `ACTIVE + analysis=None` at Completion time is a structural
contradiction: State claims it belongs to the corpus, yet no paper-level understanding
has been formed. Runtime rejects `research_request_completion` while any ACTIVE paper lacks
a `PaperAnalysis` — analyze or retire it first.

After the readers finish, the Main Researcher reloads the latest authoritative State.
It alone performs cross-paper synthesis and decides PaperAnalysis, Approach, Finding,
OpenProblem, Gap, source-relation, and Paper-disposition changes. Reader work and
source-access accounting do not advance `state_revision`, so never equate a cognitive
reading wave or operational usage with a semantic revision. Other semantic writers can
still conflict; on conflict, reload and re-synthesize. Python never semantically merges
stale reader outputs.

When admitting reader understanding into durable State, use the Run's primary working
language in a natural, compact, technically accurate form. Normalize obvious
translationese and private shorthand without changing meaning or grounding; preserve
canonical English rather than inventing an awkward translation. The detailed boundary
belongs to `RESEARCH_PROTOCOL.md`.

## Perform serial global synthesis

Synthesis is part of each research iteration, not a final stage. After a meaningful
reading wave, the Main Researcher reloads current State, compares the paper-local
understandings, and submits one `research_apply_mutation` describing the desired final
semantic changes:

- `PaperAnalysis` records what a retained paper contributes, shows, and fails to show.
- `ApproachFamily` groups methods sharing a real mechanism, not merely vocabulary.
- `Finding` records a supported cross-paper technical judgment.
- `OpenProblem` records an unresolved field-level question supported by the landscape.
- `InvestigationGap` records work still required for this run or contract.

An Open Problem belongs to the researched domain. A Gap belongs to the current research
process. A Gap's `requirement_refs` explain why it is Contract-material; its
`related_refs` point to the Paper, Approach, Finding, or OpenProblem from which the
uncertainty arises. Do not store queries, priorities, assigned agents, or batch IDs in a
Gap. Before resolving one, materialize what was learned in PaperAnalysis/Landscape;
`resolution` records why the run-local unknown can close, not the field knowledge itself.

Use source relations (`SUPPORTS`, `CHALLENGES`, `QUALIFIES`) and locators to preserve
evidence boundaries relative to the **current** Finding/OpenProblem statement.
Refining a statement may require re-evaluating its old relations.
`GroundedStatement` binds a paper-local statement to Primary Source locations;
`LiteratureSource` binds a field-level statement to a Paper/location. Neither is a
confidence or evidence-entity system.

Keep semantic identity explicit: refine a continuous object under its stable ref; create
or retract objects when the proposition, mechanism, or unknown truly changes. Approach
restructuring requires a caller-specified final graph; the deprecated
`merge-approach-family` performs no semantic rewrite. Deterministic Paper identity
reconciliation remains separate. See `references/RESEARCH_PROTOCOL.md` for the Finding,
Approach, Gap, OpenProblem, and source-relation edge cases.

Retractions and paper retirement require a concise semantic reason, recorded in audit
history rather than stored as object version fields. The batch is a set of desired
changes: transaction-local `@aliases` allow newly created objects to refer to one
another, caller tuple order is not a workflow, and only the final proposed aggregate
must satisfy the reference graph. A dangling final ref rejects the entire commit.

A landscape object may only cite a paper that is `ACTIVE` and has a `PaperAnalysis`:
`put-approach-family` rejects a representative paper that is RETIRED or unanalyzed, and
`put-finding` / `put-open-problem` reject a `source.paper_ref` in the same state. This
keeps landscape evidence grounded in primary-source understanding rather than search
metadata. Conversely, a paper still cited by the landscape or a Gap's `related_refs`
cannot be retired. In a global synthesis, rewrite/retract all affected semantic objects
and retire the Paper in the same atomic mutation. Python validates the final graph and
never chooses replacement evidence. Fine-grained commands remain for simple/debug
compatibility, but a reading-wave synthesis should prefer `apply-research-mutation`.

For a deep technical-route survey, normally seek multiple query formulations, more
than one representative method per major route where the literature permits it,
seminal and frontier evidence, competing results, deployment conditions, and explicit
unknowns. These are exploration heuristics, never mechanical completion thresholds.

For an explicitly deep or comprehensive technical-route survey, a corpus of only a
few investigated papers is normally insufficient unless the scope is genuinely narrow.
Tens of deduplicated search candidates across multiple adaptive searches are a normal
exploration scale for a broad field survey. Before requesting Completion from a much
smaller corpus, the Researcher must be able to explain from the Contract and current
landscape why the scope is narrow enough that additional search is unlikely to reveal
a major route, representative method, disagreement, or recent frontier development.
This is workload guidance, not a paper-count or Completion threshold.

Before requesting Completion for a latest/recent task, answer from the retained corpus:
the newest relevant paper date, the searched recent window, the frontier queries used,
whether emerging terminology triggered follow-up searches, and whether pagination added
recent work. This is a Researcher self-check; the fresh Completion Checker judges only
retained state and the structured landscape. There is no Web counter-search step in the
local production path; discovery coverage is judged from the DeepXiv-driven search
record.

## Resume from authoritative state

When resuming, ignore conversational memory as authority. Recover from:

1. `orchestrator_run_status` for cross-lifecycle routing metadata only;
2. `RESEARCH` → `research_view`; `COMPLETION_CHECK` → fresh completion checker with
   only `run_id` (the pending ref is routing confirmation, and the checker resolves
   authoritative input through `completion_view`); `DELIVERY` →
   `delivery_orchestrator_status`; `CLOSED` → stop;
3. `research_list_reading_work` for a bounded, paginated inventory of this run's
   persisted reading work (`assignment_ref`, `paper_ref`, `basis_revision`, `focus`,
   `has_result`, `result_digest`): reuse still-valid pending/completed assignments,
   re-fetch completed results through `research_get_reading_result`, and re-dispatch
   only the assignments that are genuinely missing. It is a read-only operational
   projection: it never writes Research State and never advances `state_revision`;
   when `scratch/` is absent it simply returns an empty listing and the Reading
   Frontier is rebuilt from Research State;
4. `research_inspect` for exact objects behind stable references when in Research;
5. targeted source reads when evidence must be rechecked;
6. `research_audit_history` for prior search queries, pagination, filters, and external attempts.

Raw discovery results are not recoverable state. Do not repeat searches blindly;
rerun a needed search after resume only when a frontier gap remains unresolved. The
`scratch/` directory is disposable: if it is missing or deleted, recover from the
authoritative `runs/<run_id>/` state alone — `research_view`, `research_inspect`, and
`research_audit_history`
rebuild the working context without any scratch file.

## Request independent completion

When the Research Contract appears satisfied, call `research_request_completion`.
Completion is a
feedback boundary, not a loop counter: a CONTINUE verdict names concrete blocking gaps
that the Researcher resolves by returning to the loop, and a PASS authorizes Delivery.
There is no forced number of research iterations before completion is allowed, and a
CONTINUE does not reset a counter — it returns specific repair work to the loop.

Before requesting completion, close the Reading Frontier: every retained paper must be
`ACTIVE+analyzed` or `RETIRED+reason`. The Harness enforces this as a hard gate —
`research_request_completion` is rejected while any ACTIVE paper lacks a `PaperAnalysis`, listing
the unresolved candidates. Analyze or retire them first. This is deterministic state
consistency, not a paper count or a sufficiency score: the gate asks "is the corpus
closed?" not "is the corpus large enough?"

After `research_request_completion`, spawn a fresh fixed `completion-checker` Agent with
only `run_id`; it has not participated in the research loop and follows
[COMPLETION_GUIDE.md](references/COMPLETION_GUIDE.md).

The fresh Completion Checker may only:

- call `completion_view`;
- call `completion_inspect` for exact retained objects;
- call `completion_read_source` for targeted evidence verification;
- submit PASS, CONTINUE, or UNCERTAIN through `completion_submit`.

`completion_view` exposes every retained paper — not only representative ones — as a
per-paper closure summary (`research_status`, `has_analysis`, `retirement_reason`).
Detailed `PaperAnalysis` stays behind `completion_inspect`. This ensures that unresolved
candidates cannot disappear from Completion judgment. The fresh checker sees the whole
corpus and must judge candidate closure — whether each retired paper's reason is
defensible and whether the analyzed set actually supports the landscape — not merely
whether the read papers were enough.

The checker evaluates both directions. **Forward research sufficiency** asks whether the
State covers the Contract's major field structure, key uncertainties, contradictions,
frontier, open Gaps, and retained-candidate closure. **Backward Delivery sufficiency**
asks whether a fresh Delivery Agent, forbidden to do new research, could explain why the
field exists, distinguish the major mechanisms, state conditional cross-paper findings
and real Open Problems, drill into representative Papers' mechanisms/results/limits and
their Primary Source locations, and reorganize the same knowledge for different readers.
This is semantic judgment, never a Python score or paper-count threshold.

It must not search, retain papers, mutate research objects, or inherit the Researcher's
private reasoning. It must not perform broad discovery of any kind. CONTINUE must
identify concrete blocking gaps; control then returns to Research. UNCERTAIN is used
when available evidence cannot justify either PASS or a specific repair plan. PASS alone
authorizes complete Delivery.

## Deliver a report

Delivery turns an accepted Research State into a certified reader-facing report. Keep
semantic judgment inside the role-specific guides; this section only orchestrates role
isolation, command order, repair routing, and Runtime authority.

Load the four authority documents separately. Each governs one role and should not be
substituted for another:

```text
${CLAUDE_SKILL_DIR}/references/REPORT_CONSTRUCTION_GUIDE.md   → Report Constructor
${CLAUDE_SKILL_DIR}/references/REPORT_WRITING_GUIDE.md        → Authoring (WRITE / REVISE)
${CLAUDE_SKILL_DIR}/references/REPORT_REVIEW_GUIDE.md         → Fresh Reader
${CLAUDE_SKILL_DIR}/references/RESEARCH_INTEGRITY_GUIDE.md    → Research Integrity Reviewer
```

Do not duplicate a role guide's semantic policy into another role or into this
orchestration layer. The guides own semantic judgment; the Skill owns orchestration; the
Harness owns deterministic authority.

### Role isolation

The authority boundary is:

```text
accepted Research State → substantive research semantics
Report Constructor       → Brief cognitive design
Authoring                → manuscript realization
fresh Blind Reader       → Phase 1 received understanding
different fresh Brief-check Reader → Phase 2 attribution
Integrity Reviewer       → research-fidelity certification
Harness                  → sequencing, persistence, digests, validation, publication authority
```

The fixed `report-constructor` starts from `constructor_get_input` and follows
`REPORT_CONSTRUCTION_GUIDE.md`. Targeted Delivery evidence access remains available under
that guide's research boundary.

The fixed `report-author` starts from `authoring_get_input`, the current Lean Report Brief, and
`REPORT_WRITING_GUIDE.md`. It owns the concrete document structure, technical
materialization, evidence placement, and presentation choices. Use `authoring_inspect` /
`authoring_read_source` only for targeted paper-level detail or verification needed to
realize accepted semantics, never to form new Research semantics.

State and Brief wording are not prose authority. Authoring re-expresses their accepted
semantics as mature target-language prose and performs the Writing Guide's target-language
finished-product read before Fresh Reader; this creates no new stage or artifact.

The fixed `report-reader-blind` follows Phase 1 of `REPORT_REVIEW_GUIDE.md` and sees only
deliverable description, target Audience, rendered Reader Surface, and version binding.
After it freezes the Blind Read, spawn a different fresh fixed
`report-reader-brief-check`. Phase 2 sees only the frozen Blind Read, current Brief,
Contract, and version binding; it cannot see the Manuscript or Reader Surface.

Research Integrity Reviewer follows `RESEARCH_INTEGRITY_GUIDE.md`. It may inspect current
Delivery state, retained Research objects, and targeted Primary Sources as needed for
research-fidelity review. It does not broad-search, retain papers, mutate Research State,
or create new Research semantics.

Main starts recovery with `orchestrator_run_status`, then uses
`delivery_orchestrator_status` only after lifecycle routing selects Delivery. The full persisted
report session is not a production Agent input and is never passed to any role.

### Lean Report Brief

The Lean Report Brief is the single Delivery-semantic bridge between accepted Research
State and manuscript realization. It declares the intended reader cognition; it is not
Research State, a document outline, or a material plan.

Its five fields are:

```text
audience
promise
frame
arc
focus
```

`arc` expresses cognitive dependency / progression rather than a section-order contract.
`focus` expresses reader-attention emphasis rather than the report's research scope.
Detailed field semantics belong only to `REPORT_CONSTRUCTION_GUIDE.md`.

The Contract determines what the delivery must answer. The Brief declares what the target
reader should understand and the cognitive design for getting there. Authoring owns the
concrete headings, hierarchy, section order, paragraphs, representative papers, evidence,
tables, formulas, and local explanation depth that realize that intent.

The Runtime may persist the Brief as Delivery-session work product and bind it by digest,
but the Brief is not part of `ResearchRun` semantics, has no stable Research identity or
`ArtifactKind`, and never becomes cross-run knowledge.

### Production path

Use the staged production path:

```text
constructor_get_input
→ fresh report-constructor
→ constructor_submit_brief
→ authoring_get_input
→ fresh report-author
   ├─ success → authoring_submit_manuscript
   └─ Brief insufficient → authoring_submit_brief_insufficient
                            → constructor_get_input
                            → revised Brief
→ blind_reader_get_input
→ fresh report-reader-blind
→ blind_reader_submit
→ brief_check_get_input
→ different fresh report-reader-brief-check
→ brief_check_submit
   ├─ PASS
   ├─ MANUSCRIPT → re-author
   └─ BRIEF → reconstruct Brief
→ fresh integrity-reviewer via integrity_get_input
→ integrity_submit
   ├─ PASS → delivery_orchestrator_render_certified
   ├─ REVISE_DELIVERY(MANUSCRIPT) → Authoring → fresh Reader cycle → Integrity
   ├─ REVISE_DELIVERY(BRIEF) → Constructor → Authoring → fresh Reader cycle → Integrity
   └─ REOPEN_RESEARCH → delivery_orchestrator_reopen_research → Research loop
→ delivery_orchestrator_publish_certified
→ delivery_orchestrator_validate
→ Wiki Delivery (see references/WIKI_BUILD_GUIDE.md)
→ delivery_orchestrator_close
```

These are actions inside `DELIVERY`, not additional Research lifecycle states or a report
FSM. When resuming Delivery, use `delivery_orchestrator_status` and invoke the indicated
fresh fixed role; never recover by handing a full session projection to Main or a role.

Every role `*_get_input` returns a Runtime-computed `input_digest`. Pass that exact
digest to the matching submit tool. A changed Delivery basis, Brief, Manuscript, frozen
Blind Read, Contract projection, or repair basis makes prior work stale and Runtime
rejects it; the role must be invoked fresh from a new input.

### Repair routing

If Authoring determines under `REPORT_WRITING_GUIDE.md` that the current Brief cannot be
faithfully realized, call `authoring_submit_brief_insufficient` with neutral `problem`, optional
`location`, and only when applicable an optional `attribution_note`. Do not send
Authoring-private implementation choices, exact heading proposals, paper lists, or local
rewrite instructions upstream. Reader-routed repair must preserve the original observation,
reader effect, location, and the Phase 2 attribution rationale separately. The next
`constructor_get_input` returns the previous Brief plus the repair feedback.

Fresh Reader only routes `MANUSCRIPT | BRIEF`; it never targets Research. A Manuscript
target returns to Authoring. A Brief target returns to Constructor. The Reader's semantic
attribution rules live only in `REPORT_REVIEW_GUIDE.md`.

Integrity may return `PASS`, `REVISE_DELIVERY(target=MANUSCRIPT|BRIEF)`, or
`REOPEN_RESEARCH`. Its earliest-fault attribution rules live only in
`RESEARCH_INTEGRITY_GUIDE.md`. Route `MANUSCRIPT` to Authoring and `BRIEF` to
Constructor. `REOPEN_RESEARCH` is a review disposition, not the lifecycle transition
itself: after submitting that result, call `delivery_orchestrator_reopen_research` before
returning to the Research loop.

When accepted Research semantics are insufficient for a required Delivery cognition:

```text
Authoring detects upstream insufficiency
→ authoring_submit_brief_insufficient
→ Constructor decides rebuild vs Research insufficiency
   ├─ rebuild → new Brief
   └─ Research required → constructor_request_research_reopen
                          → delivery_orchestrator_reopen_research → Research loop

Fresh Reader
→ never reopens Research directly

Integrity
→ may return REOPEN_RESEARCH when accepted State itself is insufficient
→ submit that disposition
→ delivery_orchestrator_reopen_research
→ Research loop
```

Delivery may reorganize, explain, compress, or technically materialize accepted semantics,
but it cannot create new consensus, stronger generalization, new Approach relationships,
new Open Problems, or other substantive Research judgments.

### Reader isolation and certification

Each Reader phase uses a fresh Reviewer instance. Phase 1 is frozen before Phase 2 sees
the Brief; the frozen Blind Read result is the only bridge between the phases. Phase 2
must not rewrite the Blind Read or re-open the Manuscript.

A Reader review cycle either PASSes or returns one repair target. The Harness does not
auto-revise or semantically converge the report.

Reader PASS is bound to the current `(brief_digest, manuscript_digest)` pair. Integrity
PASS is bound to the current Delivery basis and the same current Brief / Manuscript
versions. Changing the Brief or Manuscript invalidates downstream certification and
requires the affected gates to run again. Reader phases use fresh Reviewer instances as
specified by `REPORT_REVIEW_GUIDE.md`; Integrity must be re-run against the new current
versions.

A frozen Blind Read with blocking issues cannot become a Phase 2 PASS. A pending repair
obligation must be cleared by a genuinely changed work product at the targeted layer;
submitting different review JSON for the same version does not clear it.

Runtime-owned sequencing and certification state lives under:

```text
runs/<run_id>/delivery/report_session.json
```

It has operational authority only. Never hand-edit it or treat it as Research truth,
ResearchRun state, an Artifact, or cross-run knowledge. Recover it through the
role-scoped inputs and `delivery_orchestrator_status`; scratch captures are observability, not
continuity authority.

Canonical role submissions are safely retryable: the same `input_digest` and canonical
payload returns the original status; a different payload conflicts and stale input cannot
be rebound. Phase 1 Reader issues retain observation, reader effect, and location through
repair; Phase 2 rationale is only an attribution note. Production MCP omits legacy
submission aliases that used to auto-fill a current digest; their CLI forms remain
developer compatibility.

Runtime serializes every report-session read-modify-write under
`runs/<run_id>/delivery/.report_session.lock`, validates the latest stage and digests
inside that lock, and commits through a unique same-directory temporary file plus
`fsync` and `os.replace`. Provider/source/Agent work never runs under this lock.

### Presentation and publication

`blind_reader_get_input` deterministically renders the reader-facing projection of the
current Manuscript. Phase 1 receives that surface through its bounded input, never raw
citation/navigation tokens or the Manuscript object.

When formally introducing a named method or system whose retained primary paper has
canonical navigation, Authoring may emit the structured paper-navigation token beside its
supporting structured citation. Presentation resolves canonical URLs; Authoring must not
hand-build URLs or bibliography. Navigation never substitutes for claim support. See
`RUNTIME_API.md` for token shapes and exact command schemas.

Editorial quality is judged semantically by Authoring and Fresh Reader under their own
guides. The Harness validates deterministic mechanics and authority boundaries, not prose
quality, heading aesthetics, paragraph rhythm, or table taste.

Only run `delivery_orchestrator_render_certified` after matching current Reader and
Integrity PASS. Then call `delivery_orchestrator_publish_certified`, followed by
`delivery_orchestrator_validate`. Close the run through `delivery_orchestrator_close` only
after Delivery validation succeeds.

Integrity PASS freezes the current Brief and Manuscript. Publication creates a pass-scoped
immutable certified snapshot whose metadata binds DeliveryBasis, publication
`state_revision`, content, Brief/Manuscript versions, and Reader/Integrity certification
identities. Each certification digest is a version-binding proof, not a digest of private
reviewer reasoning. `report_session.json` remains a mutable,
non-authoritative work product, but no work-product mutation is legal after publication
in the same Delivery pass. A developer reopen starts a fresh report-session pass; the old
canonical artifact is stale for that pass, and successful new publication supersedes it.

Source MCP tools inline at most 48,000 characters. Production declares the same
Claude-specific host threshold in each source tool's
`_meta["anthropic/maxResultSizeChars"]`; over-limit reads fail closed and require a
narrower locator.
Restricted Agents must narrow the source request, never obtain `Read` or filesystem access.

Developer-only explicit recovery may reopen a CLOSED run into Delivery without reopening
Research; this API is intentionally absent from production Agent allowlists.

## Wiki Delivery before closure

After certified Report publication and `delivery_orchestrator_validate`, complete Wiki
Delivery while the run is still in `DELIVERY`, then call
`delivery_orchestrator_close`. The Wiki is a rebuildable,
non-authoritative prior over accepted Research State, not a run artifact or a second
runtime. Eligible sources are `DELIVERY` or `CLOSED` runs backed by
`CompletionPassBasis`; partial authorization and active Research/Completion runs are
excluded. Wiki failure never invalidates the report or reopens Research.

Before synthesis, load `references/WIKI_BUILD_GUIDE.md` as the Wiki Builder's
semantic authority — it is the single canonical copy in this installation. Do not
reproduce its semantic policy in Runtime code.

Run `wiki_projection`, preserve its `source_runs` values identified by
`(run_id, completion_check_ref)`, and use its compact Landscapes, all retained Paper
metadata, and optional structure-only `existing_layout` hint. Plan only the transient
Area/Page structure described by the guide. Use `wiki_inspect`
only for selected Paper, ApproachFamily, LandscapeFinding, or OpenProblem depth; it is
read-only and never substitutes for current-run Primary Source grounding.

Synthesize `WikiAreaDraft` values with Page provenance, then enter the
validation lifecycle. The Builder calls `prepare_wiki_validation` with the
draft `areas`, which mints a persistent `attempt_id` binding the exact draft
(`draft_digest`) and the accepted source universe (`projection_digest`) and
runs a structural precheck. The Builder then dispatches the independent
`wiki-validator` agent with that `attempt_id`; the Validator fetches the
provenance-bounded per-page context via `wiki_semantic_validation_input` and
submits typed semantic issues or clean via `submit_wiki_semantic_validation`.
The Builder cannot self-certify (role separation, §13). On a clean verdict,
the Builder calls `publish_wiki` with the `attempt_id`; Runtime verifies the
stored draft and projection digests, renders root/Area indexes and
`papers.json`, validates links and digests, and atomically publishes the
build. On mismatch (stale projection), rebuild from a fresh projection.

Re-express accepted cognition in natural target-language technical prose; do not copy
State wording mechanically, and preserve canonical English when a forced translation
would be awkward or ambiguous. This lexical freedom never raises the accepted semantic
ceiling defined by the Wiki Build Guide.

If Wiki validation or publication fails, correct the draft and retry. The previous Wiki
and the valid Report remain intact; do not automatically reopen Research. See
`RUNTIME_API.md` for the exact commands and input shape.

The Wiki subsystem also runs a **non-parametric self-correction loop**: build failures
are persisted to a Wiki Error Book (compiler failure memory only), which projects OPEN
entries as Active Constraints that shape the next build. The loop is
build → prepare (structural precheck) → semantic validation (independent
wiki-validator agent) → publish → on failure record to Error Book and repair →
on clean advance the entry's pass_count toward CLOSE → rebuild. Builder and
Validator are separate agent roles (§13): the Builder prepares and publishes;
the Validator validates; they are coupled only by the persistent `attempt_id`.
This is failure-driven constraint activation, not parameter learning: accepted
Research State remains the sole semantic authority, and the Error Book never
enters `ResearchRun` JSON or `WikiProjection`. The Runtime owns typed state,
ref/category validation, persistence, digest binding, and the publication
gate; the host agent supplies the semantic judgment. No external LLM SDK is
introduced. See `references/WIKI_BUILD_GUIDE.md` §8–§9 and the Wiki
self-correction section of `references/RUNTIME_API.md` for the full lifecycle.

## Developer / CLI appendix

Production Agents do not invoke the CLI. Developers may use `scripts/harness.py` for
setup, tests, manual diagnosis, compatibility, and the explicit `reopen-delivery`
recovery API. Full command schemas live in `RUNTIME_API.md`.

Generic `delivery-view`, `delivery-inspect`, `delivery-read-source`, report-session,
preview/render/publish/validate/close, and reopen commands are CLI-only diagnostics or
compatibility operations. They are absent from the production MCP server. Do not pass a
full session projection to any production Agent.
`report-session-view` is for host/orchestrator recovery only in developer diagnostics.
Do not pass the full session projection to Main or any fixed Delivery role.

Use developer `reopen-delivery` only when regenerating or improving a report from a
`CLOSED` run without reopening accepted Research. It preserves the accepted
`DeliveryBasis` but starts a fresh mutable report-session pass. The prior canonical
artifact is a pass-scoped snapshot and fails validation against the new publication
revision; rebuild the Brief and obtain fresh version-bound review and Integrity
certification before publishing its replacement.

### DeepXiv credential setup

The DeepXiv credential is a user-level install setting, not part of any
ResearchRun. If `doctor` reports that the DeepXiv credential is missing, ask
the user to run:

```text
python "<SKILL_DIR>/scripts/harness.py" configure-token
```

The command stores the token at:

```text
~/.literature-research/deepxiv-token
```

Do not ask the user to modify shell profiles, registry settings, `.env` files,
workspace files, or Skill files. The Harness reads that file back when
`DEEPXIV_TOKEN` is not already in the process environment, so the DeepXiv
providers need no changes. An explicit `DEEPXIV_TOKEN` environment variable
always takes precedence and is never overwritten. After `configure-token`,
rerun `doctor` to confirm.

### CLI failure behavior

The adapter emits one JSON object to stdout. Successful commands return `"ok": true`.
Failures return nonzero and machine-readable JSON on stderr without a stack trace.

External search and source attempts reserve their limits in the independent operational
usage ledger. They never advance semantic `state_revision`, including when the provider
fails. A returned `observed_revision` identifies the State snapshot observed by the
operation; call `research_view` before any later semantic commit if the snapshot may be
stale.

A failed `search-papers` attempt surfaces the provider's already-sanitized
`failure_kind` and `reason` in the error JSON (e.g. `INVALID_RESPONSE` +
"invalid paper search provider response: top-level status must be success") and in
the `paper_search_attempt` audit event. Use the `failure_kind` for semantic diagnosis
(see External Discovery Failure Closure); the reason is a safe description of what the
provider returned, never the raw response or HTTP body. The raw provider response is
not persisted into audit or error state.

Do not print, persist, or include `DEEPXIV_TOKEN` in JSON input, audit rationale, reports,
examples, logs, or commits. The runtime reads it from the environment, which the
Harness bootstraps from the user-local credential file when the environment is unset.

## Finish visibly

At handoff, report the run ID, final lifecycle, delivered artifact path, major coverage,
known limitations, and whether completion was PASS, CONTINUE, or UNCERTAIN. If blocked,
name the exact missing environment capability or unresolved research gap.
