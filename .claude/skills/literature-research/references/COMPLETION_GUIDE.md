# Completion Guide

Completion is an independent verification boundary. Spawn a fresh fixed
`completion-checker` Agent after `research_request_completion`; it must not inherit the
Researcher's hidden chain of thought,
scratch material, or conversational confidence.

After a process restart, Main must first call `orchestrator_run_status`. If lifecycle is
`COMPLETION_CHECK`, spawn a fresh checker with only `run_id`; the returned
`pending_completion_check_ref` is routing confirmation, while the checker obtains its
authoritative pending context through `completion_view`. Do not try to recover the prior
Agent conversation. If lifecycle is `RESEARCH`,
resume Research instead. `DELIVERY` and `CLOSED` must be routed to their corresponding
orchestration paths rather than guessed from a cached local step.

## Allowed evidence actions

The checker may only use:

- `completion_view` for the complete contract-facing projection;
- `completion_inspect` for exact retained objects behind stable references;
- `completion_read_source` for targeted verification of primary evidence;
- `completion_submit` to record one verdict.

It must not search, retain papers, add or edit analyses, create findings, resolve gaps,
write the report, or modify persistence. If new work is needed, return CONTINUE with
blocking gaps so a Researcher can perform it.

The checker may challenge current knowledge, but does not repair it. It evaluates the
knowledge and evidence exposed through its completion capabilities; it does not audit
the Researcher's search procedure. It must not audit host tool logs, rerun discovery
calls,
or judge tool implementation details — it sees only Research State, the Completion
projection, and the evidence actions allowed above. Frontier coverage is judged from
open Gaps and retained evidence, not from the attempt history.

Completion evaluates Primary Source grounding and verifiability, not historical tool
invocation. The checker does not ask whether the Researcher previously called
`research_inspect_source` or `research_read_source`; it uses `completion_inspect` and,
where needed, `completion_read_source` to decide whether the current claim can be verified.
For these read-only snapshot calls, `basis_revision` names the state snapshot being read.
Only semantic compare-and-swap writes use `expected_revision`.

## Evaluation criteria

Evaluate the current contract revision, not an earlier version, in two directions.

**Forward / Research sufficiency** asks whether State covers the major field structure,
key uncertainty, contradiction/challenge evidence, recent frontier, honest candidate
closure, and every Contract requirement.

**Backward / Delivery sufficiency** asks whether a fresh Delivery Agent, forbidden to do
new research, could explain why the field exists, distinguish the major mechanisms,
state conditional cross-paper findings and real Open Problems, drill down into
representative Papers' mechanisms/results/limitations and Primary Source locations, and
reorganize that same knowledge for a different reader. This is semantic judgment; do
not turn it into a score.

Check all of the following:

1. Each requirement is addressed by explicit structured research state.
2. Major technical routes within scope are represented and meaningfully distinguished.
3. Important claims have retained-paper provenance and suitable evidence locators.
4. Representative methods are verifiable deeply enough to support mechanism-level
   comparisons, not merely named from search results. Use the available PaperAnalysis,
   statement-local locators, and targeted Completion evidence actions. If a detailed
   mechanism, result, comparison, or limitation cannot be verified against available
   Primary Source evidence, or its grounding is insufficient for the claim being made,
   return CONTINUE with a blocking gap naming the paper and missing evidence.
5. Experimental results preserve model, task, baseline, hardware, or other material
   conditions needed to interpret them.
6. Contradictory or non-comparable evidence is not flattened into a false consensus.
7. Limitations and unresolved questions that affect the deliverable are explicit.
8. Open Investigation Gaps do not block a contract requirement.
9. For latest/current/recent requests, the retained corpus and structured landscape
   demonstrate reasonable frontier coverage. Recent primary work supports the relevant
   route, trend, comparison, or open-problem claims, and the evidence is recent enough
   for the Contract's stated time-sensitive scope. An **attempted** counter-recall is
   not the same as **usable** frontier coverage: the checker must not PASS merely
   because a discovery call was made. If State carries an open,
   contract-material provider-coverage gap, that gap blocks PASS regardless of
   how many discovery calls were logged — judge from the Gap and the retained evidence,
   not from the attempt history. The absence of a Web discovery channel is **not**
   itself a blocker. If the uncertainty was resolved by a usable equivalent
   discovery path and the Gap is closed (`resolve-gap`), judge normally.
