import json, os

RUN = "run_20df93b9-3125-46d5-a16b-2132f496f325"
BASE = f"/data/WSH/liter-search/workspace/scratch/{RUN}/inputs"
OUT = f"{BASE}/landscape"

# load paper_ref -> first key_locator from each analysis draft
loc = {}
for d in ("cluster_a","cluster_b","cluster_c","cluster_d","cluster_e","cluster_f"):
    for fn in os.listdir(f"{BASE}/{d}"):
        if not fn.endswith(".json"): continue
        try:
            x = json.load(open(f"{BASE}/{d}/{fn}"))
        except Exception:
            continue
        if x.get("key_locators"):
            loc[x["paper_ref"]] = x["key_locators"][0]
# also add my own personally-read papers' locators
mine = {
 "paper_1525edde-4a59-4084-851d-889b75ccda74": {"kind":"section","value":"From Reasoning to Agentic"},
 "paper_91954622-2eaa-4354-9aa3-069254cb37f0": {"kind":"section","value":"Advantage Function Estimation"},
 "paper_5cb55f65-328d-444d-a2db-3f165df28194": {"kind":"section","value":"The Optimal Baseline"},
 "paper_17f69fe1-7d0b-428b-85f8-c4e6aa2c2540": {"kind":"section","value":"Grpo With Verifiable Rewards As An Adaptive Weighted Contrastive Loss"},
 "paper_872c5742-607e-4e1d-9441-7d40efc28f89": {"kind":"section","value":"Dapo"},
 "paper_219fd664-f74b-4fe3-8d12-9d635ed0fbb0": {"kind":"section","value":"VAPO: Addressing the Challenges in Long-CoT RL"},
 "paper_fda3bb91-9915-4551-86c8-129d30b76570": {"kind":"section","value":"Analysis on Reinforcement Learning"},
 "paper_b6662fed-3512-4ab6-96f9-0b1827d945a8": {"kind":"section","value":"What the Division Optimizes"},
}
loc.update(mine)

def src(aid, rel, paper_refs):
    return [{"paper_ref": paper_refs[aid], "relation": rel, "locator": loc.get(paper_refs[aid])} for aid in paper_refs]

# ---- paper refs ----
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

