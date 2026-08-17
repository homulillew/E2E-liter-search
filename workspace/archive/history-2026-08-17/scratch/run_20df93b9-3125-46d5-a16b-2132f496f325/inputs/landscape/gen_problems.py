import json, os
RUN = "run_20df93b9-3125-46d5-a16b-2132f496f325"
BASE = f"/data/WSH/liter-search/workspace/scratch/{RUN}/inputs"
OUT = f"{BASE}/landscape"
loc = {}
for d in ("cluster_a","cluster_b","cluster_c","cluster_d","cluster_e","cluster_f"):
    for fn in os.listdir(f"{BASE}/{d}"):
        if not fn.endswith(".json"): continue
        try: x = json.load(open(f"{BASE}/{d}/{fn}"))
        except Exception: continue
        if x.get("key_locators"): loc[x["paper_ref"]] = x["key_locators"][0]
mine = {
 "paper_1525edde-4a59-4084-851d-889b75ccda74":{"kind":"section","value":"From Reasoning to Agentic"},
 "paper_91954622-2eaa-4354-9aa3-069254cb37f0":{"kind":"section","value":"Advantage Function Estimation"},
 "paper_5cb55f65-328d-444d-a2db-3f165df28194":{"kind":"section","value":"The Optimal Baseline"},
 "paper_17f69fe1-7d0b-428b-85f8-c4e6aa2c2540":{"kind":"section","value":"Grpo With Verifiable Rewards As An Adaptive Weighted Contrastive Loss"},
 "paper_872c5742-607e-4e1d-9441-7d40efc28f89":{"kind":"section","value":"Dapo"},
 "paper_219fd664-f74b-4fe3-8d12-9d635ed0fbb0":{"kind":"section","value":"VAPO: Addressing the Challenges in Long-CoT RL"},
 "paper_fda3bb91-9915-4551-86c8-129d30b76570":{"kind":"section","value":"Analysis on Reinforcement Learning"},
 "paper_b6662fed-3512-4ab6-96f9-0b1827d945a8":{"kind":"section","value":"What the Division Optimizes"},
 "paper_b27a9bc8-4a5a-43d1-82fb-df0ab4542a02":{"kind":"section","value":"Bridging GRPO and DPO with Contrastive Learning"},
}
loc.update(mine)
P = {
 "survey":"paper_1525edde-4a59-4084-851d-889b75ccda74","gae":"paper_91954622-2eaa-4354-9aa3-069254cb37f0","reinforce":"paper_5cb55f65-328d-444d-a2db-3f165df28194",
 "grpo_theory":"paper_17f69fe1-7d0b-428b-85f8-c4e6aa2c2540","dapo":"paper_872c5742-607e-4e1d-9441-7d40efc28f89","vapo":"paper_219fd664-f74b-4fe3-8d12-9d635ed0fbb0",
 "drgrpo":"paper_fda3bb91-9915-4551-86c8-129d30b76570","gsd":"paper_b6662fed-3512-4ab6-96f9-0b1827d945a8",
 "vcppo":"paper_809bdb45-624b-4408-b191-f212a05e6208","gspo":"paper_2dc9b53d-c70c-42e4-9d32-d24e2a3f6a62","grpol":"paper_2208d0b5-cc0f-4f02-a39e-f75a61ab6af3",
 "twogrpo":"paper_b27a9bc8-4a5a-43d1-82fb-df0ab4542a02","gpg":"paper_4afb8f2c-6cd8-4eae-b799-bca8d12f6806","drpo":"paper_941b4faf-6762-4a0a-a3c2-7aa7d29cc7f8",
 "gdpo":"paper_45d4178f-e498-472d-b56c-6559911566bb","avspo":"paper_e29e0009-4a40-45ca-b4d6-f5da17d89a5e","bvblend":"paper_bfdb0826-24b0-490b-91a7-770ac20d2a26",
 "pgfound":"paper_527bba04-8ffc-4910-86ad-665ee892af9e","uncal":"paper_b0c915ab-bc50-406f-8132-45d3fc616a45","hista":"paper_7b197087-0a2c-456e-8e9d-6daba8a73478",
 "pure":"paper_380112a2-da93-4978-bc6d-f4987d2dea4c","capo":"paper_e276e53e-9a79-41cc-8b0b-608dcc0e28ee","crm":"paper_c63b2c4f-1982-48d0-80ea-e4ea8562f8b1",
 "uprm":"paper_95347deb-a7aa-493b-8323-7809dd896fb8","ibpo":"paper_ef3ffd3a-843e-4a6f-afdd-156909edc9c3","procthink":"paper_4fc14c2a-7d79-47c1-ab4d-bbc83d577bcf",
 "vpr":"paper_1cabfe2d-3a1a-4612-8738-0fab2e228179","finestep":"paper_17e22787-fe93-4993-9aad-334f9d6b0347",
 "restmcts":"paper_882ce140-a082-442e-b04d-e92b1611ec75","treerl":"paper_bbe93fd3-5e35-4417-822f-637243686037","deepsearch":"paper_3b7bb640-d011-4406-8f60-06ed9bb3196a",
 "mctsdpo":"paper_a435baa7-56af-4a73-b4df-d26c7f75fca8","treeps":"paper_71031902-ab32-4ffa-b750-ac7e0c7699c2","groundedprm":"paper_82d3b223-80b4-445b-bd3f-bb967eaccc09",
 "slate":"paper_44138cf4-8ce8-4fe8-844f-07eb6ba9671e","pica":"paper_45d6a689-bacd-4508-b781-b7b9e032db30","bicaa":"paper_f5519c01-13d2-484f-84d1-799561e9fed0",
 "igpo":"paper_66f0466c-99ee-40fc-8cac-5790c5f08051","taco":"paper_819d9c2f-2873-4c92-965e-36ca1d64acbd","bipace":"paper_e044490e-b247-4759-aac5-93a0778f04aa",
 "beacon":"paper_a1d86503-a61f-451e-a499-0622bc141657","praise":"paper_ab5f70fc-ab2f-4ac3-93b8-adf7aa139d54",
 "archer":"paper_93a85bc7-5005-4474-b741-7243fa824ac9","gigpo":"paper_a94be012-bd19-4670-86b9-ee6bc4a8b87a","sweetrl":"paper_1c5d3c73-dcfb-4d4f-9748-8bec1c82e544",
 "gtpo":"paper_17877b67-bc7a-44a0-b801-80cf3bb1070b","tcpo":"paper_edb4267f-f650-48c5-bce6-dce29059ff59","g2po":"paper_dc05bfe1-0480-4d52-ba97-e37e35f49a81",
 "hgpo":"paper_4027f8e8-343e-4e7f-ad4e-873ba85581d4","hiper":"paper_b0333043-de8c-434c-a4bd-069cbbd66420","hicra":"paper_bd34f3c1-64c9-4000-a5a3-f65f69a97980",
 "pguide":"paper_86f33b87-7432-4a76-a41d-9a854802a20d",
 "cca":"paper_39576672-6c26-4c0e-95fd-64871549eb18","dae":"paper_b2c3e14b-d6b1-4957-a6cc-d40b36abf103","phishap":"paper_249a4db9-082a-4170-b660-23661c85aeea",
 "memact":"paper_46e27df1-5d3d-46b2-81d1-cd61c0b01b36","sae":"paper_882a9d34-06df-455f-8926-24f6a7add924",
}
def s(rel, aids): return [{"paper_ref":P[a],"relation":rel,"locator":loc.get(P[a])} for a in aids]

