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

findings = [
 {"name":"std-division-is-variance-stabilizing-transform",
  "statement":"结果级组相对信用中，除以组标准差这一单步操作把隐式优化目标从原始正确率 E_x[p] 变成方差稳定变换 E_x[2·arcsin√p]（GSD identity 大组极限）；其引入的'题目难度偏差' w(p)=1/√(p(1−p)) 恰是该变换的导数，极易/极难问题被过度加权。Dr.GRPO 通过去掉该除法恢复精确 PPO 目标与原始正确率目标。",
  "approach_refs":["outcome-group-relative-credit","unbiased-mc-outcome-credit"],
  "sources": s("SUPPORTS",["gsd","drgrpo"])+s("QUALIFIES",["grpo_theory"])},
 {"name":"advantage-collapse-in-homogeneous-groups",
  "statement":"二元可验证奖励下，当组内奖励同质（全对或全错）时组标准差 σ=0，标准化优势全部为零、梯度消失（advantage collapse）。各方法独立以虚拟样本注入归一化统计（AVSPO）、语义聚类历史基线混合（BV-Blend）、丢弃同质组（DAPO 动态采样）等方式缓解；零方差结构（Var(A_i)=(R−1)/R·σ_r²、Cov=−σ_r²/R）已获形式证明。",
  "approach_refs":["outcome-group-relative-credit"],
  "sources": s("SUPPORTS",["avspo","bvblend","dapo","pgfound","gsd"])+s("QUALIFIES",["twogrpo"])},
 {"name":"token-level-loss-normalization-is-a-credit-decision",
  "statement":"响应级长度归一化（除以 |o_i|）本身是信用分配决策而非中性实现细节：Dr.GRPO 证明它引入响应长度偏差（正确答案偏向更短、错误答案偏向更长），并混淆'长 CoT 涌现'的经验解读；DAPO 的 token 级损失与超长奖励塑形则是在同一轴上的刻意设计。主流开源 PPO 实现的长度归一化与精确 PPO 目标不一致。",
  "approach_refs":["outcome-group-relative-credit","unbiased-mc-outcome-credit"],
  "sources": s("SUPPORTS",["drgrpo","dapo"])},
 {"name":"calibrated-critic-recovers-token-level-credit",
  "statement":"长序列推理中，评论家的初始化与 λ 解耦决定基于价值信用是否优于免评论家组相对信用：VC-PPO/VAPO 以离策略 MC 返回预训练价值 + 解耦 GAE（λ_critic=1.0, λ_policy≈0.95）恢复对 GRPO 的优势；SAE 以分段边界自举减少每 token 价值误差累积；Hista/Numca 指出普通训练中的 critic 会退化到组均值基线，价值校准是成败关键。",
  "approach_refs":["value-based-credit"],
  "sources": s("SUPPORTS",["vcppo","vapo","sae","hista"])+s("QUALIFIES",["gae"])},
 {"name":"step-credit-aggregation-min-form-vs-summation",
  "statement":"步级过程信用的聚合形式可能是因果变量：PURE 证明 min-form（最差步主导）的 Q 值误差不随步数累积（ε vs ε/(1−γ)），求和形式在长推理中训练塌缩；CRM 在 log 空间求和（S(T)=∏e^{r_t}）实现条件奖励分解并声称对奖励黑客稳健，把失败归因于步分数与结果不一致而非聚合形式。'聚合形式是否是塌缩因变量'在步级路线内存在直接冲突。",
  "approach_refs":["step-token-process-credit"],
  "sources": s("SUPPORTS",["pure","crm"])+s("QUALIFIES",["uprm"])},
 {"name":"process-only-credit-insufficient-without-terminal-anchor",
  "statement":"在搜索/智能体设定中，纯过程/中间信用不足：BiCAA 去掉结果奖励掉 6.3 点、BEACON 去掉轨迹级优势在 ALFWorld 塌缩到 23.4；IGPO 是唯一声称 IG-only 可与 GRPO 匹敌的例外（仍保留答案轮结果奖励）。VPR 给出理论稀释：步信号信号量 Θ(T) 增长而结果信号 Θ(T·p^T)→0，并证明弱 oracle 有害。",
  "approach_refs":["search-agent-structured-credit","step-token-process-credit"],
  "sources": s("SUPPORTS",["bicaa","beacon","vpr"])+s("QUALIFIES",["igpo"])},
 {"name":"grpo-is-contrastive-loss-and-group-size-2-suffices",
  "statement":"GRPO 的目标本质是对比损失：对二元奖励，组标准化优势化简为 A⁺=√((1−p)/p)、A⁻=−√(p/(1−p))（与 GRPO-theory 自适应权重一致），目标坍缩为正负平均 token 似然的符号差分，权重 √Var(q) 强调不确定 prompt——与 DPO 同属一个对比形式族。由此 G=2 即可（量化优势 {+1,−1,0}；2-GRPO 以 12.5% rollout 保持 16-GRPO 97.6% 性能），与 AVSPO 的最优组大小 [6,8] 及 PG-foundations 的'有效梯度秩≈2'存在开放分歧。",
  "approach_refs":["outcome-group-relative-credit"],
  "sources": s("SUPPORTS",["twogrpo","grpo_theory","gsd"])+s("CHALLENGES",["avspo"])+s("QUALIFIES",["pgfound"])},
 {"name":"counterfactual-causal-attribution-is-fine-grained-credit-frontier",
  "statement":"反事实/因果归因正成为细粒度信用分配的前沿：φ-Shapley 用反事实 Shapley 值重新分配奖励并证明最优策略保持、方差下降（O(1) 直接传播 vs O(T) TD）；CCA/Mesnard 以后见统计量条件化基线把技能与运气分离；TACO 用工具前后结果差分消除工具增益混杂；BiPACE 用行动反事实基线估计 Q(s,a)−V(s)；IGPO 用信息增益刻画检索边际贡献。它们共同挑战纯时序邻近性（GAE/TD）信用先验。",
  "approach_refs":["causal-counterfactual-credit","search-agent-structured-credit"],
  "sources": s("SUPPORTS",["phishap","cca","taco","bipace","igpo"])+s("QUALIFIES",["gae","sae"])},
 {"name":"multi-turn-credit-needs-turn-segment-decomposition-hierarchy-may-be-emergent",
  "statement":"多轮/长程设定中，把结果或轮次优势广播到整条轨迹/整轮会稀释早期轮次信用；轮次级/段级分解（GTPO/TCPO 轮次优势、G2PO 状态组图步信用、HiPER 分层优势估计、HGPO 历史上下文分组、SWEET-RL 直接轮次优势学习）在长而嘈杂的轨迹上增益最大；但 HICRA 表明推理层级可由纯结果 RL 涌现，且更优做法是对规划 token 重加权而非显式构造层级。'层级应被施加还是涌现'以及'组内分组还是评论家'仍是对立设计选择。",
  "approach_refs":["multi-turn-hierarchical-credit"],
  "sources": s("SUPPORTS",["gtpo","tcpo","g2po","hiper","hgpo","sweetrl","hicra"])},
 {"name":"std-normalization-has-calibration-cost-under-stochastic-rewards",
  "statement":"组标准差归一化在随机/不可验证结果下引入策略依赖偏差：Uncalibrated 证明其系统性高估过度自信预测的优势（对过度自信形成正反馈；ECE 0.239/0.292 vs 无 std 的 ≤0.04），GRPO-without-std 近似无偏；但 GDPO 发现去掉 std 对信用多样性帮助甚微且可能破坏格式收敛（BFCL 0% 格式），Dr.GRPO/DeepSeek-V3.2 则直接移除——'方差控制的代价是否值得'在结果级路线内部存在直接冲突。",
  "approach_refs":["outcome-group-relative-credit","unbiased-mc-outcome-credit"],
  "sources": s("SUPPORTS",["uncal","gdpo","drgrpo"])+s("CHALLENGES",["avspo"])},
]
for i, f_ in enumerate(findings):
    with open(f"{OUT}/finding_{i:02d}.json","w") as fh:
        json.dump(f_, fh, ensure_ascii=False, indent=2)
print("findings written:", len(findings))
