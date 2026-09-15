# Research Protocol

Main owns research decisions. Runtime stores and validates typed State; it does not
score coverage, infer semantic merges, or prescribe a fixed number of iterations.
Read this for RESEARCH; completion and report roles have separate guides.

## Contract and adaptive discovery

Translate the user's request into a mission, checkable requirements, scope and
exclusions, deliverable, and required artifacts. Requirements describe observable
coverage or analysis, such as distinguishing mechanisms, preserving deployment
conditions, comparing conflicting results, or covering a stated recent window.
Infer missing details conservatively and state material assumptions.

Start an empty run with Contract-driven discovery; an empty Landscape and Gap set
are valid. Learn terminology, surveys for navigation, primary mechanism anchors,
major alternatives, recent work, and direct comparisons or challenges. Several
queries may precede a State update. After each meaningful reading wave, integrate
what was learned and reassess before choosing the next action.

Keep three reasons for discovery available throughout the run:

- **Coverage:** learn missing routes, terminology, and developments outside the
  current map, including at cold start.
- **Gap investigation:** answer a specific uncertainty already recorded in State.
- **Challenge and frontier:** seek counter-evidence, negative results, boundary
  conditions, and recent alternatives to accepted findings.

Search, source reading, and synthesis interleave. Do not freeze the initial corpus
or delay all synthesis until every candidate has been read. A search call is an
observation; it does not require its own State mutation.

### Retain material candidates

Before `research_retain_papers`, judge whether losing a candidate could change a
Contract-facing conclusion. Signals include a distinct route or mechanism, a
canonical primary work, contradictory or negative evidence, a material experimental
condition, a recent development, or evidence that can change a Finding or Gap.
Retain every surfaced material candidate, including those outside the next reading
wave. Redundant observations in an already well-supported area need not be retained.

Retention commits Main to analyze the paper or retire it with a defensible reason.
It does not assign a global importance score or report prominence. Keep retention,
next-wave selection, and Delivery presentation as separate decisions. Runtime has
no candidate score, retention ratio, or paper importance/role field.

A result matching an already RETIRED Paper does not reactivate it automatically.
If it matters again, explicitly set `ACTIVE` through `research_apply_mutation`
before deep-reading or citing it. Use verified provider metadata for retention;
arbitrary provider IDs alone do not establish paper identity.

### DeepXiv coverage and recency

Use `research_search_papers` as the sole local production discovery channel and
Harness source tools for primary reading. No native Web recall step is available
or required. A provider coverage limitation must remain explicit when it affects
the Contract; do not invent a source fallback.

Use multiple formulations based on problems, mechanisms, benchmarks, authors, and
limitations. For latest/current/recent/SOTA requests:

1. Choose an explicit `date_from` / `date_to` window consistent with the request.
2. Search broadly within it and extract real method names, training algorithms,
   benchmarks, and emerging terms from returned papers.
3. Expand by those terms and individual routes; reassess novelty across pages.

Use provider `total_count`, unique identities, route novelty, and recent-paper
novelty to decide whether another page is worthwhile. A first page, or local date
sorting of one semantic page, does not establish global latest-paper coverage.
Exact titles or arXiv IDs help verify known targets from citations or user input;
exact lookup complements broad discovery.

A broad deep survey normally involves multiple adaptive searches and tens of
unique observations. Requesting 30–100 hits can be useful when provider cost permits.
These are exploration heuristics. A narrow corpus needs a scope-based explanation
of why more search is unlikely to expose a missing route, disagreement, or recent
work; no fixed count is a completion threshold.

Before completion on a recent-work request, check the newest retained relevant
publication date, searched window, frontier queries, terminology-driven follow-ups,
and pagination results. Use `research_audit_history` to recover search parameters.
This is Main's self-check; Completion judges retained State and evidence, not logs.

### Failed or inconclusive discovery

Diagnose enough to decide whether recovery is possible, make a bounded recovery
attempt when useful, then reassess the original research uncertainty. Empty or
inconclusive results do not prove absence. A known-target control query can help
distinguish query-sensitive failure from a provider-wide problem.

| `failure_kind` | Response |
|---|---|
| `AUTHENTICATION` | Stop research retries; report the configuration problem for credential repair |
| `RATE_LIMIT` | Reduce pressure and wait for recovery; rewriting the query does not fix throttling |
| `UNAVAILABLE` | A bounded retry may help; stop if availability remains unchanged |
| `INVALID_RESPONSE` | At most one confirming retry, then a materially different formulation or known-good control query if useful |
| `OTHER` | One lightweight diagnosis when justified by the returned safe reason |

