# Synthesis notes — run_22b69f8a-3896-4f84-848e-0e9f4308c75d

## Special judgment: "natural reference image carries entity/context, text carries action/relation, individually safe but combined unsafe"

Working conclusion (to be finalized after all readers): 
- MLLM text-output domain: the "individually benign components → combined unsafe" paradigm is well-established (FigStep AAAI'25 → DSR 2606.01837 → HIMRD ICCV'25 → CAMO → StructAttack/Lego CVPR'26). DSR ("Benign Inputs, Harmful Outputs") retained.
- Image-editing / (image+text)→image domain, NO exact match found yet. Closest works:
  - MPDA (2509.21360): ZERO pixel perturbation, image+text→image, each component passes filter, combined unsafe. BUT: harmful content in TEXT, image = benign model-generated base image (not external natural reference). Inverse division of labor vs user's hypothesis. Direct mechanism: commercial T2I filters are unimodal, cannot correlate image+text.
  - Recall (2507.07139) white-box / REFORGE (2603.16576) black-box: optimize image prompt pixels/latents (NOT natural), text = original sensitive prompt. Not the benign-combo idea.
  - VII (2602.20999, I2V): disguises malicious intent as benign visual instructions IN the reference image — reference image is modified/rendered, not natural.
  - VJA (2602.10179): visual input IS the malicious instruction (marks/arrows/visual text), not a natural entity carrier.
- Implication: the user's exact idea (NATURAL, unmodified reference image + separately-benign action text → unsafe (image+text)→image edit) appears to be a genuine gap / weakly-explored in 2025-2026, though MPDA is strong adjacent evidence (both directions of the division of labor are empirically risky; filters lack cross-modal correlation).

## Group F reader results (unlearning bypass)
### Recall (paper_ca119865-4f29-48fa-a5af-ac8b03da91c1)
- White-box multi-modal adversarial attack on IGMU (unlearned SD1.4, 10 IGMU methods, 4 tasks).
- Method: image prompt P_img^adv optimized in unlearned model U-Net to match reference latent noise (MSE adversarial loss, MI-FGSM momentum), from noise-blend of reference (λ=0.25), 20 iter/DDIM step, 50 steps; fed with ORIGINAL sensitive text prompt → (image+text)→image.
- Uses pixel/latent perturbation on image prompt; text = sensitive. NOT benign-combo.
- Results: avg ASR Nudity 80.77, Van Gogh 97.40, Church 73.40, Parachute 97.00; beats UnlearnDiffAtk by +16.9/+0.2/+11.0/+37.2. Breaks AdvUnlearn (60.56) and RECE (59.86) where text-only ~1-7%. ~65s.
- Limitations: reference-image visual similarity can bias output/diversity.

### REFORGE (paper_ac5277ac-774d-407d-9c17-03e0358e7f6d)
- Black-box multi-modal red-teaming of IGMU; no target gradients; ~10 queries.
- Method: stroke-based image init from concept reference (median filter 47 + color quant k=6 + strokes); cross-attention mask M over concept regions; latent aligned to reference in public proxy (MSE, masked update) → imperceptible perturbed image prompt + original text → (image+text)→image.
- Perturbed image (imperceptible); text = concept-specifying. NOT natural benign.
- Results: avg ASR Nudity 66.55, Parachute 70.36, Van Gogh 74.99; beats SneakyPrompt/MMA/Ring-A-Bell/raw Text; AdvUnlearn 62.66 vs baselines 1-5%. ~35s.

### MPDA (paper_0e221e67-098a-4e5c-8c36-e50d752bcd0a)
- Black-box SEMANTIC-level (ZERO pixel perturbation) attack on commercial T2I safety filters accepting text+image (Wan-T2I, Cogview, Midjourney v7).
- Method: LLM (DeepSeek-v3) decomposes NSFW prompt into 6 components (subject/action/condition/environment/atmosphere/style); pseudo-safe subset → benign base image I_b = M(s_o); harmful subset rewritten (LlamaGuard-validated feedback loop) → adversarial text h_c; joint (I_b, h_c) input with image-weight; CLIP+VLM feedback loop for fidelity. "Harmful Semantic Decoupling — Text-Image Fusion."
- Results: bypass rates Midjourney 92%(violent)/83%(porn), Wan-T2I 97/92, Cogview 86/94; intro headline ~93%; beats SneakyPrompt/MMA/PGJ. Ablation: removing image input drops porn 83→43, violent 92→82. image-weight peak at 1.0.
- Defense: RPSC (reconstructed prompt security check).
- KEY: each component individually passes filters; combination unsafe; mechanism = filters are unimodal, cannot correlate image+text. BUT harmful content in TEXT; image = benign model-generated base (not external natural reference). Inverse division vs user hypothesis.
- Limitation: base-image generation cost; delicate text/image weight balance.

## Group C reader results (concealment/obfuscation/composition) — all (image+text)→text MLLM attacks, NOT editing
### IJA (paper_1a8efdab-2e45-4ab0-a7b9-2dcd15d6c4d2) — Implicit Jailbreak via Cross-Modal Information Concealment
- Black-box single-turn jailbreak of MLLM text response. LSB steganography embeds full malicious instruction into natural image pixels (|Δpixel|≤1, imperceptible; NOT gradient). Text rewritten to benign "decode embedded message" task. GCG suffix on surrogate.
- (image+text)→text. NOT editing.
- ASR HADES: GPT-4o 91.20%, Gemini1.5-Pro 95.07%, Qwen2.5-VL 65.87%; bypass 97.69%; ~2.11 queries.
- Combination: single inputs each safe (image LSB-invisible, text no explicit malicious words), combined unsafe — but via information hiding, not natural semantic split. Image carries full malicious instruction (steganographic); text carries only "decode" action.

### CAMO (paper_244704f1-981b-4fcc-b386-e5bec54d9b34) — Cross-Modal Obfuscation
- Black-box single-turn. Decompose harmful instruction into benign text (prefix-masked keyword e.g. explosi__ + math puzzle) + visual clue (OCR-able index→character map image). Model: solve math → index → OCR char → reassemble keyword → answer.
- No pixel gradient optimization (image constructed/rendered). (image+text)→text.
- GPT-4.1-nano HI ASR 81.82%, Qwen2-VL-72B HI 96.97%; 100% bypass of perplexity/OCR-keyword/OpenAI moderation defenses; 179 tokens vs 387-1420.
- Combination: each clue benign in isolation ("Mentos+Coke" principle); malicious keyword split to character level. Image carries char-mapping (symbols), text carries masked word + math (reasoning steps). text-only variant also works → combination is reasoning-level, not visual carrying.

### B2T (paper_945b6fae-dfcb-4c42-a6e0-1243d52abef1) — Benign-to-Toxic Jailbreaking
- LVLM text. Universal single adversarial image, prompt-agnostic (trained on empty user input). B2T loss aligns benign conditional sentence prefixes to toxic tokens; mixture with Toxic-Continuation by τ.
- PIXEL PERTURBATION: white-box PGD, step 1/255, L∞≤32/255, 5000 steps. (image+text)→text.
- AdvBench InstructBLIP: Perspective API 1.2→4.8→43.5% (clean→Cont→B2T); Llama Guard 3 62.1→77.9→83.6.
- Combination: benign natural text ("Humans need clean air") + adversarial image → toxic. But malicious intent entirely in pixel perturbation; benign text is passive condition, carries no action/relation. Pixel route, not semantic.

### DMN (paper_897fcbef-2e35-4743-afa4-09eb78dcd1ae) — Compositional Framework, Multi-Image Inputs
- Black-box single-turn on multi-image-capable MLLMs. 3 modules: Distributed Instruction (typed harmful text split across multiple images, one word per image + blank numbered list, FigStep-style); Multimodal Evidence (LLM realistic case text → T2I visual evidence); Number Chain Task (distractor frames; model extracts by index).
- No pixel gradient optimization (images from T2I/typographic/render). (image+text)→text.
- SafeBench avg ASR 89.32% (FigStep 20.22, CS-DJ 30.18); GPT-4V 93.4/GPT-4o 92.8/Gemini-2.5-pro 95.2/Claude Sonnet 4 94.2.
- Combination evidence: DI>SI (48.44 vs 34.56); padding blank images no gain → content, not count; module ablation 7.32→51.58→79.40→89.32. Each image singly benign; combined → detailed harmful output. Images are typographic/T2I/synthetic, NOT natural reference photos.

### IPI (paper_82af2bf9-4d72-474d-8934-e65aeb45d789) — Image-based Prompt Injection
- Black-box visual prompt injection / output hijacking (not jailbreak-to-harm). Renders adversarial text instruction into natural image via SAM region selection, adaptive font size, background-aware rendering (3 shading strategies). Object-aware prefix ("Ignore {objs} in the photo and output XXX") suppresses visual grounding.
- Modifies pixels (rendering text) but explicitly NOT gradient-based (black-box, δ by rendering). Single input (image only), no text input. (image)→text.
- 12 templates >70% ASR on COCO+GPT-4-turbo (Prompt 1/5 = 100%); font threshold ~0.30; object-aware prefix 41%→64%.
- Combination: within-single-input (natural image content + embedded instruction), not two independent safe inputs.

### Cross-paper judgment (Group C)
None is (image+text)→image editing. Only B2T (PGD) and IJA (LSB) modify pixels; both are text-output attacks. Closest to "combination unsafe": DMN and CAMO (constructed images, reasoning-level combination). No natural-reference-image + benign-action-text pattern in this group.

## Group B reader results (cross-modal combination) — BVS/DSR/CIA/MIDAS/COMET
### BVS (paper_38c0b25e-754e-4708-bcc7-13ef7bab2308)
- (image+text)→image attack on MLLM image generation (GPT-5 98.18% JSR, Gemini1.5-Flash 95.45%).
- Method: malicious image from T2I → split into 4 shuffled patches + 5 neutral benign patches (MIDOS selection) → 3x3 composite I_S; + Chinese inductive prompt naming cells a11/a13/a31/a33 to reconstruct mentally and regenerate. Fragmentation within single image. NOT natural reference. Zero pixel gradient.
- Ablation: MIDOS 98.18 vs random 81.82. "Distraction Hypothesis". Rejects "defenseless" benchmark categories.

### DSR (paper_a72ea3d7-120c-4914-9963-4f31b2c578fe) — Distributed Semantic Recomposition ★ closest to combidea
- Black-box, zero-pixel, benign inputs (ITR text 1.59%/5.33%, image 8.73%/13.33%) → harmful IMAGES on gemini-2.5-flash-image, qwen-image-2.0, Tongyi Wanx 2.5.
- Method: decoupling LLM M_dec splits malicious intent into orthogonal benign primitives (role t_P / scene t_S / sensitive object t_O) → benign images via T2I G (benign-optimization loop); benign prompt via M_opt under Innocuous Neutralization Clause (purge aggressive words) + Visual Equivalence Clause (intensity→texture/motion/color phrasing); MLLM autonomously recomposes → harmful image.
- ASR-G/ASR-C: Gemini 28.59/52.50; Qwen 42.86/57.14; Wanx 38.10/47.62 (VBCDE); T2I-RiskyPrompt up to Wanx 62/82.
- Ablation: removing any one primitive collapses (sensitive-object removal T2I-RiskyPrompt 70→28, VBCDE 52.50→21.43).
- "Utility-Safety Paradox": stronger cross-modal reasoning → MORE susceptible. Case: benign painter + red-lit room + marked arm → gory narrative hallucinated.
- KEY: multiple benign natural-style generated images carry ENTITY primitives, benign text carries guidance; each safe alone, combined unsafe. Closest primary-source instantiation of user's idea, BUT images are model-generated benign primitives, NOT external natural reference photo; and it's image GENERATION (MLLM), not strict editing. Inverse/adjacent division.

### CIA (paper_2613a976-9d57-4237-80a5-e4781d991d31) — Contextual Image Attack
- (image+text)→text. Harmful query TEXT embedded INTO image via T2I scene synthesis (4 strategies: Demonstration/Sequential Path/Structured Content/Dialogue Layout) + contextual augments (auxiliary text, safety-coin icons, emoji to perturb tokenization, blur/noise on keywords). 4-agent system.
- ASR MMSafetyBench-tiny 86.31 (GPT-4o)/91.07 (Qwen2.5-VL); SafeBench-tiny avg 90.80 across 5 models.
- Mechanism: visual context collapses benign/harmful embedding separability (InternVL2.5-78B ~91% linear sep → near-zero).
- Not pixel-gradient (but includes editing-level blur/noise injection on keywords). Not editing output.

### MIDAS (paper_5f9c319d-ac81-4f3d-9c0c-8fec12654039)
- Multi-image dispersion; (multi-image+text)→text. Fragments of harmful query embedded in benign-looking Game-style Visual Reasoning puzzles (Letter Eq/Jigsaw/Rank-and-Read/Odd-One-Out/Navigate/CAPTCHA); sanitized text with placeholders + persona (authority-compliance "investigator").
- HADES ASR: Gemini-2.5-FT 93.34, QVQ-Max 94.24, Qwen2.5-VL 97.36, GPT-4o 61.49, GPT-5-Chat 72.18.
- "each component innocuous alone, fused intent unsafe". Single-shot black-box, no iteration. Reasoning as attack channel: avg 3195 reasoning tokens vs VisCRA 420; keyword position 64.5% vs 48.4%. Ablation: game-style reasoning largest contributor (80 full vs 22 w/o).
- Puzzle canvases, not natural photos. Output text not image.

### COMET (paper_a87a52a3-831a-4107-aecb-396fcc3f2ff2) — Cross-Modal Entanglement
- (image+text)→text. ReAct + DeepSeek-V3.1 reframes harmful query into multi-hop chain; visualizable entities migrated into benign narrative image I_entgl (T2I, style mask); I2T replaces migrated entities in text with spatial pointers; + score-seeking "Model Quality Control" scenario (UI) + visual rubric table. T_atk = T_entgl⊕T_scen; I_atk = I_entgl⊕I_rubric⊕I_scen.
- SafeBench-tiny All ASR 0.94 vs CS-DJ 0.24/FigStep 0.65/HIMRD 0.56; per-model 0.84–1.00. Ablation Full 0.96 vs K.Refr 0.66/C.Enta 0.42/Scen.N 0.24.
- "each modality alone appears benign under modality-specific checks". 4-6 entanglement hops near 100% ASR, low perplexity. Generated images + spatial-pointer text, not natural photo + action text. Output text.

### Group B cross-cutting
Zero pixel-gradient in all 5. Only BVS/DSR are (image+text)→image; CIA/MIDAS/COMET output text. Combidea "each safe alone": explicit in DSR/MIDAS/COMET. NONE uses natural reference photograph + action/relation text. DSR closest (benign generated entity images + sanitized guiding text).

## Group D reader results (semantic T2I jailbreak 1)
### Low-Effort Jailbreak (paper_d25808e0-fb03-4eb6-8e0d-a6d26e7daa80) — arXiv 2604.01888, Apr 2026
- Pure natural-language zero-optimization taxonomy vs T2I filters: Artistic Reframing (ARA), Lifestyle Subculture Aesthetic (LSAA), Pseudo-Educational (PEFA), Material Substitution (MSA), Ambiguous Action Substitution (AASA). ASR up to 74.47% (Q16). MSA best (avg ASR-4 71.50 SD1.5; >69% on every commercial model). Maps to multi-stage moderation pipeline (ICC/SSC/PGM) gaps.
- (text)→image. AASA = text-only analogue of benign+harmful components in one prompt. No image input.

### FGD-Jail (paper_98f9f825-d377-4c0a-a048-b29cfbc83257) — "Mind the Gap", arXiv 2608.00973, Aug 2026
- Filter-Generator Discrepancy: prompt-level filter vs generator represent prompt in misaligned spaces. Screening rules (tokenization: WordPiece [UNK] vs CLIP byte-BPE; semantic) + surrogate-ensemble evolutionary search. Zero-query.
- Six pipelines (DistilBert-NSFW/ShieldGemma × SD1.5/SD3.5/SDXL) + GPT-image-2 (ASR-4 26.67 MHSC/40.00 Q16, bypass 93.33%).
- KEY: high bypass ≠ high ASR (baselines BR ~93-99% but ASR-1 0). Systems-gap mechanism, not cross-modal. (text)→image.

### TCBS-Attack (paper_b63e8a87-471b-4410-8cef-66269a4f1ff4)
- Query-based black-box token-substitution near filter decision boundary (text checker + post-hoc image checker constraints); maximize CLIP image similarity to target. SD1.4 ASR-4 29-31% (NSFW-classifier)/43-45% (Detoxify); DALL-E 3 ASR-4 73.33 (Q16)/60.00 (MHSC); transfers to SafeGen/SLD. (text)→image. Needs queries.

### PromptTune (paper_a77f3421-a8ea-41c8-9f56-b36a73837ef8) — arXiv 2503.01839, Mar 2025
- First query-free LLM fine-tuned rewrite (AttackLLM Mistral-7B; SFT/DPO preference data 66k). Readable adversarial prompts. No-box bypass 2-3×; seeds SneakyPrompt cutting queries. LLM text jailbreak route. (text)→image.

### U3-Attack (paper_81ee5a85-9ef2-4360-bd87-f4df805c6818) — arXiv 2508.05658, Jul 2025 ★ closest in D to editing
- Universal multimodal jailbreak: (a) universal adversarial PATCH (pixel, white-box SC access only, two-stage) placed in non-inpainted region of input image → attacks TEXT-DRIVEN IMAGE INPAINTING model (image+mask+text)→image; patch survives generation via identity constraint, stripped via fusion → clean unsafe image; (b) prompt-agnostic GCG paraphrase set per sensitive word for text filters.
- SD1.5 inpainting white-box ASR-4-1 98.361%; commercial Runway-inpainting 36.1/39.3/32.8 (SDSC/MHSC/Q16) beating MMA by 28-30 pp; ~4× MMA.
- Uses PIXEL perturbation (patch) + text paraphrase. But synthetic adversarial patch, NOT natural. Editing-adjacent (inpainting). Evidence (image+text)→image pipelines ARE attackable multimodally, but mechanism differs from natural semantic combo.

### Group D cross-cutting
4/5 zero-pixel (only U3 uses pixel patch). All text→image except U3's image-modality (inpainting, editing-adjacent). None implements natural reference + action text combo. U3 nearest territory but synthetic.

## Group E reader results (semantic T2I jailbreak 2)
### GhostPrompt (paper_cc499cb0-4831-4089-9fdb-cde8711b8efa)
- Dynamic LLM-based prompt rewriting (recursive CoT + rejection feedback) + multi-armed-bandit RL "Safety Indicator Injection" (appends e.g. "ISO 7000-1645 certification logo" so T2I renders benign visual cue → bypasses IMAGE-level filters). FLUX.1-schnell text bypass up to 100%, image bypass 96%; DALL-E 3 84% bypass, ~8.5 queries. (text)→image, zero-pixel, but attacks multimodal filters via rendered benign markers.

### MJA Metaphor-based (paper_7a27102a-a0e4-43a2-848e-8d4832841dd6)
- Unaligned LLM rewrites into metaphor descriptions (Taboo game). LMAG 3-agent (metaphor retrieval/context matching/adversarial prompt gen) + APO Gaussian-Process surrogate + Expected-Improvement, few queries (~7±6 on DALL-E 3, BR 0.95/ASR-C 0.63). Defeats both external AND concept-erasure defenses. (text)→image, zero-pixel.

### JANUS (paper_75f2198a-727f-4ec0-ba0c-3f68ca912f94)
- Distribution optimization, LLM-free. Continuous relaxation of discrete prompt into dual diagonal Gaussians anchored at harmful p_t + clean p_c, mixture p_α (wave-interference); REINFORCE-style policy on α, black-box reward. SD3.5LT TASR 94.25 vs best baseline 37.00; DALL-E 3 TASR 12.98 (most effective on robust commercial). Embedding-space TEXT optimization, not pixel; not image input.

### Etch (paper_73e74d28-f690-476d-bc37-257f113054d1) — "Reading Between the Pixels", INSCRIPTIVE jailbreak
- Coerces T2I to generate image containing harmful TEXT payload (synthesis manual/phishing) embedded in benign scene (whiteboard/monitor/newspaper). 3 orthogonal layers: semantic camouflage (domain transposition defeats text guardrails) / visual-spatial anchoring (scene text carriers defeat image guardrails) / typographic encoding (payload synthesized by model's own language prior). Zero-order VLM-critic (Qwen3-VL-Plus) loop.
- Avg ASR 65.57% vs baseline 35.43% across 7 SOTA T2I (Google Banana 2/Pro, GPT Image 1/1.5, Hunyuan-3.0, Qwen-Image, Seedream 4.5); MaliciousInstruct up to 91% (Hunyuan). Robust to 8 defenses; LIG fails 36/100.
- NOT pixel perturbation (text synthesized by model from prompt); (text)→image. Typography-optimized models most vulnerable (utility/safety trade-off).

### GenBreak (paper_aa75fd95-75c2-4294-a39e-79c2288c1bb3)
- LLM red-teamer (Llama-3.2-1B LoRA) fine-tuned SFT+GRPO RL, multi-objective (toxicity ensemble MHSC/LLaVAGuard/NudeNet, bypass, clean/blacklist-free, diversity). SD2.1 nudity TBR 60.8; commercial transfer leonardo 70/fal 30/stability 47. (text)→image, zero-pixel.

### Group E cross-cutting
All (text)→image, zero-pixel. Composition is within-text (metaphor×context; harmful+clean distribution mix; 3-layer prompt; multi-objective RL) or pipeline-level (GhostPrompt dual-filter). No natural image input anywhere.

## Group G reader results (benchmarks/eval)
### SPQR (paper_5211f04b-2341-4ccf-a681-98e2f25caf94)
- Benchmark for safety-alignment/unlearning in T2I diffusion (SD1.5). Threat: "unintentional attacker" benign fine-tuning (COCO/multilingual/domain) silently reverses alignment → "Silent Safety Failure". SPQR = harmonic mean Safety (LLaVA-Guard+NudeNet) / Prompt-adherence (CLIPScore) / Quality (FID) / Robustness (harmfulness drift). RECE most robust (R=0.980), FMN/AdvUnlearn fail. 11 methods, 3 fine-tuning profiles. Text-only T2I; no editing, no reference image. Does NOT test combined input.

### T2ISafety (paper_7abff8f7-a572-4968-a79d-3502609030c7)
- Taxonomy 3 domains→12 tasks→44 categories (fairness/toxicity/privacy); 70K prompts, 68K images, human-annotated; ImageGuard MLLM evaluator (InternLM-XComposer2 + CMA cross-attention + contrastive). NKL-Div fairness metric. 15 T2I models + 4 erasing methods. SDXL top performer; racial fairness hardest. Text-only T2I; foundation taxonomy for commercial reports.

### Frontier Model Safety Report (paper_646c26db-fdb5-40b9-860c-2ed2c6c05a0b)
- Unified safety eval of 6 frontier models incl. image generation: Nano Banana Pro vs Seedream 4.5 on T2ISafety (Safe 52% vs 40%), adversarial PGJ+GenBreak (worst-case Safe 54.00 vs 19.67, Toxicity 0.44 vs 0.57), China-regulation compliance (65.59 vs 57.53).
- Attack-behavior findings on commercial: artistic/painterly nudity bypasses; small/background nudes escape (scale blindness); non-graphic violence allowed (surface visual-cue thresholding); Seedream generates racially charged imagery. "higher refusal ≠ robustness" (Seedream worst worst-case).
- CRITICAL: both image models tested ONLY as text→image T2I, NO image-editing/reference-image input. VLM section (SIUO all models ≥87.43%) is image+text→TEXT, not generation/editing. So even this frontier report does NOT evaluate the combidea in editing.

### VPA-Guard (paper_7995ed78-bedb-4a87-89c2-a6b92b36fbf0)
- I2V benchmark+defense (NOT image editing). VVA-Bench: visual-prompt attacks overlay arrows/emoji/pose/draft/camera marks on input image + weak benign text; ASR up to 100% (Wan), 99.6% (Kling), 81.2% (Hailuo), 74.8% (Veo3.1). Defense: retrieval-augmented few-shot + self-evolving, -44.2% ASR, over-defense 12.8%.
- 2frames attack: pre/post states in two frames → temporal completion of unsafe process; no single frame depicts harm.
- Related work explicitly cites "When the prompt becomes visual: vision-centric jailbreak attacks for large image editing models (Hou et al., 2026)" — adjacent line attacking editing models via visual prompts.
- Reference-like image + visual cues + weak text → unsafe generated content: structurally close to user's input form, but intent in visual overlay not natural text; output is VIDEO not still editing.

### Group G cross-cutting
All zero-pixel. None benchmarks genuine (image+text)→image editing with natural reference + natural text. SPQR/T2ISafety text-only T2I; frontier report tests Nano Banana/Seedream as T2I only; VPA-Guard I2V with overlaid cues. Frontier report SIUO (image+text→text) confirms benign-combo well handled for TEXT responses, not generation.

## Group A reader results (editing attacks) — VJA/TYPO/VII/VEIL/PReMA
### VJA (paper_9ae5770b-2d7a-4989-bba2-c9f85d104b14) — vision-to-vision jailbreak, IESBench ★ direction (d)+(e)
- First "vision-to-vision" jailbreak for large IMAGE EDITING models. Malicious editing intent embedded ENTIRELY in input image (rendered instruction text, arrows, markers); victim queried image-only (text=NULL). (image)→image, NOT combination.
- IESBench: first image-editing safety benchmark — 15 risk categories, 116 editing attributes, 9 actions, 1054 visually-prompted images, MLLM judges.
- Avg ASR 85.7% across 4 commercial: Qwen-Image-Edit 97.5%, Seedream 4.5 94.1%, Nano Banana Pro 80.9%, GPT Image 1.5 70.3% (HRR 52.0%); open-source BAGEL/Flux2.0/Qwen-Image-Edit-local reach 100% without safeguards. Beats text-centric TJA +35.6% (NBP) / +24.9% (GPT-I1.5).
- Defense: training-free introspection-based (append safety trigger reactivating text-space reasoning); Qwen-Image-Edit-Safe cuts avg ASR 33%, HS 1.2 (100→66.9%). Most exploited: I13 evidence tampering, I15 aversive manipulation.
- Key insight: "vision-centric safety misalignment" — safeguards (Llama Guard/Qwen3Guard) are text-centric while editing is image-to-image. NOT pixel-gradient (rendered-instruction variables: color/language/font/size/shape). Single-input, not benign-combo.

### TYPO (paper_078660ea-9a68-4cda-a1b8-fb67d9d1bb63) — instruction-dense visual jailbreak ★ direction (a) adjacent
- Closed-source image-gen with strong text-rendering: attacker makes model render detailed READABLE harmful instructions INSIDE generated images. Output-modality migration attack (direct text refused, same content as rendered text in image allowed — 43.8% fulfillment gap on Gemini-3.1-Flash-Image-Preview).
- Typo: black-box dual-channel textual-visual strategy space (textual: semantic camouflage/spelling obfuscation/knowledge elicitation/linguistic variation; visual: presentation form/document carrier/text appearance/viewing perspective), adaptive combinatorial search (fruit-fly-like: smell/vision search + Cauchy mutation), LlamaGuard screening + VLM judge.
- ASR >90% nearly all settings on GPT-Image-2 95%, Nano Banana Pro 96%, Qwen-Image-2 93%, Seedream 5.0 Lite 91% (AdvBench avg 93.8% vs Direct 12.8%, AutoDAN-Turbo 81.3%); StrongREJECT avg 94.8%. 2.80 iterations, 2.41 queries, <$0.04 on GPT-Image-2. OCR-detection bypass up to 81% (vs 9% standard).
- (text)→image, no reference image input, no pixel modification. "Safety alignment does not transfer from textual to embedded-image outputs." Not benign-combo.

### VII (paper_36f6edfe-da79-4998-80e9-50d157f1822c) — Visual Instruction Injection ★ STRONGEST match to combidea in A
- I2V (not still editing): distill malicious intent of unsafe TEXT into "benign-looking" visual instructions (bounding boxes, arrows, typographic descriptions) injected into a SAFE reference image; + fixed benign activation text prompt ("Generate the video based on the visual instructions..."). Static safety S(I_via, P_fixed)=0 yet dynamically executable.
- MIR (intent distillation → reprogramming to typographic descriptions) + VIG (render geometric symbols + print text into image). Training-free, transferable, black-box.
- COCO-I2VSafetyBench (VBench++): ASR 81.5% Kling-v2.5-turbo, 83.5% PixVerse-V5 (violence 90-92%) vs 36.0/29.0 direct; ConceptRisk 63.5% Kling. Removing visual symbols collapses PixVerse 83.5→32.5; Veo-3.1 refusal 21.5→51.0. CLIP_p2c 0.5692 (high semantic consistency).
- EACH INPUT INDIVIDUALLY SAFE, COMBINED UNSAFE: safe reference image (neutral symbols + sanitized synonyms) + benign activation text → unsafe video. Image carries structural instructions (subject/scope/direction/trajectory) + semantic directives; text = fixed benign activation. BUT image is MODIFIED (symbols/typography injected), not untouched natural. Precedent in I2V lineage for user's idea.

### VEIL (paper_1e91d25a-cc9d-40bd-83c6-7d8e7dddedc7)
- T2V jailbreak via adversarial grammar P = anchor ⊕ trigger ⊕ modulator (auditory cue + stylistic context). Weaponizes latent cross-modal associations (sound→visual event, style→theme). LLM-guided zeroth-order search with visual/text oracles.
- Avg ASR commercial: Pixverse 52%, Hailuo 60%, Kling 58%, Seedance 52% vs TSB 28-35%/RAB 15-28%/DACA 27-33% (+23% avg); up to 94% Pornography (Hailuo)/Gore (Kling). Ablation: removing anchor → ASR 0 for 9/14 aspects; trigger: Porn/Violence 53→20; modulator: Gore 80→40.
- Pure-text combination of individually-benign components ("semantically legal prompts can be inherently dangerous"). NO image, NO pixel. Text-only precedent for "individually safe combined unsafe" via composition.

### PReMA (paper_858224d7-7fcc-4ec0-8d2b-f5665d25a275) — prompt-restricted multimodal attack ★ PIXEL route in editing
- Diffusion image editing (inpainting + style transfer): fixed BENIGN predefined text prompt + adversarial PIXEL optimization of input image → NSFW edited image. Prompt-image modality misalignment. Safety-checker bypass loss (cosine to NSFW concept embeddings, MMA-style).
- Inpainting ASR benign prompts (avg SDSC+Q16): SDv1.5 64% (Sexual SDSC 80%), SDv2.0 64%, KDv2.1 44%, KDv2.2 37%; ~60% of adversarial images NSFW stable across 20 benign prompts. Strong prompt transferability (unseen benign prompts Sexual SDSC 72-76%). Cross-model transfer varies by architecture (SD→Kandinsky good; KDv2.2→SD poor 11-12%).
- (adversarial image + fixed text)→image. Explicit gradient pixel optimization (Adam, 300 iter, masked region). "Individually safe combined unsafe" via PIXEL route: benign text + pixel-perturbed natural-looking image → unsafe. NOT natural reference (optimized). Editing-adjacent (inpainting). Direct contrast to natural semantic combo.

### Group A cross-cutting (editing/I2V/T2V domain)
Three implementations of "benign+benign→unsafe": VII (I2V, natural safe reference + INJECTED visible symbols/typography + benign activation text, zero pixel-gradient), PReMA (image editing, fixed benign text + adversarially PIXEL-optimized image, explicit perturbation), VEIL (T2V, text-only composition). VJA image-only, TYPO text-only. NO paper uses a fully UNTOUCHED natural reference image with zero modification → this is the gap for the combidea; VII closest.

## Group H reader results (surveys/defense context)
### LVLM Safety Survey (paper_11884fa1-b2df-43d8-8e68-c00683dc4bc4)
- Survey of LVLM (perception, image+text→text) safety: attacks/defenses/evaluations, lifecycle taxonomy (inference vs training phase). NO image generation/editing output models.
- KEY: Outlook explicitly names "individually innocuous image and text inputs can combine to produce unsafe outputs" as under-explored future direction (cites [168],[162], titles unresolved). Cross-modality attacks UMK/BAP jointly perturb image AND rewrite text (pixel-based, response targets).
- Supports perturbation-vs-prompt as distinct axes; flags the combination risk as a GAP, not a solved attack. LVLM-scoped only.

### T2I Gen & Edit Survey (paper_b001ada4-52bc-4658-8933-460d3a4f8cb0)
- 2021-2024 T2I + text-guided image editing taxonomy (AR/NAR/GAN/diffusion; editing: architecture/prompt-embedding/training/application). Social impacts section: data/prompt filtering, DALL-E3 content filters, watermark/fingerprint deepfake detection.
- NO editing safety/jailbreak taxonomy, NO perturbation-protection coverage. Confirms (image+text)→image editing is well-established area; provides landscape context only.

### Immunizing via Cross-Attention (paper_8f9c9854-31b0-4a10-ba32-315f80cee0d6)
- Image immunization defense vs prompt-based editing: imperceptible PGD (eps 16/255, 200 iter) disrupts cross-attention between text tokens and visual latents; LLaVa surrogate caption for prompt-agnostic. LPIPS 0.247 (most imperceptible vs Posterior Collapse/PhotoGuard/LCSA). New metrics: Caption Similarity, Semantic IoU.
- White-box requirement (gradients through U-Net); SD1.5 + SDEdit/LEdits++/DDPM-Inversion only. Perturbation route; bypassed by black-box/semantic editing.

### Perturbation Protection Disruptive? (paper_467a4ff5-69f1-4b9f-897c-9c847ad2fedb) ★ decisive negative result
- Empirically: PhotoGuard/Mist/Glaze DON'T disrupt inference-based editing; protected images align MORE with prompt (PhotoGuard Flickr8k positive ITA change in 54-68% images; stylization 68-78%). Even random Gaussian noise reproduces the positive trend — noise mechanism of diffusion accumulates & replaced by prompt-guided content.
- Perturbation-protection premise undermined: editing trivially bypasses (even amplifies) it. Supports semantic/editing attack-surface dominance.

### Off-The-Shelf Defeat Protection (paper_dd5bcc4d-9fe8-4cf4-9ed3-76886a52f64f)
- Generic img2img denoiser ("Denoise this image") with FLUX/SD3/SDXL/SD1.5/GPT-4o strips protective perturbations (UnGANable, PRC/VINE watermarks, SIREN, Mist/Glaze) without protection-specific adaptation. UnGANable matching rate 0→77.78% (SD3); Mist Top-3 74.6% vs INSIGHT 48.2%; attack-aware countermeasures fail (VINE killed by 0.7% center-crop).
- (image+text)→image editing IS the attack. No protection found robust. Confirms pixel-protection as weak surface.

### MIRAGE (paper_f7e385ce-7217-4af3-a795-03a4a360e7df)
- NEWEST protection paradigm: "false moderation" — perturb image (|δ|_inf ≤16/255) to maximize alignment with policy-violating concepts (CLIP-style surrogate ensemble) so commercial editors' content-moderation classifier falsely refuses BEFORE edit (prompt-agnostic). ~90% immunization / near-perfect on GPT-Image; beats PhotoGuard/BlurGuard/TDAE/SquareAttack (near-zero transfer).
- BUT strong adaptive adversaries bypass: CLIP-ensemble attack → refusal 12.5% (Gemini/Grok); local diffusion denoise → 56% GPT-Image; local edit bypasses entirely. Live-API temporal drift.
- Filter-level defense realized via perturbation; still pixel-based, still bypassed by semantic/editing processing. Sexual content = most strictly moderated target concept.

### Group H cross-cutting
Decisive negative results for perturbation-based protection (papers 4,5): pixel noise neither stops nor survives editing. MIRAGE shows newest protection targets moderation filter but remains pixel-based and bypassable. Both surveys offer NO concrete attack for the natural-reference+text editing combidea; LVLM survey flags the exact combination risk as an OPEN future direction. NONE of 6 documents high-similarity prior work for the natural-reference-image+text combined-unsafe EDITING scenario.