problems = [
 {"name":"right-credit-granularity-for-long-horizon-agentic",
  "statement":"长程智能体 RL 中正确的信用粒度是什么？结果级太稀疏、token 级太嘈杂、轮/步级需要更稠密监督；是否随任务（搜索 vs 推理 vs 工具调用）与地平线长度而变，且各粒度之间是否存在可证明的样本效率/方差权衡？",
  "approach_refs":["outcome-group-relative-credit","step-token-process-credit","multi-turn-hierarchical-credit"],
  "sources": s("SUPPORTS",["survey","tcpo","vpr","finestep"])},
 {"name":"standardization-vs-unbiased-accuracy",
  "statement":"组标准差标准化（GRPO 的方差稳定 arcsine 目标，含难度偏差与校准成本）与无偏原始正确率上升（Dr.GRPO）之间如何权衡？什么 regime（组规模、奖励确定性、难度分布）下标准化值得，以及是否存在同时保留方差控制又不引入偏差的中间路线？",
  "approach_refs":["outcome-group-relative-credit","unbiased-mc-outcome-credit"],
  "sources": s("SUPPORTS",["gsd","drgrpo","uncal","gdpo","avspo","bvblend"])},
 {"name":"credit-for-non-verifiable-states-and-steps",
  "statement":"智能体 RL 中当只有终端结果（或连结果都不可验证）时如何分配信用？'验证器定方向、教师调幅度'式的方向/幅度分离、可验证过程奖励（VPR）、以及过程信用对终端锚的依赖（BiCAA/BEACON）都指向非可验证状态信用是核心开放问题——弱信号源（弱 oracle、无监督过程）会主动有害还是可被稳健利用？",
  "approach_refs":["search-agent-structured-credit","step-token-process-credit","causal-counterfactual-credit"],
  "sources": s("SUPPORTS",["vpr","bicaa","beacon","uprm","capo"])},
 {"name":"impose-or-emerge-hierarchy",
  "statement":"层级信用结构应被显式施加（ArCHer/HiPER/G2PO 的子目标/轮次/段分层）还是从纯结果 RL 中涌现再被利用（HICRA 的规划 token 重加权）？显式分层的收益在长而嘈杂的轨迹上更大，在强模型短轨迹上更小——分层的必要性与自动发现层级的方法仍无定论。",
  "approach_refs":["multi-turn-hierarchical-credit"],
  "sources": s("SUPPORTS",["hiper","hicra","archer","hgpo","g2po"])},
 {"name":"minimal-sufficient-group-size",
  "statement":"组相对信用需要多大的组？2-GRPO 证明 G=2 以量化优势即可（12.5% rollout 保持 97.6% 性能），AVSPO 的经验最优组在 [6,8]，而 PG-foundations 显示有效梯度秩≈2、大组收益递减。最小组规模、组内方差控制与 rollout 预算之间的最优配置没有一致答案。",
  "approach_refs":["outcome-group-relative-credit"],
  "sources": s("SUPPORTS",["twogrpo","avspo","pgfound","grpo_theory","gspo","gpg"])},
 {"name":"credit-for-memory-and-context-edits",
  "statement":"信用分配与记忆/上下文管理的接口仍停留在粗粒度：MemAct 把记忆编辑作为动作并以段级组相对轨迹优势训练，但明确无法归因单个记忆动作；长程智能体中'哪些上下文保留决策对最终结果有贡献'的细粒度因果归因仍基本是空白。",
  "approach_refs":["causal-counterfactual-credit","multi-turn-hierarchical-credit"],
  "sources": s("SUPPORTS",["memact","hgpo"])},
 {"name":"prm-supervision-signal-vs-credit-scheme",
  "statement":"PRM-only 奖励是否必然导致奖励黑客？PURE 断言求和/min-form PRM-only 训练终将黑客，uPRM 用无监督联合评分 PRM 在 PURE 框架下成功完成 RL 而其 SFT 孪生塌缩——说明 PRM 的训练信号（而非信用方案）可能决定黑客倾向。可验证/无监督/生成式步信号的可信度与黑客风险如何界定仍开放。",
  "approach_refs":["step-token-process-credit"],
  "sources": s("SUPPORTS",["pure","uprm","crm","groundedprm","vpr"])},
]
for i, p_ in enumerate(problems):
    with open(f"{OUT}/problem_{i:02d}.json","w") as fh:
        json.dump(p_, fh, ensure_ascii=False, indent=2)
print("problems written:", len(problems))
