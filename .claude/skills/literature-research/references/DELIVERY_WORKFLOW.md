# Delivery workflow

Read this in DELIVERY. Main coordinates fixed roles through bounded Runtime status;
specialists load their own inputs. Accepted Research State determines substantive
claims; Constructor designs the Brief; Author realizes the manuscript; the two
Reader phases test received understanding and attribute faults; Integrity checks
research fidelity. Runtime binds versions and controls publication.

## Dispatch and recovery

Start recovery with `orchestrator_run_status`. In DELIVERY, call
`delivery_orchestrator_status` and follow its pending action. Do not hand a full
`report_session.json` projection, cached State, or private reasoning to any role.

Main reads the applicable guide from the skill directory and includes it in the
specialist's dispatch instructions; specialists have no `Read` permission. Task
data is only `run_id` for report roles, obtained through the following tools:

| Role | Input tool | Guide |
|---|---|---|
| `report-constructor` | `constructor_get_input` | [REPORT_CONSTRUCTION_GUIDE.md](REPORT_CONSTRUCTION_GUIDE.md) |
| `report-author` | `authoring_get_input` | [REPORT_WRITING_GUIDE.md](REPORT_WRITING_GUIDE.md) and [manuscript tokens](RUNTIME_API.md#manuscript-tokens-and-rendering) |
| fresh `report-reader-blind` | `blind_reader_get_input` | [REPORT_REVIEW_GUIDE.md](REPORT_REVIEW_GUIDE.md), Phase 1 |
| different fresh `report-reader-brief-check` | `brief_check_get_input` | [REPORT_REVIEW_GUIDE.md](REPORT_REVIEW_GUIDE.md), Phase 2 |
| fresh `integrity-reviewer` | `integrity_get_input` | [RESEARCH_INTEGRITY_GUIDE.md](RESEARCH_INTEGRITY_GUIDE.md) |

The Blind Reader sees only the deliverable, audience, rendered Reader Surface, and
version binding. The Brief-check Reader sees the frozen Blind Read, Brief, Contract,
and version binding, with no manuscript or source access. Their only task-data
bridge is the frozen Blind Read. Integrity receives no private Reader reasoning.

## Normal sequence

```text
report-constructor → constructor_submit_brief
report-author → authoring_submit_manuscript
fresh report-reader-blind → blind_reader_submit
different fresh report-reader-brief-check → brief_check_submit
fresh integrity-reviewer → integrity_submit
Main → delivery_orchestrator_render_certified
     → delivery_orchestrator_publish_certified
     → delivery_orchestrator_validate
     → Wiki handoff below
     → delivery_orchestrator_close
```

Each role first calls its input tool and submits the exact returned `input_digest`.
The Lean Report Brief has `audience`, `promise`, `frame`, `arc`, and `focus`; its
field semantics belong to the Construction Guide. Author owns headings, structure,
evidence selection, tables, formulas, and explanation depth under the Writing Guide.
State and Brief wording may be rephrased while preserving meaning and claim strength.

Constructor, Author, and Integrity may inspect retained objects and read targeted
primary sources through their own tools. Those reads recover detail or verify
accepted claims; forming new research judgments requires reopening Research.

## Repair routing

| Result | Main's next action |
|---|---|
| Author calls `authoring_submit_brief_insufficient` | Dispatch Constructor with fresh `constructor_get_input` |
| Reader targets `MANUSCRIPT` | Dispatch Author; then a fresh two-phase Reader cycle and Integrity |
| Reader targets `BRIEF` | Dispatch Constructor, then Author, fresh Readers, Integrity |
| Integrity returns `REVISE_DELIVERY` | Route its `MANUSCRIPT` or `BRIEF` target as above |
| Constructor calls `constructor_request_research_reopen`, or Integrity returns `REOPEN_RESEARCH` | Call `delivery_orchestrator_reopen_research`, then resume Research |

Reader only attributes `MANUSCRIPT | BRIEF`. Constructor decides whether a Brief
repair can use accepted State or needs Research. Integrity can identify insufficient
Research directly. Submitting a reopen disposition does not change lifecycle:
Main must perform the explicit reopen action.

Repair input comes from Runtime. Preserve the frozen Reader observation, reader
effect, and location; Phase 2 rationale remains an attribution note. Author's
upstream feedback names the neutral problem and optional location, without private
heading proposals, paper lists, or rewrite plans.

## Version and publication rules

- Reader PASS binds the current Brief and Manuscript. Integrity PASS binds those
  versions and the Delivery basis. Changed inputs require fresh role input and
  affected checks; never rebind old work to a new digest.
- A frozen Blind Read must reach Phase 2 before a work-product change. Blocking
  Blind issues cannot become Phase 2 PASS; Phase 2 cannot invent a repair when the
  Blind Read had no blockers. A repair clears only after the targeted work product
  changes, not by submitting another verdict for the same version.
- Retrying the same `input_digest` and canonical payload returns its original
  receipt. A different payload conflicts; stale input requires re-invocation.
- Integrity PASS freezes Brief and Manuscript. Render and publish only with matching
  current Reader and Integrity PASS. The published report is an immutable certified
  snapshot for this Delivery pass. Validate it before closing.
- `report_session.json` is Runtime-owned operational persistence, with no Research
  semantic authority. Locks, digests, and artifact metadata are detailed in
  [RUNTIME_API.md](RUNTIME_API.md). Production agents never edit persistence.

Author uses structured citation and optional paper-navigation tokens; Runtime
renders references and canonical links. Exact token shapes are in RUNTIME_API.
Mathematical rendering is checked before Blind Read. Source reads exceeding the
48,000-character MCP bound require narrower locators, not filesystem access.

### Interactive HTML delivery

The certified render creates both Markdown and a standalone HTML reading page.
The HTML uses a fixed local template: section navigation, collapsible chapters,
search, cited-paper cards, source links, reading progress, and a print layout.
CSS, JavaScript, and rendered mathematical SVG are embedded in the file. Opening
the page needs no server, model, or network; following source links needs network.

Author keeps ownership of wording and reading order. A leading H1 becomes the
title, its introductory paragraphs become the overview, and H2 sections become
chapters; H3 headings stay within their chapter. Use the order that explains the
topic. A comparison report need not adopt a learning path or a fixed chapter count.
The renderer adds only paper metadata and declared citation locations to cards.
It never summarizes accepted State or rewrites prose after certification.

`render_certified` records both content hashes. `publish_certified` returns the
Markdown `path` and `html_path`; validation checks both files against the published
hashes. A previous render receipt without HTML needs a fresh render. Existing
Markdown-only publications remain readable and valid; regenerating a CLOSED run
uses the existing fresh-certification workflow. Main delivers the HTML link first,
then Markdown and the Wiki outcome. Browser reading progress is personal reading
state and has no effect on research completion or artifact certification.

## Wiki handoff before closure

After report validation, Main reads [WIKI_BUILD_GUIDE.md](WIKI_BUILD_GUIDE.md) and
coordinates the following sequence while the run remains in DELIVERY:

1. Dispatch `wiki-builder` with its guide and a request to prepare the complete
   Wiki build. Builder calls `wiki_build_context` once to get accepted projections
   and OPEN Error Book constraints; `wiki_query`, `wiki_projection`, and
   `wiki_active_constraints` are available for specific follow-up needs, not
   mandatory extra reads. It inspects selected refs, drafts Areas/Pages, and calls
   `prepare_wiki_validation`.
2. Builder returns `attempt_id` and the Runtime status. It repairs
   `STRUCTURAL_BLOCKED` drafts before requesting semantic review. For
   `PENDING_SEMANTIC`, Main dispatches a fresh `wiki-validator` with its guide and
   only `attempt_id` as task data. **Builder has no Agent tool.**
3. Validator calls `wiki_semantic_validation_input` and
   `submit_wiki_semantic_validation`, then reports the attempt status. On `CLEAN`,
   Main resumes or dispatches Builder to `publish_wiki` with the same `attempt_id`.
   The Runtime checks the persisted draft and current projection again.
4. On semantic issues, Main returns the attempt reference and typed feedback to
   Builder for repair and a new preparation with `repair_of_attempt_id`. Repeat
   independent validation for the repaired draft. If the projection is stale,
   rebuild against fresh accepted sources; do not retry the stale certification.
5. After publication, Main calls `delivery_orchestrator_close` and reports both
   report and Wiki outcomes.

Wiki sources must be DELIVERY/CLOSED runs with `CompletionPassBasis`. Build from
accepted State, using old Wiki layout only for navigation continuity. Wiki failure
preserves the valid report and previous Wiki; it never reopens Research. Repair
when feasible. If an external or infrastructure blocker prevents further progress,
report it and close the validated report run with the Wiki failure made explicit;
Wiki is not a required run artifact. Do not repeat unchanged failed builds.

Developer-only `reopen-delivery` can regenerate a CLOSED report from accepted
Research without a new CompletionCheck. It starts a new Delivery pass requiring
fresh certification; see [CLI_API.md](CLI_API.md).