The local workflow has one discovery provider. Do not repeatedly invoke an
unavailable alternative or invent another channel. Preserve progress and report a
blocker when recovery needs an external change.

A failed call alone does not create an InvestigationGap. Persist a Gap only when
an unresolved consequence could change a Contract requirement, major route,
representative method, contradiction, or recency judgment. Name the missing
knowledge and its effect, such as an unverified recent window or inaccessible
primary evidence, rather than a tool error. If equivalent discovery resolves the
uncertainty, continue without a Gap. Failure history belongs to operational audit.
When resolving a Gap, first save learned knowledge in PaperAnalysis/Landscape;
the resolution explains why the research uncertainty can close.

## Reading and paper closure

The Reading Frontier is the current set of `ACTIVE` papers with no analysis. It is
derived from State, not a stored queue. Select a complementary wave from this set:

- The first wave should reveal the map: navigation surveys, primary mechanism
  anchors, distinct routes, recent work, and comparisons/challenges where available.
- Later waves should answer the next uncertainty. Consider complementarity,
  comparability, route/condition diversity, and counter-evidence. Check existing
  retained candidates before searching again.

Choose the smallest useful complementary set without imposing a fixed wave size.
Every selected paper receives the same evidence standard. Survey material supplies
vocabulary and pointers; technical claims require the corresponding primary work.

### Primary evidence

Inspect a retained source before reading. Use the returned provider-supported
locators for relevant methods, experiments, results, limitations, or appendices.
Read the full source only when targeted navigation is unavailable or insufficient.
If output exceeds the MCP bound, narrow the locator.

Abstracts and search metadata select candidates. Detailed mechanisms, empirical
results, and comparisons in `PaperAnalysis` must rest on primary-source reading.
If access fails, report the missing evidence and its Contract consequence; do not
manufacture detailed analysis from metadata. An analysis limited to what an abstract
supports must keep the missing technical depth explicit as a Gap when material.

Each contribution, key result, and limitation uses `GroundedStatement` with its own
useful section/table/figure locators. Multiple locators may ground one statement;
an empty set is valid only when no targeted location meaningfully applies. New V2
analyses do not populate legacy `key_locators`. Cross-paper `LiteratureSource`
relations likewise carry a locator when meaningful. Missing locators warrant
inspection, not automatic rejection; missing primary evidence is the substantive
problem. Runtime does not infer grounding from a history of tool invocations.

### Deep Reader handoff

Main calls `research_create_reading_assignment` for one retained paper, with a
specific focus and minimal Contract/uncertainty context. Runtime persists an
immutable assignment before dispatch. Give Deep Reader the `assignment_ref` as its
task data and this section's reading guidance. Its role tools load the assignment,
inspect/read only that paper, and submit `DeepReadResult`.

The typed result contains:

- `paper_understanding`: summary, relevance to the question, grounded contributions,
  key results, limitations, and material conditions;
- `answer_to_current_uncertainty`;
- `unexpected_discoveries`: useful paper-local mechanisms or contradictions outside
  the initial focus;
- `unresolved_source_limits`: unavailable sections or unresolved evidence limits.

Let the tool schema supply field shapes. Runtime stamps run, paper, assignment, and
basis revision from the work order; the result cannot relabel its paper. Identical
result retries are idempotent; a different second payload conflicts. Partial access
can support a bounded result with explicit limits; a reader with no usable evidence
reports the blockage and leaves the assignment unsubmitted for later reuse.

Persisted reader results are recoverable work, not accepted PaperAnalysis. They
never advance `state_revision`. Only Main decides what to accept and how papers
change taxonomy, Findings, OpenProblems, Gaps, relations, or paper disposition.
Concurrency and overload handling are in SKILL.md; preserve assignments on failure.

### Analyze or retire

Before completion, each retained paper must be `ACTIVE + analyzed` or
`RETIRED + retirement_reason`. A material candidate cannot disappear because it
was omitted from a reading wave. Runtime blocks `research_request_completion`
while any ACTIVE paper lacks analysis.

A retirement reason explains why this run stops investigating or citing the paper:
verified duplicate, superseded version, out-of-scope content, equivalent integrated
evidence that cannot change a Contract judgment, or failed source access with its
material Gap recorded. Lower rank, citation count, priority, a full wave, or another
paper's greater prominence does not justify retirement. Completion can inspect
retirement reasons against the whole retained corpus.

A paper referenced by Landscape objects or a Gap's `related_refs` cannot be retired
until those references are removed or replaced in the same coherent mutation.
Runtime validates the final graph; Main chooses the replacement evidence.