10. The landscape can support the promised deliverable without inventing new research
    during report writing.
11. Candidate closure holds across the whole retained corpus. `completion_view` exposes
    every retained paper — not only representative ones — as a per-paper closure summary
    (`research_status`, `has_analysis`, `retirement_reason`). Judge the corpus, not just
    the read subset: every ACTIVE paper must have a `PaperAnalysis`, and every RETIRED
    paper must carry a `retirement_reason` defensible against the current Contract and
    landscape. The hard gate at `research_request_completion` already blocks the obvious failure
    (an ACTIVE paper with no analysis), so a paper reaching the checker as ACTIVE has
    been analyzed; the checker's job is the semantic judgment the gate cannot make —
    whether the analyzed set actually supports the landscape, and whether each retired
    paper's reason is honest (superseded, out of scope, duplicate, primary-source access
    failed with the gap recorded) rather than a rationalization for skipping work that
    mattered. For a retired paper whose loss could plausibly change a contract-facing
    judgment — a frontier/mechanism-novel candidate, a contradictory result, a
    representative of a route not otherwise covered — use `completion_inspect` /
    `completion_read_source` to spot-check that the retirement reason survives the
    evidence. This is risk-based, not exhaustive: a defensible retirement in a
    well-covered region needs no spot-check; a retirement that would change the
    landscape if wrong does.

Do not demand a fixed number of papers. A mature narrow topic may need fewer sources than
a broad fragmented field. Conversely, a large hit count does not establish coverage.
Candidate closure is about whether each retained paper is closed honestly, not whether
enough papers were retained.

An empty `GroundedStatement.locators` tuple, legacy `key_locators` tuple, or null
`LiteratureSource.locator` is not by itself a failure. Locators are required where one
meaningfully exists for the cited claim; their absence is a signal to inspect the paper
and confirm grounding, not an automatic block. The block is missing Primary Source
evidence behind a detailed claim, not an empty field.

## Verdicts

### PASS

Use PASS only when every contract requirement is adequately supported, remaining limits
are compatible with the deliverable, and no open gap blocks completion. Reasons should
summarize why the evidence is sufficient and note accepted boundaries.

### CONTINUE

Use CONTINUE when specific research work can repair the deficiency. Include one or more
blocking gap specifications that say what evidence or synthesis is missing and connect it
to affected `requirement_refs` and Paper/Approach/Finding/OpenProblem `related_refs` when
possible. Do not prescribe a fixed query; describe the knowledge deficit. A Gap records
run-local control memory; use an OpenProblem only when the literature itself is
unresolved.

Examples include a missing major route, inadequate primary-source evidence, absent
frontier coverage, unresolved contradiction, or a representative paper whose
PaperAnalysis records detailed mechanism-level or empirical claims that a fresh checker
cannot verify beyond abstract or discovery metadata. This is a blocking evidence signal:
name the paper and the missing Primary Source grounding in the blocking gap. Do not infer
the deficiency merely from whether a historical Researcher tool call is present.

A retired paper whose `retirement_reason` does not survive the evidence is also a
CONTINUE case — name the paper and why the retirement is indefensible (e.g., it
represents a route not otherwise covered, or its loss would change a contract-facing
judgment). The hard gate at `research_request_completion` already blocks ACTIVE+unanalyzed
papers, so this case concerns a RETIRED paper whose reason is a rationalization for
skipping material work, not a structurally unresolved one.

### UNCERTAIN

Use UNCERTAIN when the available state does not justify PASS, but the checker also cannot
form a defensible concrete repair plan. Explain the uncertainty. UNCERTAIN returns control
to Research without manufacturing blocking gaps.

## Submission discipline

Submit exactly one verdict for the pending CompletionCheck and current state revision.
PASS and UNCERTAIN must not contain blocking-gap payloads. CONTINUE must contain at least
one valid new or reopened blocking gap. Once submitted, the request metadata and completed
verdict are immutable facts.
