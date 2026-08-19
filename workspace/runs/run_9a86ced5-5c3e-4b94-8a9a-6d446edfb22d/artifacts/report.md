# Agent Search RL 的信用分配：技术路线、机制差异与证据边界

## 一、问题与基础范式

### 多步搜索轨迹中的信用分配挑战

搜索增强的 LLM agent 在强化学习中被训练为多轮交互器：模型生成文本推理、发出搜索查询、接收检索结果、再推理，直至给出答案。一条轨迹由若干"轮"（turn）组成，每轮包含一个搜索动作（query）与一段检索观察（observation），而奖励通常只在轨迹终点以答案正确性（Exact Match、F1）的形式出现。信用分配的核心问题是：如何把这个稀疏的最终奖励归因到轨迹中的各个搜索动作与推理步骤，使策略梯度知道"哪一步检索真正推动了答案"。

这与单轮 RLHF 有本质区别。单轮 RLHF 的轨迹短、奖励密集、且通常有学习的价值函数做 token 级 GAE 估计；而搜索 agent 轨迹长（多轮、每轮含长检索段落）、奖励稀疏（仅终端）、且检索内容并非策略生成——后者引出一个所有后续工作都必须处理的基础范式问题。本综述将该领域的研究组织为 10 条技术路线，它们共享同一个起点，却在"如何获取更细粒度的步骤信用"上走向截然不同的机制设计。

### 检索结果掩码与广播优势：outcome-only 基线

