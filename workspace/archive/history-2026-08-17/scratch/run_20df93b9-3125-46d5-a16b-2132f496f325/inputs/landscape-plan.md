# Landscape synthesis plan (run_20df93b9) — pre-drafted, to be finalized after all 50 cluster analyses are submitted

## ApproachFamily candidates (canonical assignment TBD from subagent findings)

1. **outcome-group-relative-credit** (GRPO family: standardization ÷σ, group baseline, contrastive advantage)
   - anchors: GRPO (background, via survey/theory), DAPO, GSPO, GPG, Dr.GRPO, GSD identity, GRPO-theory, GRPO-λ, 2-GRPO=DPO, rank-collapse theory, AVSPO, BV-Blend, DRPO, GDPO, Uncalibrated
2. **value-based-outcome-credit** (restoring a critic; value pretraining; decoupled/length-adaptive GAE)
   - anchors: VC-PPO, VAPO, Hista/Numca, SAE
3. **step-token-process-credit** (PRM and PRM-free step signals; min-form vs summation aggregation)
   - anchors: PURE, CAPO, CRM, uPRM, ProcessThinker, IBPO, VPR, FineStep
4. **tree-mcts-credit** (search-tree credit; branch-point attribution; on-policy tree RL)
   - anchors: ReST-MCTS*, TreeRL, DeepSearch, MCTS-DPO, TreePS-RAG, GroundedPRM
5. **search-agent-structured-credit** (credit to search/tool/pivot/milestone actions; state-level structured value)
   - anchors: SLATE, PiCA, BiCAA, IGPO, TACO, BiPACE, Milestone-Guided, CrEST, PRAISE
6. **multi-turn-hierarchical-credit** (turn/segment/group decomposition; hierarchical subgoal credit)
   - anchors: ArCHer, GiGPO, SWEET-RL, GTPO, TCPO, G2PO, HGPO, HiPER, HICRA, practitioner-guide
7. **causal-counterfactual-info-credit** (counterfactual baselines, Shapley, DAE, information-gain, memory-as-credit)
   - anchors: CCA/Mesnard, DAE, φ-Shapley, MemAct
   (IBPO/IGPO straddle families 3/7 and 5/7; decide after reading.)

## Finding candidates (cross-paper technical judgments)

- F1: Group ÷σ is a variance-stabilizing transform; GRPO ascends E[2·arcsin√p], Dr.GRPO ascends E[p]; difficulty bias = derivative 1/√(p(1−p)). [GSD identity, Dr.GRPO]
- F2: Advantage collapse (σ=0 all-correct/all-wrong groups) is a real failure mode; mitigations: DAPO dynamic sampling (discard), AVSPO (diagnosis), BV-Blend (historical baselines). [DAPO, AVSPO, BV-Blend, GRPO-theory]
- F3: Per-token loss normalization is itself a credit-assignment choice; response-length bias confounds the "long-CoT emergence" narrative. [Dr.GRPO; cf. DAPO token-level loss]
- F4: Restoring a critic with value pretraining + decoupled/length-adaptive GAE (λ_c=1.0, λ_p=0.95) recovers credit quality critic-free standardization loses on long sequences. [VC-PPO, VAPO]
- F5: The aggregation of step-level credit (min-form vs summation) matters as much as the step reward source. [PURE; cf. PRM papers]
- F6: Token-level broadcast of a turn/outcome reward under-credits early turns; turn/segment-level decomposition is needed for multi-turn credit. [GTPO, TCPO, G2PO, HiPER, SWEET-RL]
- F7: GRPO with G=2 reduces to DPO-like preference learning — group-relative credit has a preference-learning dual. [2-GRPO]
- F8: Counterfactual/causal and Shapley-based attribution is the emerging frontier for search-agent structured credit. [φ-Shapley, CCA, BiCAA, BiPACE, IGPO]
- F9: Value error accumulation in per-token GAE over long sparse-reward rollouts drives PPO collapse; fix = value pretraining + segmental/truncated estimators. [VC-PPO, SAE, VAPO]

## OpenProblem candidates

- OP1: Right credit granularity for long-horizon agentic RL: outcome too sparse, token too noisy, turn/step requires denser supervision; when does each win?
- OP2: Variance-stabilizing standardization (GRPO arcsine) vs unbiased raw-accuracy ascent (Dr.GRPO): which regime calls for which, and is there a middle ground?
- OP3: Credit for non-verifiable states/steps in agentic RL: how to assign credit when only the final outcome (or no outcome) is verifiable? (CrEST "magnitude not direction"; VPR verifiable process rewards.)
- OP4: Is hierarchical/structured credit (subgoal/intrinsic decomposition) necessary or emergent? (ArCHer/HiPER/G2PO vs HICRA emergence.)
- OP5: Interaction of credit assignment with memory/context curation and verifier design as co-designed interfaces. (MemAct; requirement c3f85d96.)
- OP6: Advantage-collapse-free group-relative credit as group size and accuracy saturate — when do non-group baselines (historical/off-policy) become necessary? (BV-Blend, Uncalibrated, AVSPO.)

## Open questions for after subagents return
- Verify F1-F9 against actual analyses; drop/adjust any not supported.
- Check for new tensions surfaced by cluster digests.
- Confirm latest-relevant-paper date + window for the recency requirement (requirement_848f5de6): newest is 2608.13179 CrEST (2026-08-15?) — confirm exact date from state.