## Serial global synthesis

After readers finish, Main reloads current State, compares the paper-local results,
and calls `research_apply_mutation` with the desired final changes:

| Object | Meaning and grounding |
|---|---|
| `PaperAnalysis` | Paper contribution, relevance, mechanisms, results with material conditions/controls, and limitations, grounded in primary reading |
| `ApproachFamily` | Methods with a shared mechanism, made inspectable through representative papers |
| `LandscapeFinding` | Supported cross-paper technical judgment, including its conditions and conflicting evidence |
| `OpenProblem` | Evidence-backed question unresolved in the literature |
| `InvestigationGap` | Knowledge still needed for this run; `requirement_refs` explain materiality and `related_refs` point to the objects exposing it |

A Gap may relate to Papers, Approaches, Findings, or OpenProblems, never another
Gap or CompletionCheck. It stores no query, priority, worker, or wave ID. Resolve it
after materializing the learned field knowledge. Current ignorance does not itself
establish a field-level OpenProblem.

Use `SUPPORTS`, `CHALLENGES`, and `QUALIFIES` relative to the current proposition;
a narrow result may qualify a broad claim. Reconsider relations when refining the
statement. Landscape representatives and sources must be ACTIVE analyzed papers.

### Identity and atomic changes

- Keep a stable ref for a continuous proposition, mechanism, or unknown. Create a
  new object when its identity changes; retract a disproven or replaced object.
- For a taxonomy correction, explicitly describe new/refined Approaches and all
  affected Findings, OpenProblems, and Gaps. Deprecated `merge-approach-family`
  does not infer a semantic rewrite. Verified Paper identity reconciliation is
  separate and available through `research_reconcile_paper_identity`.
- A mutation is the desired final set of changes. Transaction-local `@aliases`
  let new objects refer to each other and never persist. Tuple order is not a
  workflow; duplicate contradictory targets are rejected.
- Retractions require a semantic reason in audit; retirement also stores its
  durable reason. Rewrite/retract affected references together. A dangling final
  reference rejects the entire mutation with no partial write.

Use the run's working language for durable natural-language fields. Preserve
meaning, strength, conditions, and grounding while removing obvious translationese
and private shorthand. Keep canonical English when its translation would be
ambiguous or unnatural. State needs clear reusable understanding; wording cleanup
adds no new research judgment or completion score.

## Revisions and recovery

Use the latest returned `state_revision` for semantic writes (`expected_revision`).
Search, inspection, source access, and reading work use snapshot bindings and do not
advance semantic revision; `observed_revision` is the snapshot observed by a call.
On conflict, reload and re-synthesize against current State. Runtime never merges
stale semantic plans for Main.

On resume:

1. `orchestrator_run_status` routes RESEARCH to `research_view`, COMPLETION_CHECK to
   a fresh Completion Checker, DELIVERY to `delivery_orchestrator_status`, and
   CLOSED to the saved outcome. Do not guess lifecycle from conversation history.
2. In RESEARCH, inspect relevant gaps, completion feedback, stable objects, and
   contract/current revisions.
3. Page through `research_list_reading_work`. Re-fetch completed results with
   `research_get_reading_result`; reuse still-valid pending assignments and
   re-dispatch only missing work. Reassess old results against current State.
4. Read `research_audit_history` when prior queries, filters, offsets, or failures
   help choose the next action. Raw search results and source text are ephemeral;
   repeat only searches or reads needed for an unresolved question.

`runs/<run_id>/state.json` stores Research State. Usage, events, artifacts, and
`delivery/report_session.json` have their own Runtime-owned purposes. Reading work
is under `scratch/<run_id>/reading/`; deleting scratch loses those work products,
not accepted State. Recover from runs and recreate missing assignments as needed.
All optional developer inputs/captures stay in workspace scratch. Never edit any
Runtime-owned files, even when they are stored under scratch.

## Completion boundary

Request completion when explicit State supports each requirement, candidate
closure is defensible, and known limits fit the deliverable. Main supplies the
[Completion Guide](COMPLETION_GUIDE.md) and only `run_id` as task data to a fresh
checker. It independently evaluates coverage and whether a fresh Delivery role
could realize the report from accepted State without new research.

`CONTINUE` returns concrete missing knowledge to the loop; `UNCERTAIN` explains
uncertainty without inventing gaps; `PASS` authorizes Delivery. Check counts and
search history do not substitute for evidence. Continue with
[DELIVERY_WORKFLOW.md](DELIVERY_WORKFLOW.md) after PASS.
