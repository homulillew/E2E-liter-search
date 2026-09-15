---
name: literature-research
description: Conduct deep, recoverable academic literature reviews and technical-route surveys using DeepXiv search, primary-source reading, structured synthesis, independent checks, cited reports, and a reusable local wiki. Use for evidence-backed research beyond locating a few known papers.
---

# Literature Research

Main Researcher owns the research decisions and cross-paper synthesis. The Python
Runtime owns persistence, revisions, stable references, provenance, accounting, and
certification. Specialist agents read papers, check completion, produce and review
reports, and build and validate the Wiki through their own tools.

## Entry and authority

Production entry: `claude --agent main-researcher`, using the project-scoped
`literature_research` Model Context Protocol (MCP) server. The agent preloads this
skill and dispatches only its fixed specialist roles. `/literature-research` and the
CLI remain development/diagnostic entrypoints; production uses the role allowlists.

- Use typed MCP tools and their schemas. Main uses `research_*`,
  `orchestrator_run_status`, and `delivery_orchestrator_*`; each specialist uses only
  its listed tools. Main never submits a specialist verdict or publishes the Wiki.
- All authoritative changes go through Runtime tools. Never hand-edit State, usage,
  events, reading assignments/results, report sessions, artifacts, or Wiki builds.
- Research work stays in the configured workspace. Runtime owns `runs/`, reading
  work under `scratch/<run_id>/reading/`, and `wiki/`. Optional developer inputs and
  captures belong in `scratch/`, outside the repository root and skill directory.
- DeepXiv is the local production discovery and source channel. Missing native Web
  tools is not a completion blocker; record a material provider-coverage gap when
  the available evidence cannot cover the request.
- Assume setup and Doctor have passed before starting. Environment repair and token
  configuration are developer operations described in [CLI_API.md](references/CLI_API.md).

## Load guidance for the current work

Read the research protocol for a new or resumed RESEARCH stage. Load other references
only when the corresponding stage or operation needs them. Tool schemas supply exact
parameters; do not load the CLI manual for ordinary MCP calls.

| Work | Reference | Consumer |
|---|---|---|
| Contract, discovery, reading, synthesis, recovery | [RESEARCH_PROTOCOL.md](references/RESEARCH_PROTOCOL.md) | Main; reading guidance for Deep Reader |
| Revisions, source bounds, payload conventions | [RUNTIME_API.md](references/RUNTIME_API.md) | Caller needing API details |
| Independent completion judgment | [COMPLETION_GUIDE.md](references/COMPLETION_GUIDE.md) | Completion Checker |
| Report sequencing, repair, Wiki handoff | [DELIVERY_WORKFLOW.md](references/DELIVERY_WORKFLOW.md) | Main in DELIVERY |
| Brief design | [REPORT_CONSTRUCTION_GUIDE.md](references/REPORT_CONSTRUCTION_GUIDE.md) | Report Constructor |
| Manuscript WRITE / REVISE | [REPORT_WRITING_GUIDE.md](references/REPORT_WRITING_GUIDE.md) | Report Author |
| Blind Read and attribution | [REPORT_REVIEW_GUIDE.md](references/REPORT_REVIEW_GUIDE.md) | Respective fresh Reader phase |
| Research fidelity | [RESEARCH_INTEGRITY_GUIDE.md](references/RESEARCH_INTEGRITY_GUIDE.md) | Integrity Reviewer |
| Wiki organization, provenance, validation and repair | [WIKI_BUILD_GUIDE.md](references/WIKI_BUILD_GUIDE.md) | Wiki Builder and Wiki Validator |
| Setup, manual diagnostics, compatible CLI commands | [CLI_API.md](references/CLI_API.md) | Developer only |

Main can `Read` these instructions. Specialists have no filesystem `Read` tool:
when dispatching one, include the applicable guide text as instructions and the
Runtime input reference (`assignment_ref`, `run_id`, or `attempt_id`). A guide path
alone is insufficient. Include only that role's guidance, with no copied State,
private reasoning, source dumps, or extra review context. Specialists obtain their
task data through their own tools; guides do not grant additional tools.

## Start or resume

Use the user's request, including `$ARGUMENTS` when present. Ask for missing context
only if the topic or a material boundary cannot be inferred. An empty `$ARGUMENTS`
does not erase a request already supplied to `main-researcher`.