所有搜索 agent RL 方法都建立在一个共识基础范式之上：检索结果非策略生成，故在策略梯度中应被掩码、不计梯度，只对文本推理与搜索查询 token 计梯度。[ReSearch](https://arxiv.org/abs/2503.19470)[1] 确立了这一范式——在 GRPO loss 中对检索内容 token 设掩码指示 $I(y_t)=0$，使外部信息不获得信用。[Search-R1](https://arxiv.org/abs/2503.09516)[2] 与 [R1-Searcher](https://arxiv.org/abs/2503.05592)[3] 沿用此范式：Search-R1 用 `<search>query</search>` 触发检索、`<information>...</information>` 注入结果，采用纯 outcome 奖励 $r=EM(a_pred,a_gold)$，以组内平均奖励为 baseline 将轨迹级 advantage 广播到该轨迹所有生成 token；R1-Searcher 则用两阶段奖励（检索奖励 + F1 答案奖励）做课程化塑造，但同样对检索文档掩码。

这一基础范式有三层含义：(1) outcome-only 不显式分解步骤信用，依赖组内多 rollout 的相对比较提供学习信号；(2) 检索结果掩码的粒度本身可被精细化——后续工作从"整段检索内容全掩码"（ReSearch）发展到"区分外部检索文档与模型生成的证据"（[R-Search](https://arxiv.org/abs/2506.04185)[4]，后者不掩码模型生成证据以鼓励知识利用），再到"用 provenance 乘性调制 token 梯度而非全掩码"（[STAMP](https://arxiv.org/abs/2607.11172)[5]）；(3) 它是所有 10 条路线的改进基线与锚点——任何显式步骤信用方法的增益都必须在此基线之上证明。

### GRPO 隐式提供步骤信用：一个被忽视的基线性质

理解 outcome-only 为何是强基线，关键在于 [GRPO-is-PRM](https://arxiv.org/abs/2509.21154)[6] 揭示的一个性质：GRPO 的前缀共享树 $B(G)$ 已隐式提供步骤级信用。该工作定义过程集 $B(G)$ 为共享相同前缀的轨迹集合，每个过程步骤的隐式奖励 $R^(λ)$ 等于该过程集中轨迹结局奖励的均值；并指出该隐式 PRM 仅在轨迹共享初始子轨迹时非平凡（否则退化为轨迹级）。实证显示真实条件下丰富的重叠前缀结构频繁出现，说明 GRPO 确实"秘密地"是非平凡 PRM。

这一洞察重新定义了整个领域的核心问题：outcome-only 并非"无步骤信号"，而是"隐式的步骤信号"。因此各路线的核心问题不再是"是否需要步骤信用"，而是"显式步骤信用的增益是否真正来自更细粒度的信用，还是来自奖励塑造/效率正则等工程改进，且能否超过隐式基线"。这一张力贯穿后文 10 条路线的机制取舍与实证证据。该工作进一步提出 $λ$-GRPO 显式利用前缀树结构做步骤级信用分配，在 Qwen-1.5B 上五个推理 benchmark 平均 0.5576 优于 GRPO 的 0.4837，但在 Llama-1B 上改进较小且部分 benchmark 不稳定——反映显式步骤信用的增益与模型容量相关，这一观察在后文 Protocols 统一控制对比中被反复印证。

## 二、显式步骤信用的路线分化

10 条路线按"如何获取更细粒度信用"的内在逻辑、依机制亲缘分组而非平铺。每组点明其信用粒度、可计算性成本与相对 outcome-only 基线的机制差异。

### 结构化比较信用：树、图与前缀状态

结构化比较路线利用 rollout 的拓扑结构（树、图、前缀状态）构造步骤级反事实基线，无需外部评估器，仅用 outcome 奖励即可导出步骤信用。其信用粒度为步骤级，可计算性成本低（复用 rollout 结构），但信号保守、天花板受限。

[Tree-GRPO](https://arxiv.org/abs/2509.21240)[7] 把 rollout 组织为树：节点为完整 agent 交互步骤，前缀共享使固定预算下 rollout 数量增加。树结构天然产生步骤级过程监督——分叉点子分支共享前缀 $H_<t$ 但后缀发散，回报差异归因于后缀决策。其两层组相对优势为 intra-tree（同父兄弟分支）+ inter-tree（跨树）加性组合 $A^_tree=A^_Intra+A^_Inter$。理论证明（Prop 3.1）intra-tree 组相对优化在二元奖励下等价于步骤级 DPO。实证显示 Tree-GRPO 在多跳 QA（Qwen2.5-3B，预算≈4）平均 36.8 vs GRPO 31.8（+16%），但呈现"稳定但天花板低"模式——所有设定 >40 EM 但从不超 45；消融显示 intra-tree 单独崩溃、inter-tree 单独 33.8、两者组合 36.8，证实跨分支比较是相对信号，"既不强惩罚额外轮次也不单独激励每步"，中间行为无主导偏向。

[GiGPO](https://arxiv.org/abs/2505.10978)[8] 用 group-in-group 两层优势：episode 级宏观优势 $A^E$（Eq. 3）+ 步骤级微观优势 $A^S$（Eq. 7），加性组合 $A=A^E+ω A^S$（Eq. 8，$ω=1$）。其锚状态分组机制是关键：因 N 条 rollout 共享初始状态会在中间状态碰撞，通过 hashmap 离线查找把同状态 (动作,折扣回报) 对聚类为步骤级组，免费构造步骤级反事实基线。GiGPO 是 critic-free、低内存的——锚状态分组 0.01s/迭代 + 步骤优势算术 0.53s，合计 <0.002% 迭代时间。在 search-augmented QA 上 3B 42.1%、7B 47.2% 平均 EM，且搜索行为更高效（少搜索高召回），子组优势被 Protocols 证实为可靠的过程信用。

[TreePS-RAG](https://arxiv.org/abs/2601.06922)[9] 把 agentic RAG 推理建模为 rollout 树，每步骤 $(r_i,a_i,o_i)$ 为节点，用 Monte Carlo 估计 $V(n_i)=(1)/(|L(n_i)|)Σ_j∈ L(n_i) R_j$ 在后代叶 outcome 上估计步骤效用。其过程优势 $A(n_i)=(1/√|L(n_i)|)·[2V(n_i)-V(root)-V(p(n_i))]$ 用全局锚 $V(root)$ + 局部锚 $V(p(n_i))$，$(1/√|L(n_i)|)·$ 正则化小子树高方差，仅用 outcome 奖励无需中间标注。在 Qwen2.5-7B 上 7 项 QA benchmark 全优，HotpotQA 0.507 vs GiGPO 0.416（+9.1 EM），优势在多跳与小模型上最大。

[GraphGPO](https://arxiv.org/abs/2605.26684)[10] 把一组 rollout 合并为有向图（相同状态合并），用最小代价到目标距离 $d(s)=min(c(s,a)+d(s'))$ 定义图基步骤奖励 $R^G=r_succ·ω^(d(s')+c(s,a))$，per-state 步骤组归一化优势是 GiGPO group-in-group 的图上推广。其特色是信用跨轨迹传播：失败轨迹中通向目标的好动作获正信用。在 ALFWorld 1.5B 上平均 92.71%（较 GRPO +14.85%）。

[GDCR](https://arxiv.org/abs/2605.29697)[11] 训练时为每个 query-answer 对合成实体-关系图，用图距离贡献分 $c_q(v)=k^-d_q(v,v^*)$（$d_q$ 为到答案节点最短路径，$k=2$ 衰减）定义两阶段步骤奖励：thought 阶段对新引用实体求和 $r^cite=Σ c_q(v)$，observation 阶段对新检索实体求和 $r^obs=Σ c_q(v)$，仅计新增避免重复计分。其 SAPO 算法把步骤奖励转化为步骤优势，在深度研究 benchmark 上与 ARPO 用相同 rollout 预算做受控对比。

这五者的共同机制是"用结构比较替代外部评估器"：Tree-GRPO/GiGPO 用前缀共享、TreePS-RAG 用 rollout 树 Monte Carlo、GraphGPO 用聚合状态图、GDCR 用任务图距离。它们的信用粒度都在步骤级，可计算性成本最低（复用 rollout），但 Tree-GRPO 的"天花板低"与 GiGPO 的"少搜索高召回"分化提示：结构比较提供保守稳定信号，其上限受限于 rollout 多样性与结构对任务的契合度。

### 过程奖励建模：PRM、MCTS、Judge 与 Critic 引导

过程奖励建模（PRM）路线引入外部评估器（训练的奖励模型、MCTS、LLM-as-judge、critic）提供步骤信号，区别于从轨迹本身导出信用的结构化比较路线。其信用粒度为步骤/状态级，可计算性成本中等（需训练或调用评估器），信号质量直接依赖评估器可靠性——这是该路线的根本权衡。

[AgentRM](https://arxiv.org/abs/2502.18407)[12] 系统对比三路过程奖励建模：显式（MCTS Monte Carlo Q 值估计 + value head）、隐式（outcome 模型对数似然比导出优势）、LLM-as-judge（免训练）。显式建模用 MCTS 启发算法（UCB Selection、动作 token 合并 Expansion、n 轨迹 Simulation 均值、值 Backpropagation），带 value head 语言模型以 MSE 损失训练，访问数 <λ 过滤保证估计质量。该工作的价值在于为 PRM 路线选择提供实证框架——三路对比揭示了显式建模的估计质量与计算开销、隐式建模的免训练优势、以及 LLM-as-judge的免训练但偏差风险之间的取舍。

[VPR](https://arxiv.org/abs/2605.10325)[13] 把密集可验证 oracle 转为 RL 密集回合级监督 $r_t^VPR=V(s_t,a_t)$，三种实例化（search/constraint/posterior verification）。其回合级 GRPO 优势 $A_i,t=(r_i,t^VPR-μ_t)/(σ_t+δ)$，$γ=0$ 无跨回合 bootstrap。该工作提供两条关键理论：Prop 3 形式化长 horizon 信用分配优势——乘性成功机制下 VPR 梯度 $Θ(T)$ 线性增长 vs outcome-reward 梯度 $Θ(T·p^T)$ 指数衰减；Prop 2 给出不完美 verifier 偏差线性界 $‖g^-g^*‖≤ G·ε̄$，即收益取决于 verifier 可靠性。实证印证：扫雷 SR 10.39 vs OR 3.91，密集后验 verifier 在 outcome 近零处起决定作用；但 oracle 质量消融显示弱 oracle 有害（N=100 使训练比 Base 更差），与 Prop 2 一致。

[CAPO](https://arxiv.org/abs/2604.18401)[14] 用动作边界状态价值估计：critic 在完整动作最后 token $V_φ(s^(t)_M_t)$ 评估状态，GAE 沿动作步时间线 $A^_t^Act=Σ(γλ)^lδ_t+l$，优势分配给整个动作单元而非 token。其动作感知策略比 $w_t^Act=exp(μ+(1/√L_t)·Σ(z_i-μ))$，$α=1/2$ 批均值中心化，$(1/√L_t)$ 归一化使比率方差与动作长度无关。在 Qwen3-4B 上 9 项全优，HotpotQA 64.12 vs GiGPO +5.98，且训练成本与 PPO 相当（189.54 vs 195.37 s/iter）。

[CW-GRPO](https://arxiv.org/abs/2604.14267)[15] 用合取门控贡献信号 $p=u· v$：检索效用与推理正确性皆真才算贡献，二元瓶颈把每轮当作离散门。其 LLM judge rubric 校准达 95% 人类专家一致率，非对称处理成功/失败轨迹（成功 softmax 强调关键轮、失败均匀权重）。在 Qwen3-8B 上总体 31.38 较 Search-R1-GRPO 相对 +5.0%，低容量模型增益更显著（1.7B +6.3%）。

这四者的共同机制是"引入外部评估器提供步骤信号"。它们的信用粒度从状态级（VPR/CAPO）到轮次级（CW-GRPO）不等，核心权衡是评估器可靠性：VPR 的 Prop 2 明确把收益上界绑定到 verifier 偏差，AgentRM 的三路对比显示 LLM-as-judge 免训练但有偏差风险，CAPO 用动作边界 critic 但需训练价值函数。该路线的增益依赖 verifier 可靠性——当 verifier 弱（VPR N=100）时甚至有害。

### 信息势与奖励塑造：从 gold 监督到无 verifier 设定

信息势（potential-based reward shaping, PBRS）路线用势函数的轮次差作为步骤奖励，形式上不改变最优策略（policy invariance），但提供密集监督缓解稀疏性。其信用粒度为轮次级，可计算性成本中等（需估计势函数），核心副作用是"奖励获取信息本身"会诱发过度搜索。

[TIPS](https://arxiv.org/abs/2603.22293)[16] 定义答案势 $Φ(S)=logΣ p_teacher(A|S)$，teacher 为当前策略的冻结滞后快照，度量当前对话状态产生任一正确答案的对数概率。回合级信息奖励 $Δ_k=α[Φ(S_k)-Φ(S_k-1)]$ 是该轮检索使 teacher 答案置信度的对数增量，正为有效、负为误导。该工作证明 $Δ_k$ 是 segment-level PBRS 项，在原始 outcome 奖励下不改变最优策略，并给出信息论解释——$Δ_k$ 是回合 $k$ 证据与答案正确性的 scaled pointwise mutual information。在 Qwen2.5-7B 上平均 EM 41.71 优于 PPO 37.28、GRPO 28.54，且稳定性优于 PPO 晚期漂移与 GRPO 崩塌。

[IGPO](https://arxiv.org/abs/2510.14967)[17] 定义信息增益回合奖励 $r_i,t=π_θ(a|q,o_i,≤ t)-π_θ(a|q,o_i,≤ t-1)$，即当前轮使策略对 ground-truth 答案概率的边际提升，对 reward 应用 stop-gradient。该工作识别 advantage collapse 现象——当所有 rollout 全成功或全失败时归一化组相对优势塌缩为零，信息增益奖励在 teacher forcing 下始终有效（即使无 rollout 答对），提供密集监督。在 Qwen2.5-7B-Instruct 上平均 F1 58.7 优于 DeepResearcher 53.9 与 GiGPO 47.2。但 IGPO 也是过度搜索的典型：Protocols 实证显示其平均搜索轮数 3.0 近乎 GiGPO 1.67 的两倍，且冗余检索高——当最终答案错误或结果奖励接近零时，信息增益奖励主导整个轨迹更新方向，推动模型向过度搜索偏移。

[PiCA](https://arxiv.org/abs/2605.09287)[18] 把 PBRS 引入搜索 agent：势函数 $Φ(s_t)=log f(t)$，步骤奖励 $r_t=Φ(s_t)-Φ(s_t-1)=log(1+g(t))$，$γ=1$ 时等价于相对成功增益的对数。相对成功增益 $g(t)=(f(t)-f(t-1))/f(t-1)$ 归一化成功概率增量，$g>0$ 为有效进展、$g<0$ 为引入错误。该工作训练独立奖励模型估计 $f(t)$，并对推导出 golden 子查询/子答案的 pivot 步用 $L_gold$ 强制正进展。在 3B 上平均 EM 0.396 优于 Search-R1 0.325、TIPS 0.336。

[SIOP](https://arxiv.org/abs/2605.04984)[19] 把信息势 shaping 从 gold-answer 监督推广到无 verifier 设定。其自诱导 outcome 势用 NLI 双向蕴含把自采答案聚类为语义 outcome 模式，无需任务特定 gold verifier；可靠性感知目标分布 $q_θ(c|q)$ 用证据支持温度校正簇频率区分可靠与不可靠答案簇。回合过程奖励为势差 $r_t,proc=q_θ(c|q)·[logp~_θ(c|τ_≤ t)-logp~_θ(c|τ_≤ t-1)]$，多参考代理保证望远镜性（Prop 1：累积 $Σ r_t,proc$ 路径无关）。在 8B 上 SIOP 0.388 匹配 gold GRPO 0.388，证实无 verifier 设定可逼近 gold 监督。其信用分配消融关键：用 GRPO 广播替代回合级优势 EM 0.360→0.351，损失集中于多跳，证实增益来自逐回合信用而非仅密集奖励。

这四者的共同机制是"用势函数轮次差做密集监督"。TIPS/PiCA 依赖 gold answer 或训练的奖励模型估计势函数，IGPO 用策略自身概率免外部依赖，SIOP 用 NLI 聚类推广到无 verifier。它们的信用粒度都在轮次级，核心副作用由 IGPO 暴露——奖励"获取信息"本身鼓励冗余检索，催生后文过度搜索缓解路线。SIOP 的消融（广播 vs 逐回合）直接回应中心张力：增益确实部分来自更细粒度信用，而非仅密集奖励。

### 反事实与溯源：因果归因的理论基础与估计瓶颈

反事实路线直接回答"此步骤的因果贡献"——通过"若移除/替换此步骤，结果如何变化"的推理或来源追踪（provenance）分配信用。其因果归因最强，但依赖反事实估计质量且计算开销大，是可扩展性与估计可靠性最弱的路线。

[Counterfactual-Shapley](https://arxiv.org/abs/2607.16999)[20] 提供公理化基础：反事实 Shapley $φ$-values 用模拟器重放保持外生噪声 $U$，信用 $=Y-Y^z$ 度量动作因果贡献，满足五公理 D1 Admissibility、D2 Power、D3 Normality、D4 Effect scaling、D5 Efficiency。该工作还做技能-运气分离 $B^π(s,x,s')=V(s')-E[V(S')]$。系统比较四类信用分配方法（时序/记忆/事后/反事实），仅 $φ$-values 满足全部五属性——TD/Options/UVFA/Horde 违反 D1/D3/D5，HCA/H-DICE/CCA 部分满足。这为反事实路线提供了理论锚点，但完整 Shapley 值计算的组合爆炸使其难以直接工程化。

[ICA](https://arxiv.org/abs/2602.10863)[21] 是工程化近似：原子证据单元 $e$ + 反事实贡献 $Δ_e=P^(R=1|I_e=1)-P^(R=1|I_e=0)$ 的信用定义，轮次信用 $r_t=avg\,Δ_e$ over evidence at turn $t$。fetch 轮引入时间衰减 $r~_t=r_t·Ω^(T_n-t-1)$ 建模长周期信息利用递减。其反事实概率由 LLM-judge 估计，事后批量分配。二元证据开关的局限是忽略步骤间交互。

STAMP[5] 用 provenance 乘性调制 token 梯度：支持文档归因到最早暴露步骤 $step(d)=min\{t : d∈ A_t\}$，credit 只给首次发现动作，$credit_t=min(C,E_t+U_t)$ 有界。总信用上界 $B(τ)=(n_e+n_u)·δ$ 只依赖证据图大小而非轨迹长度。符号保持乘性优势调制 $M_c(A)=A(1+sign(A)c)$，$λ_i,m=1+sign(A_i)·credit_t∈[1-C,1+C]$，保证每 token 梯度重缩放但永不符号翻转。该工作的正交性证明关键：STAMP 在 GRPO/E-GRPO/C-GRPO 三种奖励设计上均加性增益（+2.6/+1.2/+2.4），证明信用分配与奖励设计解耦——这直接支持"信用粒度"与"奖励设计"可分离消融的中心张力论点。

[TACO](https://arxiv.org/abs/2606.30251)[22] 用差分答案探针（differential answer-probe）：DAPR 奖励 $Δ=r_out(a_2)-r_out(a_1)$ 为工具前后探针答案正确性差，消除工具前基线。抗探针 hacking 设计——两探针读同一 Think1，预写答案同时抬高 $a_1/a_2$ 在 $Δ$ 中抵消，只有工具分支把错误答案变正确才获正 $Δ$。OGAR 双通道用 $Δ$ 作门把最终答案优势路由到正确 token，遵循"每段只由其控制的 outcome 评分"原则。

这四者的共同机制是"用反事实或溯源做因果归因"。Shapley 提供公理化基础但计算不可扩展，ICA/STAMP/TACO 是工程化近似。它们的共同局限由反事实估计质量决定：ICA 的 LLM-judge 偏差直接污染信用，TACO 的简化探针忽略步骤间交互，STAMP 的 provenance 追踪需额外归因逻辑。反事实方法在因果归因上最强，但在可扩展性与估计可靠性上最弱——这一瓶颈构成后文开放问题之一。

### 轮次奖励设计：在粒度与可计算性间平衡

轮次级路线在轮次（turn）粒度设计奖励或分解优势，将结果奖励与轮次奖励分离处理。其信用粒度为轮次级——比步骤级粗、比轨迹级细，在粒度与可计算性间取得平衡，且揭示一个对任何多信号信用分配都有方法论意义的设计原则。

[MT-GRPO](https://arxiv.org/abs/2505.11821)[23] 揭示一个普遍设计缺陷：已有方法将轮次奖励与结果奖励先求和再轨迹归一化（$R_i=R_i^O+R_i^T$），丢失每轮贡献信息——强结果奖励淹没轮次信号。其轮次级优势分解 $A_i,t=TurnAdv(R_i^O,R_i^T)$ 让结果与轮次优势分别组归一化，两轮公式 $A_i,1=A_i^T+λ A_i^O$、$A_i,2=A_i^O$。核心是"先归一化再组合"原则：分别组归一化后再组合，保留每轮独立贡献。此原则对任何多信号信用分配（过程+结果、效率+正确性）都有方法论意义，且解释了为何简单加和多奖励（如 R-Search 的 $r^α+r^e+r^f$ 等权）可能非最优。

[TCPO](https://arxiv.org/abs/2608.01667)[24] 用三参考点（three-reference）做轮次级相对信用：回顾（前序最佳 $m$）、事后（未来最佳 $u$）、反事实（同历史替代）三参考互补。回顾信用 $c_ret$ 三项——改进 $Δ=[r-m]_+$、保持 $I_keep$（成功后维持最佳）、回归惩罚（成功后退步）——显式处理成功后维持/退步。事后估计 $c_hin$ 用留一未来最佳基线处理回顾信用为零的轮。预算反事实优化只对高 surprisal（信用不确定代理）的轮采样替代，计算效率优先。

[TRACE](https://arxiv.org/abs/2607.13988)[25] 用冻结参考模型 $π_ref$ 作探针估计前缀对 gold answer 的对数似然，不优化、不随策略更新漂移。对数比状态值 $V(S_k)=log(d_0/d_k)$ 度量相对初始答案似然差距的闭合比例，解决原始对数似然增益在不同接近度下不可比的问题。TD 信用 $δ_k=log(d_k/d_k+1)$（差距减半时 $δ=log 2$），K 步折扣 $c^(K)$ 处理延迟信用。回合奖励 = TD 信用 + 终端连接的 outcome 优势，$A^=α_outA^out+α_turnr^turn$，outcome 仍是最终仲裁者。在 4 个长 horizon benchmark 上 4B 平均 34.0 优于 GRPO 29.5、GiGRPO 26.5，明确针对长 horizon（最多 60 轮）。

[TRCA](https://arxiv.org/abs/2608.16156)[26] 用转移级 rubric 信用：从动作诱导转移 $ξ=(s,a,s')$ 直接导出步骤监督，无需学习评估器或成功锚点，解决早期 RL 冷启动（85.6% 组无成功轨迹）。三 rubric 维度——Evidence（信息获取，正）、Execution（有效执行，正）、Invalidity（无效倒退，负）——二元判定确定性计算。Foundational $r^F=Σ q$（局部转移质量）+ Breakthrough $r^B=Φ_i,t-Φ_i,t-1$（累积覆盖指示 $C_i,t,j$，只奖励首次覆盖增量），显式抑制冗余；组合 $r^TRCA=(1-λ)r^F+λ r^B$（$λ=0.8$）。步骤级优势 $A^S$ 在相似决策上下文组内归一化 + $A^E$（无成功轨迹归零），$A^TRCA=A^E+A^S$，仅广播到 `<action>` token。在 ALFWorld 1.5B 上 92.0% vs GiGPO 86.7（+5.3），且样本效率高（3.84K 轨迹超 GRPO 6.40K）。

这四者的共同机制是"在轮次粒度做信用分配"。MT-GRPO 的"先归一化再组合"原则、TCPO 的三参考点、TRACE 的对数比 TD、TRCA 的转移 rubric 各异，但都在轮次级平衡粒度与可计算性。MT-GRPO 揭示的设计缺陷尤其重要——它说明多信号信用分配的失效常非来自信用粒度不足，而来自信号组合方式（先求和再归一化）的错误，这一洞察把"信用设计"与"信号组合"区分为两个独立问题。

### 前缀增益与前缀感知：前向截断的反事实

前缀路线利用前缀状态生成前缀回答，用相邻前缀的边际增益或前缀奖励模型估计步骤信用。其反事实信号是前向截断（"若在此停止并回答结果如何"）而非移除式反事实（"若移除此步骤结果如何"），区别于 ICA/Shapley。

[PRAISE](https://arxiv.org/abs/2604.03675)[27] 用前缀 rollout 复用：一次线性 rollout 生成 $T+1$ 个样本（原轨迹 + $T$ 个前缀回答），无额外推理成本。边际增益过程奖励 $r_t^proc=α(v_t-v_t-1)$ 为相邻前缀回答评分差，token 级奖励分配 $ρ_k$ 在搜索段末尾赋过程奖励、答案段赋结果奖励。前缀回答评分 $v_t=R(y~_t,y)$ 提供"若在此步停止并回答"的反事实信号。PRAISE 的边际增益是轻量反事实——它用前缀回答的评分差近似步骤贡献，计算开销仅为一次额外评分。

[PAIR](https://arxiv.org/abs/2605.17877)[28] 诊断前缀污染：hidden-state 探针在前序步骤含错误时 AUROC 显著下降，编码信念一致性而非接地正确性。该工作区分信念一致性与接地正确性——预训练目标优化与前缀连贯而非客观正确，故 naive 探针奖励错误延续、惩罚修复步骤。其 attention 特征结构捕获信息路由（是否关注任务相关 token）而非累积内容，污染下保持接地正确性对齐。两阶段架构：Stage1 hidden-state 信念一致性（冻结）+ Stage2 attention 修正头，干净下保留 hidden-state 优势、污染下 attention 修正。这一诊断对前缀路线有普遍意义：任何用前缀状态估计信用的方法都可能受前缀污染——错误的前序步骤会污染后续前缀的信用估计。

[EviSD](https://arxiv.org/abs/2608.01359)[29] 用证据条件自蒸馏：实例级支持证据（search 动作）+ golden answer（answer 动作）作特权信息，teacher 在动作对齐上下文 $x~=P(a,c^priv)‖x$ 重打分，特权按动作类型路由。teacher-student log-ratio $δ=sg[logπ(y|x~)-logπ(y|x)]$ 经 $tanh(τδ)$ 有界映射，$Δ A^priv=λ|A|·tanh(τδ)· m^act$，硬界 $|Δ A^priv|≤λ|A|$，$λ<1$ 保符号（只调幅度不翻方向）。动作 span 局部化 $m^act=1$ 仅 `<search>/<answer>` content token，仅 6.7%-15.1% response token 被调制。在 Qwen2.5-7B 上平均 EM 50.8 优于 SDAR 49.0、GiGPO 47.2，且搜索效率更高（1.87 vs 2.16 searches/trajectory）。消融显示动作 span mask 最关键（去之 -7.1），证据质量敏感性低（2 relevant 干扰文档仅 -0.6）。

这三者的共同机制是"用前缀回答的反事实信号估计步骤信用"。PRAISE 用边际增益、PAIR 用前缀感知内部奖励模型、EviSD 用自蒸馏。它们的反事实是前向截断而非移除式，计算开销低于 ICA/Shapley，但受前缀污染影响（PAIR 的诊断）。EviSD 的动作 span 局部化是一个值得注意的粒度选择——它把信用调制限制在动作 token，保留推理/检索段落 token 的未调制信用，这与 STAMP 的 provenance 调制形成对照。

### 过度搜索缓解：过程奖励副作用的对症治疗

过度搜索缓解路线针对一个由信息势路线（IGPO）暴露的根本副作用：奖励"获取信息"或"检索步骤"天然鼓励更多检索，但冗余检索不改善结果且增加成本。这类方法在轨迹级调节检索量，区别于步骤级信用分配，但回应"过程奖励可能鼓励冗余搜索"的根本问题。

[SAAS](https://arxiv.org/abs/2605.29796)[30] 用自感知强化学习建模搜索边界：在演化策略下对比搜索禁用/启用 rollout，分类 NoSearch/NeedSearch/Undetermined，边界随策略改进动态变化。边界感知奖励：NoSearch 零容忍 $-α N_i$，NeedSearch 仅惩罚超 $N_min$ 的冗余搜索 $-αmax(0,N_i-N_min)$，搜索奖励仅答案正确时激活。$N_min$ 估计为正确轨迹中最小搜索次数，量化"多少搜索算冗余"。阶段式优化顺序课程先推理后搜索正则化，防止过度抑制搜索的 reward hacking。

[R1-Searcher++](https://arxiv.org/abs/2505.17005)[31] 用组奖励 $R_group$：基于正确响应中检索调用次数标准差 $σ$ 与最小调用数 $t_min$，鼓励减少检索依赖、提升推理效率。CEM hacking 防护——答案 ≤10 词才计正确，防止长答案覆盖 ground truth 的虚假高 CEM。其内部/外部知识自适应让 LLM 学会何时用参数知识何时检索。

这两者的共同机制是"在轨迹级调节检索量"。它们不是在步骤级分配信用，而是在过程奖励上叠加搜索边界/组统计的抑制——这是对症治疗而非解决根因。Protocols 实证显示 IGPO 平均搜索轮数 3.0 近乎 GiGPO 1.67 的两倍且冗余高，验证了过度搜索是过程奖励的副作用，也解释了为何需要这类缓解方法。但能否设计"只奖励有信息增益的检索"的过程奖励——即区分"带来新信息的搜索"与"冗余搜索"——仍是开放问题。

### 回顾式 Critic：用特权信息做事后归因

回顾式 critic 路线用冻结的 critique LLM 输入完整轨迹与 gold answer做事后归因，利用前向决策时不可得的特权信息。其信用粒度为轮次级，可计算性成本中等（需 critique 调用），特色是把"事后可得的全局信息"转化为步骤信用。

[CriticSearch](https://arxiv.org/abs/2511.12159)[32] 的 Retrospective Critic：冻结 critique LLM 输入 (问题, 完整轨迹, gold answer)，经思考后对每个搜索动作输出 Good/Bad。回合级优势归一化 $A^a_i,t=r^a_i,t/(Σ r^a_i,u+ε)$ 避免全 Bad 时的数值问题。混合优势 $A^=α A^a+(1-α)A^τ$ 保留全局任务信号同时注入密集的回合级信用。在 3B 上平均 EM 34.3 优于 Search-R1-instruct 23.9、StepSearch 29.6。

[ABSeeker](https://arxiv.org/abs/2608.05102)[33] 用 Answer-Backtracked Clue Recovery：从 (query, verified answer) 用主动 ReAct 循环回溯恢复中间证据线索集，线索锚定在实际 web 内容、经验证后作参考点。Clue-Anchored Step Scoring rubric：发现/验证正确线索 +0.8、排除错误候选 +0.4、错误驳回正确线索 -0.8、提交正确答案 +1.0、提交错误答案 -1.0，clip[0,2]。步骤奖励直接作策略优化信号，保留成功与失败轨迹——失败轨迹中的有用步骤仍获正奖励。其奖励分布实证量化了 outcome-only 的信用错配：~10% 失败轨迹步骤奖励 >1.0（发现有用线索）、~4% 成功轨迹步骤奖励 <1.0（含错误）。在 4B 上全 benchmark 最优，BrowseComp 55.3，仅 4B 即在 xbench-2505 与 GAIA-text 上超过所有报告的 30B agent。

这两者的共同机制是"用特权信息做事后归因"。CriticSearch 用 critique LLM 的 Good/Bad 判断，ABSeeker 用答案回溯的线索恢复。它们的信用粒度都在轮次级，特色是利用事后全局信息——但这也引入对 critique/回溯质量的依赖，与 PRM 路线的 verifier 可靠性权衡相通。ABSeeker 的奖励分布实证特别有力：它直接量化了 outcome-only 在 ~10% 失败轨迹中错配（有用步骤被错误惩罚）与 ~4% 成功轨迹中错配（含错误步骤被错误奖励），为显式步骤信用的必要性提供了具体证据。

### 双向、多奖励与规划器中心：融合多视角信用

双向/多奖励/规划器中心路线融合前向与后向信号、或解耦规划与执行信用、或用多维度奖励分离不同信用。其信用粒度从步级到规划级不等，特色是用多视角组合提升信号判别力。

[BiCAA](https://arxiv.org/abs/2608.01321)[34] 融合双向信号：前向可解性增益 $g_i,t=f_i,t-f_i,t-1$，$f=(1)/(N)Σlogπ(a|q,o_≤ t)$ 为该轮检索使 ground-truth 答案对数似然的边际变化；后向 hindsight success criticality $h_i,t=exp((1)/(N_t)Σlogπ(o_i,t|q,o_<t,a))$ 为以 ground-truth 答案为条件的动作几何均值似然，归一化得 $ω_i,t$。非对称加权融合：$g≥ 0$ 时 $r=ω· g$（关键正进展放大）、$g<0$ 时 $r=ω^-1· g$（关键步减罚、冗余步重罚），抑制冗余搜索。统一优势估计：过程奖励与 outcome 分别组归一化，outcome 不折扣、过程奖励几何折扣，$A_i,t=r^^O+αΣγ^kr^_i,k$。其步级分析实证双向信号判别力：$g>0\,\&\,ω>1$ 步 useful 78.4%，$g<0\,\&\,ω<1$ 步 useful 仅 24.3%。在 Qwen2.5-7B 上平均 F1 52.1 优于 HCAPO 48.3、IGPO 45.7；消融显示三组件（FSG/HSC/outcome）均必要，$α=0.25$ 最优（$α=0$ 纯 outcome 45.4，$α=1$ 过程奖励过重 44.8）。

R-Search[4] 用多奖励设计：答案 $r^α$（F1）、证据 $r^e$、格式 $r^f$，分离不同维度信用。跨家族冻结模型证据评估 $r^e=F1(α_cf,α_gold)$，$α_cf$ 由不同家族冻结模型 $π_cf$ 生成，缓解策略偏差。细粒度掩码：检索文档（observation）掩码，模型生成证据（original_evidence）不掩码，鼓励知识利用。总奖励 $r_φ=r^α+r^e+r^f$ 的多奖励组合——但如 MT-GRPO 所揭示，这种等权加和可能非最优，因为强答案奖励会淹没证据/格式信号。

[DecomposeR](https://arxiv.org/abs/2605.30824)[35] 用规划器-回答器角色解耦：$π_P$ 生成类型化 DAG 计划 $G$，$π_A$ 执行计划并回答，分离规划与执行信用。两阶段规划：$G_0$ 参数化猜测 → $G_1$ 检索现实修正，显式建模"计划-现实"差距。规划器奖励三组分：rubric 覆盖率 $C_rub$（余弦相似）、搜索质量 $Q_search$（覆盖+区分度 $D_search=1-sbar_pair$）、图表达力 $E_graph$。解耦顺序 RL：$J_P$ 与 $J_A$ 独立优化，解决角色纠缠、稀疏性、表达力不足。DAG 计划结构（search/aggregate/answer 类型化节点）比线性轨迹或树更丰富。

[CalibAdv](https://arxiv.org/abs/2604.18235)[36] 诊断多跳搜索 agent GRPO 训练不稳定两根因：粗粒度优势致 43.97% 正确中间步骤被错误惩罚 + 正负优势不平衡致崩溃（高 PPL>50 占 7.37%）。Soft Advantage Penalization：silver 文档代理 $D^silver=∪_正确 rolloutD_r$，步骤正确性 $c_s=|D_s∩ D^silver|/|D_s|$，校准 $A~_s=A_s·(1-c_s)$（$A_s<0$ 下调、$A_s≥ 0$ 不变）。Advantage Rebalance：组内 $r_g=|A_g^-|/A_g^+$，重平衡 $A~_g^+=λ r_g A_g^+$。在 Qwen2.5-7B 上平均 F1 56.70 优于 Search-R1 49.15（+11.80%）、Tree-GRPO 52.47、GiGPO 47.79，三模型均无崩溃。其 43.97% 错误惩罚统计直接量化了 outcome-only 的信用错配，与 ABSeeker 的 ~10%/~4% 分布互为印证。

这四者的共同机制是"用多视角组合或解耦提升信用判别力"。BiCAA 融合前向+后向，R-Search 用多奖励+跨家族评估，DecomposeR 解耦规划+执行，CalibAdv 校准错误惩罚。它们的信用粒度从步级（BiCAA/CalibAdv）到规划级（DecomposeR）不等，但都试图超越单一视角的局限。CalibAdv 与 ABSeeker 的错配量化共同构成 outcome-only 弱点的实证基础——43.97% 正确步骤被错误惩罚、~10% 失败轨迹有用步骤被忽略，这些数字为"显式步骤信用有必要性"提供了具体证据，但尚未证明其净增益超过 GRPO 隐式信用。

## 三、实证证据：以 Protocols 统一控制对比为主轴

区分单篇证据与多篇一致证据是理解本领域的关键。多数方法的数值来自各自单篇实验（模型、benchmark、检索语料、步数预算各异），直接横向比较易被实验条件差异误导。[Protocols](https://arxiv.org/abs/2605.27881)[37] 提供了罕见的统一控制对比——四算法（Search-R1/GiGPO/IGPO/Tree-GRPO）×三模型×两格式，同语料、同检索器、同训练协议——其结论因此比单篇数值更可信，构成本节主轴。

### 语料完整性比奖励设计更决定性能

Protocols 实证发现 Wiki-18 语料缺失 295,331 支撑文档，导致 3,321/9,000 训练实例无法检索金证据，模型靠参数记忆"猜对"产生噪声梯度。各方法的噪声组数量为：Search-R1 866、GiGPO 890、IGPO 698、Tree-GRPO 859。补全语料后方法排名才显现——Search-R1 从 Wiki-fixed 第一降到 Wiki-18 第三。这意味着信用分配方法的对比必须在干净语料上进行，否则被语料噪声掩盖：不完整语料让"明显可分的方法收敛到近乎相同性能"。

这一发现的方法论意义重大：许多单篇论文报告的"方法 A 优于方法 B"可能在噪声语料上不成立，或被语料完整性差异主导。它也解释了为何本综述对单篇 benchmark 数值保持谨慎——除非在 Protocols 这样的统一控制下，否则数值差异可能反映语料而非信用设计。

### 训练后查询召回率反降：信用分配未必改善搜索能力

Protocols 过程评估显示 4 种方法中 3 种训练后查询召回率反而下降：Search-R1 -4.50、Tree-GRPO -2.79、IGPO -0.53，仅 GiGPO 提升 +10。这质疑"信用分配方法是否真正改善了搜索能力"——模型可能学会用更多轮次补偿低质量查询（IGPO），或学会探索多样方向而非单步高质量检索（Search-R1 低重叠）。信用分配塑造的搜索行为分化明显：IGPO 过度搜索冗余高、GiGPO 少搜索高召回、Search-R1 多样探索低重叠、Tree-GRPO 居中。

这一发现区分了"信用设计"与"搜索能力"两个维度：一个方法可能在 EM 上提升却降低了查询质量，靠轮次补偿而非更聪明的检索。GiGPO 是唯一召回率提升的方法，且其搜索轮数最少（1.67）——子组优势既提升信用粒度又改善搜索效率，这与 Tree-GRPO 的"天花板低"形成对照。

### 信息增益致过度搜索：过程奖励的根本副作用

Protocols 实证显示 IGPO 平均搜索轮数 3.0 近乎 GiGPO 1.67 的两倍，且冗余检索高。当最终答案错误或结果奖励接近零时，信息增益奖励主导整个轨迹的更新方向，推动模型向过度搜索偏移。这揭示了过程奖励的根本副作用——奖励"获取信息"本身会鼓励冗余检索，催生 SAAS、R1-Searcher++ 等过度搜索缓解方法。

这是多篇一致证据：IGPO 单篇报告高 F1，但 Protocols 统一控制下暴露其过度搜索代价。它说明信息势路线的增益部分来自"搜索更多"而非"搜索更聪明"，区分这两者需要过程评估（召回率、重叠率、轮数）而非仅终端 EM。

### outcome-only 仍是强基线

在 Protocols 统一控制对比中，最简单的 outcome-based 方法（Search-R1）在 5 个设定中 3 个取得最高平均 EM。结合"GRPO is Secretly a PRM"的理论揭示——GRPO 前缀共享树 $B(G)$ 已隐式提供步骤级信用——outcome-only 并非无步骤信号，而是隐式的。这挑战了步骤级信用分配方法的必要性：显式步骤信用的增益需在隐式步骤信用基础上证明。

这是本领域最核心的多篇一致证据：理论（GRPO-is-PRM）+ 实证（Protocols outcome-only 强基线）共同指向同一结论。但需注意边界——outcome-only 强基线是在 Protocols 的多跳 QA 设定（≤4-5 searches）下成立，长 horizon 场景（TRACE 的 60 轮、ABSeeker 的 200 步）可能不同。

### 长周期场景暴露 outcome 不足

[RL-Long-Horizon](https://arxiv.org/abs/2510.24126)[38] 在法律搜索用分段奖励带（正确+引用 [1.0,2.0]、"我不知道" [0.0,1.0]、错误但部分文档 [-1.0,0.0]+0.1/正确文档、格式错误 [-2.0,-1.0]），在轨迹级用部分信用缓解稀疏性。ICA 对 fetch 轮引入时间衰减 $r~_t=r_t·Ω^(T_n-t-1)$ 建模信息利用递减。DecomposeR 用 DAG 计划节点信用替代线性轨迹步骤信用。但 Protocols 实证发现现有多跳 benchmark 复杂度不足以区分高预算长周期方法——4-turn 训练比 32-turn 训练高约 5%，且搜索预算超过训练预算无收益。长周期训练不稳定（多方法在后期崩溃），数据多样性主要利稳定性而非最终性能。这意味着长周期信用分配方法的评估缺乏合适量尺。

## 四、五个开放问题与证据边界

### 开放问题一：过程奖励与过度搜索的根本张力

奖励"获取信息"（IGPO 信息增益）或"检索步骤"（PRAISE 前缀增益）天然鼓励更多检索，但冗余检索不改善结果且增加成本。SAAS/R1-Searcher++ 用搜索边界/组统计缓解，但这是在过程奖励上叠加抑制而非解决根因。开放问题：能否设计"只奖励有信息增益的检索"的过程奖励——即区分"带来新信息的搜索"与"冗余搜索"？这需要可靠的步骤级信息价值估计，而现有方法（logprob 信息增益、judge 反事实）在结果奖励接近零时要么失效要么引入偏差。证据状态：Protocols 证实 IGPO 过度搜索（多篇一致），但"只奖励有信息增益的检索"的设计尚未实现（未解决）。

### 开放问题二：跨模型/跨场景迁移性未验证

Protocols 实证显示 IGPO 在 Qwen3-8B（49.12 EM）与 Qwen2.5-7B-Base（29.70 EM）间方差巨大——基座模型 ICL 弱致 logprob 信息增益启发式失效。off-policy 敏感性也因模型而异（Qwen3-8B 敏感、Qwen2.5-7B-Instruct 稳定）。多数信用分配方法仅在单一模型/场景验证，迁移到不同基座模型、不同搜索场景（法律/视觉/科学）时是否保持增益未知。开放问题：信用分配方法是否存在与模型能力/场景结构的强耦合？如何设计模型无关的信用信号？证据状态：Protocols 提供跨模型证据（多篇一致显示方差），但模型无关设计尚未实现。

### 开放问题三：长周期量尺与稳定训练

Protocols 实证发现现有多跳 benchmark（HotpotQA/2Wiki/MuSiQue）复杂度不足以区分高预算方法——4-turn 训练比 32-turn 训练高约 5%，且搜索预算超过训练预算无收益。长周期训练不稳定（多方法在后期崩溃），数据多样性主要利稳定性而非最终性能。开放问题：需要更具挑战性的长周期 benchmark 来评估信用分配方法在深度搜索（>8 轮）中的差异；长周期训练不稳定的根因（off-policy 漂移？信用信号衰减？）与稳定化方法尚不明确。证据状态：Protocols 证实 benchmark 不足（多篇一致），但根因与稳定化未解决。

### 开放问题四：反事实估计的可靠性

ICA 用 LLM-judge 估计 $P^(R=1|I_e=1)/P^(R=1|I_e=0)$，Shapley 需完整 Shapley 值计算，TACO 用差分探针——所有反事实估计都依赖外部评估器（judge/logprob/探针），评估器偏差直接污染信用。且二元证据开关（ICA）或简化探针忽略步骤间交互。开放问题：如何在不依赖有偏外部评估器的情况下估计步骤反事实贡献？自蒸馏（EviSD）或跨家族评估（R-Search）是否提供更可靠的反事实信号？反事实信用的可扩展性（计算开销随证据/步骤数增长）也未解决。证据状态：Shapley 公理性（单篇理论）、ICA/STAMP/TACO 工程近似（单篇），无多篇一致的可靠性证据。

### 开放问题五：显式 vs 隐式步骤信用的净增益

"GRPO is Secretly a PRM"揭示 GRPO 前缀共享树 $B(G)$ 已隐式提供步骤级信用，而 Protocols 实证显示 outcome-only 在多数设定中仍是强基线。现有步骤级方法（IGPO/PRAISE/ICA/MT-GRPO 等）的增益是否真正来自更细粒度信用，还是来自其他工程改进（如效率正则、奖励塑造）？需要消融实验分离"信用粒度"与"奖励设计"的贡献。证据状态：STAMP 的正交性证明（信用分配与奖励设计解耦，单篇）、SIOP 的广播 vs 逐回合消融（增益部分来自逐回合信用，单篇）、CalibAdv/ABSeeker 的错配量化（outcome-only 有弱点，单篇）——这些单篇证据各自支持净增益存在，但尚无在统一控制下分离"信用粒度"与"奖励设计"的多篇一致消融。

## 五、中心判断：显式步骤信用的净增益需在隐式基线上证明

回到贯穿全文的张力：outcome-only 并非无步骤信号，而是隐式的——GRPO 前缀共享树 $B(G)$ 已提供步骤级信用。这一洞察把 10 条路线的核心问题从"是否需要步骤信用"重构为"显式步骤信用的增益是否真正来自更细粒度信用，还是来自奖励塑造/效率正则等工程改进，且能否超过隐式基线"。

各路线的机制取舍在此张力下变得可理解：结构化比较路线（Tree-GRPO/GiGPO）提供保守稳定信号但天花板低——Tree-GRPO 全设定 >40 EM 但从不超 45，跨分支比较是相对信号，中间行为无主导偏向；过程奖励路线（VPR/CAPO）依赖 verifier/critic 可靠性——VPR 的 Prop 2 把收益上界绑定到 verifier 偏差，弱 oracle 甚至有害；信息势路线（IGPO/SIOP）缓解稀疏性但诱发过度搜索——IGPO 3.0 轮近乎 GiGPO 1.67 轮两倍，奖励"获取信息"本身鼓励冗余检索；反事实路线（Shapley/ICA）因果归因最强但估计偏差大——所有反事实估计依赖外部评估器，偏差直接污染信用；轮次奖励路线（TRCA/MT-GRPO）在粒度与可计算性间平衡——MT-GRPO 揭示"先归一化再组合"原则，说明失效常来自信号组合而非信用粒度。

实证证据指向几个可复述的判断：(1) 语料完整性比奖励设计更决定性能，方法对比必须在干净语料上（Protocols，多篇一致）；(2) outcome-only 在多跳 QA 设定下仍是强基线，5 设定中 3 次最高 EM（Protocols，多篇一致）；(3) 显式步骤信用确有局部必要性——CalibAdv 的 43.97% 正确步骤被错误惩罚、ABSeeker 的 ~10% 失败轨迹有用步骤被忽略量化了 outcome-only 的信用错配（单篇，但机制清晰）；(4) 但净增益是否超过隐式基线尚未被清晰证明——STAMP 的正交性与 SIOP 的消融各自支持，但缺统一控制下的分离消融。

因此，读者读后应能回答的核心问题是：显式步骤级信用分配是否值得其复杂度成本？基于现有证据，答案是"在特定条件下值得，但净增益尚未被清晰证明"。具体而言：当 verifier 可靠（VPR 强 oracle）、horizon 长（TRACE 60 轮）、模型容量足够（GiGPO 在 7B 上子组优势可靠）、且语料干净（Protocols Wiki-fixed）时，显式步骤信用有明确增益；但当 verifier 弱、horizon 短、模型容量小、语料不完整时，outcome-only 的隐式步骤信用已是强基线，显式方法的增益可能被工程改进而非信用粒度主导。不同路线的适用条件取决于 verifier 可靠性、horizon 长度、模型能力与场景结构——这正是未来研究需在统一控制下分离"信用粒度"与"奖励设计"贡献的方向。

<!-- END_CHUNK_8 -->

## References

1. Mingyang Chen, Linzhuang Sun, Tianpeng Li, Haoze Sun, Yijie Zhou, Chenzheng Zhu, Haofen Wang, Jeff Z. Pan, Wen Zhang, Huajun Chen, Fan Yang, Zenan Zhou, Weipeng Chen “ReSearch: Learning to Reason with Search for LLMs via Reinforcement Learning.” 2025 arXiv 2503.19470; https://arxiv.org/abs/2503.19470
2. Bowen Jin, Hansi Zeng, Zhenrui Yue, Jinsung Yoon, Sercan Ö. Arık, Dong Wang, Hamed Zamani, Jiawei Han “Search-R1: Training LLMs to Reason and Leverage Search Engines with Reinforcement Learning.” 2025 arXiv 2503.09516; https://arxiv.org/abs/2503.09516
3. Huatong Song, Jinhao Jiang, Yingqian Min, Jie Chen, Zhipeng Chen, Wayne Xin Zhao, Lei Fang, Ji-Rong Wen “R1-Searcher: Incentivizing the Search Capability in LLMs via Reinforcement Learning.” 2025 arXiv 2503.05592; https://arxiv.org/abs/2503.05592
4. Qingfei Zhao, Ruobing Wang, Dingling Xu, Daren Zha, Limin Liu “R-Search: Empowering LLM Reasoning with Search via Multi-Reward Reinforcement Learning.” 2025 arXiv 2506.04185; https://arxiv.org/abs/2506.04185
5. Ke Xu, Han Xu, Xinran Chen, Yuqian Wang, Zhixuan Li, Xiaojian Liu, Changwo Wu, Jianqiang Xia, Yuchen Li “STAMP: Provenance-Guided Credit Assignment for Deep Search Agents.” 2026 arXiv 2607.11172; https://arxiv.org/abs/2607.11172
6. Michael Sullivan “GRPO is Secretly a Process Reward Model.” 2025 arXiv 2509.21154; https://arxiv.org/abs/2509.21154
7. “Tree Search for LLM Agent Reinforcement Learning.” 2025 https://arxiv.org/abs/2509.21240
8. “Group-in-Group Policy Optimization for LLM Agent Training.” 2025 https://arxiv.org/abs/2505.10978
9. “TreePS-RAG: Tree-based Process Supervision for Reinforcement Learning in Agentic RAG.” 2026 https://arxiv.org/abs/2601.06922
10. Xin Cheng, Shuo He, Lang Feng, HaiYang Xu, Ming Yan, Lei Feng, Bo An “Beyond Trajectory-Level Attribution: Graph-Based Credit Assignment for Agentic Reinforcement Learning.” 2026 arXiv 2605.26684; https://arxiv.org/abs/2605.26684
11. Yuchen Liu, Yingjie Feng, Lixiong Qin, Jiasi Chen, Jianing Yu, Sheng Gao, Sheng Yang, Weiran Xu “Beyond Trajectory Rewards: Step-level Credit Assignment for Agentic Search via Graph Modeling.” 2026 arXiv 2605.29697; https://arxiv.org/abs/2605.29697
12. Yu Xia, Jingru Fan, Weize Chen, Siyu Yan, Xin Cong, Zhong Zhang, Yaxi Lu, Yankai Lin, Zhiyuan Liu, Maosong Sun “AgentRM: Enhancing Agent Generalization with Reward Modeling.” 2025 arXiv 2502.18407; https://arxiv.org/abs/2502.18407
13. “Verifiable Process Rewards for Agentic Reasoning.” 2026 https://arxiv.org/abs/2605.10325
14. “CAPO: Critic-Guided Action-Aligned Policy Optimization for Advancing LLM Agent Capabilities.” 2026 https://arxiv.org/abs/2604.18401
15. Junzhe Wang, Zhiheng Xi, Yajie Yang, Hao Luo, Shihan Dou, Tao Gui, Qi Zhang “Enhancing LLM-based Search Agents via Contribution Weighted Group Relative Policy Optimization.” 2026 arXiv 2604.14267; https://arxiv.org/abs/2604.14267
16. Yutao Xie, Nathaniel Thomas, Nicklas Hansen, Yang Fu, Li Erran Li, Xiaolong Wang “TIPS: Turn-Level Information-Potential Reward Shaping for Search-Augmented LLMs.” 2026 arXiv 2603.22293; https://arxiv.org/abs/2603.22293
17. Guoqing Wang, Sunhao Dai, Guangze Ye, Zeyu Gan, Wei Yao, Yong Deng, Xiaofeng Wu, Zhenzhe Ying “Information Gain-based Policy Optimization: A Simple and Effective Approach for Multi-Turn LLM Agents.” 2025 arXiv 2510.14967; https://arxiv.org/abs/2510.14967
18. Dongyi Liu, Yifan Niu, Qinwen Wang, Han Xiao, Jia Li “PiCA: Pivot-Based Credit Assignment for Search Agentic Reinforcement Learning.” 2026 arXiv 2605.09287; https://arxiv.org/abs/2605.09287
19. “Self-Induced Outcome Potential: Turn-Level Credit Assignment for Agents without Verifiers.” 2026 https://arxiv.org/abs/2605.04984
20. Mingxuan Li, Kai-Zhan Lee, Elias Bareinboim “Counterfactual Shapley Credit Assignment.” 2026 arXiv 2607.16999; https://arxiv.org/abs/2607.16999
21. Cong Pang, Xuyu Feng, Yujie Yi, Zixuan Chen, Jiawei Hong, Tiankuo Yao, Nang Yuan, Jiapeng Luo, Lewei Lu, Xin Lou “ICA: Information-Aware Credit Assignment for Visually Grounded Long-Horizon Information-Seeking Agents.” 2026 arXiv 2602.10863; https://arxiv.org/abs/2602.10863
22. Mingkuan Feng, Jinyang Wu, Hao Gu, Fangrui Lv, Ruihan Jin, Chuyuan Zhang, Zhengqi Wen, Jianhua Tao “TACO: Tool-Augmented Credit Optimization for Agentic Tool Use.” 2026 arXiv 2606.30251; https://arxiv.org/abs/2606.30251
23. Siliang Zeng, Quan Wei, William Brown, Oana Frunza, Yuriy Nevmyvaka, Mingyi Hong “Reinforcing Multi-Turn Reasoning in LLM Agents via Turn-Level Reward Design.” 2025 arXiv 2505.11821; https://arxiv.org/abs/2505.11821
24. Sicong Liao, Zhi Chen, Yaohua Tang “TCPO: Turn-Level Credit Policy Optimization.” 2026 arXiv 2608.01667; https://arxiv.org/abs/2608.01667
25. Leitian Tao, Baolin Peng, Wenlin Yao, Tao Ge, Hao Cheng, Mike Hang Wang, Jianfeng Gao, Sharon Li “TRACE: Turn-level Reward Assignment via Credit Estimation for Long-Horizon Agents.” 2026 arXiv 2607.13988; https://arxiv.org/abs/2607.13988
26. “TRCA: Transition-wise Rubric Credit Assignment for Long-horizon LLM Agents.” 2026 https://arxiv.org/abs/2608.16156
27. Erhan Zhang, Yiqun Chen, Zechun Niu, Wei Yang, Xiaochi Wei, Yan Gao, Yi Wu, Yao Hu, Jiaxin Mao “PRAISE: Prefix-Based Rollout Reuse in Agentic Search Training.” 2026 arXiv 2604.03675; https://arxiv.org/abs/2604.03675
28. Wonjoong Kim, Yeonjun In, Sangwu Park, Dongha Lee, Chanyoung Park “PAIR: Prefix-Aware Internal Reward Model for Multi-Turn Agent Optimization.” 2026 arXiv 2605.17877; https://arxiv.org/abs/2605.17877
29. “EviSD: Evidence-Conditioned Self-Distillation for Search-Augmented Agents.” 2026 https://arxiv.org/abs/2608.01359
30. Yunbo Tang, Chengyi Yang, Shiyu Liu, Zhishang Xiang, Zerui Chen, Qinggang Zhang, Jinsong Su “SAAS: Self-Aware Reinforcement Learning for Over-Search Mitigation in Agentic Search.” 2026 arXiv 2605.29796; https://arxiv.org/abs/2605.29796
31. Huatong Song, Jinhao Jiang, Wenqing Tian, Zhipeng Chen, Yuhuan Wu, Jiahao Zhao, Yingqian Min, Wayne Xin Zhao, Lei Fang, Ji-Rong Wen “R1-Searcher++: Incentivizing the Dynamic Knowledge Acquisition of LLMs via Reinforcement Learning.” 2025 arXiv 2505.17005; https://arxiv.org/abs/2505.17005
32. Yaocheng Zhang, Haohuan Huang, Zijun Song, Yuanheng Zhu, Qichao Zhang, Zijie Zhao, Dongbin Zhao “CriticSearch: Fine-Grained Credit Assignment for Search Agents via a Retrospective Critic.” 2025 arXiv 2511.12159; https://arxiv.org/abs/2511.12159
33. Yijun Lu, Rui Ye, Jiajun Wang, Yuwen Du, Tian Jin, Songhua Liu, Siheng Chen “ABSeeker: Training Long-Horizon Search Agents via Answer-Backtracked Credit Assignment.” 2026 arXiv 2608.05102; https://arxiv.org/abs/2608.05102
34. Yibin Huang, Bin Xu, Hailong Cao, Conghui Zhu “BiCAA: Bidirectional Credit Assignment for Search-Augmented Agent.” 2026 arXiv 2608.01321; https://arxiv.org/abs/2608.01321
35. Mustafa Anis Hussain, Xinle Wu, Yao Lu “Planner-Centric Reinforcement Learning for Deep Research with Structure-Aware Reward.” 2026 arXiv 2605.30824; https://arxiv.org/abs/2605.30824
36. “Negative Advantages Is a Double-Edged Sword: Calibrating advantages in GRPO for Search Agents.” 2026 https://arxiv.org/abs/2604.18235
37. Yibo Zhao, Zichen Ding, Jiayi Wu, Zun Wang, Xiang Li “Retrieval, Reward, and Training Protocols: What Matters in Training Search Agents?.” 2026 arXiv 2605.27881; https://arxiv.org/abs/2605.27881
38. Vivek Kalyan, Martin Andrews “Reinforcement Learning for Long-Horizon Multi-Turn Search Agents.” 2025 arXiv 2510.24126; https://arxiv.org/abs/2510.24126