# ---- ApproachFamilies ----
families = [
 {"name":"outcome-group-relative-credit",
  "core_idea":"结果级组相对信用：在同组响应间减去组均值基线、并（GRPO/DAPO/GSPO 变体）除以组标准差，把单个结果级优势广播到整条响应的所有 token。组内标准化在二元奖励下是方差稳定变换（arcsine），会改变隐式目标并引入题目难度偏差；全对/全错同质组导致优势坍缩。代表方法在基线选择、标准化的保留/移除、同质组处理与最小组规模上分歧显著。",
  "representative_paper_refs":[P["dapo"],P["gspo"],P["gpg"],P["drpo"],P["gdpo"],P["avspo"],P["bvblend"],P["uncal"],P["pgfound"],P["grpol"],P["twogrpo"],P["grpo_theory"]]},
 {"name":"unbiased-mc-outcome-credit",
  "core_idea":"无偏 MC 结果信用：去掉组标准差除法、仅保留组均值基线（与 RLOO 等价的缩放），把响应级优势还原为精确 PPO/REINFORCE 目标，并以常数生成预算作长度分母。牺牲方差稳定的极端难度加权，换取无长度偏差、无难度偏差的原始正确率上升。",
  "representative_paper_refs":[P["drgrpo"],P["gsd"]]},
 {"name":"value-based-credit",
  "core_idea":"基于价值/评论家的信用：用学习价值函数构造 GAE/λ-return（或分段/层次优势），在长序列与多轮上恢复 token/步级信用。成败关键在于价值初始化（离策略 MC 预训练）、λ 解耦（critic≈1.0, policy≈0.95）、分段边界自举以减少价值误差累积；普通训练中的 critic 可能退化为组均值基线。",
  "representative_paper_refs":[P["vcppo"],P["vapo"],P["hista"],P["sae"]]},
 {"name":"step-token-process-credit",
  "core_idea":"步级/词级过程信用：PRM（监督/无监督/滚动式可验证）或免 PRM 的步信号（LLM 裁判、反事实路径对比、续解可解性、工具执行派生 recall），经 min-form 或求和聚合为步/token 优势。聚合形式（min vs sum）、步分数与结果的一致性、以及 PRM 监督信号本身，都是决定信用质量与奖励黑客倾向的变量。",
  "representative_paper_refs":[P["pure"],P["capo"],P["crm"],P["uprm"],P["procthink"],P["ibpo"],P["vpr"],P["finestep"]]},
 {"name":"tree-mcts-credit",
  "core_idea":"树级/MCTS 信用：沿搜索树的节点/分支回传信用（全局+局部优势、MC 叶子值或学习/启发式 q 值、外部工具验证），既能注入在线策略梯度目标（GRPO/DAPO/PPO 式），也能生成离线 SFT/偏好语料。树搜索既是信用信号的生成器也是困难/多样轨迹的发现器；分支选择（熵、边界分数、相似度剪枝）与信用规则是可分离的设计。",
  "representative_paper_refs":[P["restmcts"],P["treerl"],P["deepsearch"],P["mctsdpo"],P["treeps"],P["groundedprm"]]},
 {"name":"search-agent-structured-credit",
  "core_idea":"搜索智能体结构化信用：把信用分配到检索/工具/枢轴/里程碑动作——信号来源多元（信息增益、结果差分/反事实、成功概率模型、LLM 裁判过程奖励、行为簇对等基线、里程碑锚定）；普通规律是中间/过程信用需锚定到终端结果信号，纯过程信用在搜索设定中不足。",
  "representative_paper_refs":[P["slate"],P["pica"],P["bicaa"],P["igpo"],P["taco"],P["bipace"],P["beacon"],P["praise"]]},
 {"name":"multi-turn-hierarchical-credit",
  "core_idea":"多轮/多智能体/分层信用：把长程轨迹分解为轮次/段/组/子目标层级——轮次级优势（GTPO/TCPO/SWEET-RL）、组内组相对信用（GiGPO）、状态组图步信用（G2PO）、历史上下文分层分组（HGPO）、显式 Plan-Execute 分层优势估计（HiPER/ArCHer）或对涌现层级 token 的重加权（HICRA）。解决把结果/轮次优势广播到全程导致的早期轮次信用稀释。",
  "representative_paper_refs":[P["archer"],P["gigpo"],P["sweetrl"],P["gtpo"],P["tcpo"],P["g2po"],P["hgpo"],P["hiper"],P["hicra"]]},
 {"name":"causal-counterfactual-credit",
  "core_idea":"因果/反事实/信息论信用：以后见统计量条件化基线把技能与运气分离（CCA/Mesnard）、用反事实 Shapley 值重新分配奖励并保持最优策略（φ-Shapley）、直接回归优势（DAE）、或以记忆/上下文编辑为可信用动作（MemAct）。共同挑战纯时序邻近性（GAE/TD）信用先验，提供因果稀疏或长延迟奖励下的替代归因。",
  "representative_paper_refs":[P["cca"],P["dae"],P["phishap"],P["memact"]]},
 {"name":"formal-foundations",
  "core_idea":"信用分配的形式基础：策略梯度基线方差理论（REINFORCE/GPOMDP 的最优常数基线→平均奖励）、GAE 的 γ/λ 偏方差分解，以及从推理 RL 到智能体 RL 的信用分配统一分类法（两阶段范式）。",
  "representative_paper_refs":[P["reinforce"],P["gae"],P["survey"]]},
]

for i, fam in enumerate(families):
    with open(f"{OUT}/family_{i:02d}_{fam['name']}.json","w") as f:
        json.dump(fam, f, ensure_ascii=False, indent=2)

print("families written:", len(families))