For a new run, state important assumptions and call `research_create_run` with a
mission, independently checkable requirements, scope/exclusions, deliverable, and
required artifacts (normally `REPORT`). For recency-sensitive work, state the time
window. Paper counts, query counts, and reading rounds do not prove completion.

For an existing run, begin with `orchestrator_run_status` and route by lifecycle:

| Lifecycle | Next action |
|---|---|
| `RESEARCH` | `research_view`; inspect relevant objects and gaps; recover reading work with `research_list_reading_work` |
| `COMPLETION_CHECK` | Dispatch a fresh `completion-checker` with `run_id`; it loads the pending review via `completion_view` |
| `DELIVERY` | Read the delivery workflow; call `delivery_orchestrator_status` and dispatch the indicated role |
| `CLOSED` | Report the existing outcome; developer-only report regeneration is in the CLI reference |

Conversation history and scratch files are not State authority. Missing scratch
requires rebuilding pending reading work from State, not restarting the research run.

## Research loop

```text
view Contract and State
→ choose coverage discovery, gap investigation, challenge search, or retained reading
→ retain material candidates; select a complementary reading wave
→ paper-local deep reading
→ Main reloads State and synthesizes across papers
→ research_apply_mutation
→ reassess; continue or request completion
```

Keep these decisions distinct:

1. **Retain:** preserve every surfaced candidate whose loss could change a
   Contract-facing judgment. This may exceed the next reading wave.
2. **Read:** choose complementary papers that can answer the next uncertainty.
   Inspect before targeted source reading; abstracts establish candidates, while
   technical analyses require primary evidence with useful statement-local locators.
3. **Integrate:** Main accepts PaperAnalysis and updates Approaches, Findings,
   OpenProblems, Gaps, source relations, and paper status in one coherent mutation.
   Readers supply paper-local understanding and never make global State changes.

Main creates immutable reading assignments and sends only their `assignment_ref`
as task data. Run **at most 4 concurrent `deep-reader` agents**; larger waves use
batches of at most 4. On overload, preserve assignments, let active readers finish,
and retry missing work with less concurrency. Provider HTTP concurrency is a
separate limit. Reuse completed results through `research_get_reading_result`.

Search, source access, and reading work do not advance `state_revision`. Use the
latest returned revision for semantic writes. After readers finish or on a revision
conflict, reload State and re-synthesize; never blindly replay a stale mutation.

Discovery continues after synthesis whenever coverage, counter-evidence, or recent
work requires it. Multiple searches can precede a State write; the initial corpus
does not freeze the rest of the research. The protocol owns the detailed retention,
retirement, source-grounding, and graph-update rules.

## Completion and delivery

Before `research_request_completion`, every retained paper must be
`ACTIVE + analyzed` or `RETIRED + defensible reason`. Check requirements, evidence,
major routes, contradictions, recent work, and unresolved gaps against State.

Dispatch a fresh `completion-checker` with its guide and only `run_id` as task data.
It judges both research coverage and whether accepted State supports the promised
report without new research. `CONTINUE` returns concrete gaps to Research;
`UNCERTAIN` returns uncertainty without inventing a repair plan; `PASS` authorizes
Delivery.

In DELIVERY, follow [DELIVERY_WORKFLOW.md](references/DELIVERY_WORKFLOW.md):
Constructor → Author → fresh Blind Reader → different fresh Brief-check Reader →
Integrity → certified render/publish/validate → Wiki → close. Main coordinates
both Wiki roles through `attempt_id`; Builder prepares and publishes, Validator
independently checks. Role isolation and current-version certification remain
required through repairs and recovery.

Certified publication produces `report.html` and `report.md` from one reviewed
`reading_guide` and its citations. Its fixed reader-facing order is evolution and
key changes → development paths with annotated papers → foundational papers →
reviews/blogs → staged reading order → grouped source links. Author supplies path
logic, paper contributions and reading purposes; Runtime checks the structure and
renders both formats. New submissions require this guide, not arbitrary Markdown
chapters. The same template serves every backend model. Apply the Writing Guide's
Chinese prose revision before submission; the independent Reader checks all guide
content, including card notes and reading order.

## Finish visibly

Report the run ID, lifecycle, completion verdict, clickable HTML and Markdown paths, major
coverage, known limitations, and Wiki outcome. If work is blocked, name the missing
environment capability or unresolved research question and the preserved progress.
