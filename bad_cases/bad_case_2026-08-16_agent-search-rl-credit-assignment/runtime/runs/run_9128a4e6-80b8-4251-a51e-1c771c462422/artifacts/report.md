# 信用分配的前沿：2025–2026 Agent Search RL 技术路线综述

## 摘要

LLM 强化学习（RL）训练在 2025–2026 年经历了一次信用分配（credit assignment）的技术转向：从"结果级奖励在轨迹内均匀分配"的默认做法，走向把奖励按中间决策重新归因的细粒度方法族。本报告综述 2025-01 至 2026-08 窗口内 28 篇一手文献，将前沿组织为四条路线：**结果级信用的理论边界**（GRPO 均匀性、隐式 CoT 信用、秩塌缩与多轮偏差）、**显式步级信用**（外部验证器归因、门控聚合、免标注熵信号）、**树级信用**（分支点 TD 与 rollout 树蒙特卡洛）、以及**搜索智能体专用信用**（行为塑形、反事实与信息增益、结构化价值与层级分解）。

核心判断有三。其一，GRPO 只提供 rollout 间的信用：轨迹内 token 的区分完全依赖组相对优势在 Logic Prior 下的隐式性质，该性质在推理先验失效时反转，会强化错误 CoT[1]；多轮场景下组均值基线估计的只是初始状态价值，偏差随步数线性增长[2]。其二，免外部验证器的细粒度信用已经可行——树结构（前缀树 TD、rollout 树 first-visit MC）与反事实/信息增益信号在数学、代码与搜索域均产生一致增益，且不需要 PRM[3][4][5]。其三，在 Best-of-N / 验证器引导选择场景下，PRM 假阳性构成对齐硬天花板[6]；门控（仅在验证器静默时回退步级信号）比直接优化 PRM 聚合分数更安全——后者已被实证为崩溃模式[7]。

两个已实证的崩溃模式贯穿全文：纯过程奖励训练的前缀概率乘性坍缩[8]，与 PRM-as-ORM 直接优化的奖励破解[7]。四个开放问题（OOD 过程信号鲁棒性、反事实信用保真度、粒度选择原则、跨域迁移证据）在正文末尾展开。

## 领域坐标：信用分配在 Agent Search RL 中的位置

信用分配回答的问题是：当一条轨迹只有一个最终奖励（或完全没有奖励）时，谁为哪个决策负责？在 LLM RL 训练中，这决定梯度沿哪个 token 方向更新。在本次纳入的 2025–2026 文献中，GRPO 系是多数方法的默认训练基线：在组内 rollout 上做零和优势归一化，把奖励差异转化为组间相对信用。组相对比较已成为推理 RL 的主流选择，但它对"结果之外"的信用不做任何假设。

本报告使用的坐标系有三个轴：

- **粒度（granularity）**：信用分配给 token、步（step）、段（segment）、树分支（branch）还是决策层级（hierarchy）。粒度越细，理论上越接近"哪一步错了"的真值，但估计方差与工程代价越高。
- **信号源（signal source）**：外部验证器（judge/PRM）、rollout 集合的树结构、反事实与信息增益、价值/批评者（critic）估计、以及策略自身熵等内在信号。信号源决定方法是否需要额外模型、标注或环境仿真。
- **偏差与失效模式（bias & failure）**：每个信号源携带系统偏差（PRM 假阳性、多轮基线偏差、反事实规避等），偏差被优化放大的方式决定方法何时崩溃。

搜索智能体场景放大前两个轴的意义。工具边界处奖励不连续（一次检索可能值 0 或 +1），结果奖励延迟且稀疏；策略先验在训练初始对搜索步的分布严重 OOD，熵驱动的探索容易被噪声淹没[9]。因此本次纳入的搜索智能体方法几乎都显式构造中间信用，而非把结果奖励原样回灌给每一步。

## 理论基础：结果级信用的结构、边界与失败模式

**GRPO 信用的结构。** PG Foundations 定理 3.1 给出结果级 GRPO 的完整信用结构：同一 rollout 内所有 token 的优势完全相等（均匀性），组内优势零和且负相关；可产生有效梯度的 rollout 占比有界，奖励分布方差趋零时梯度信号整体消失——"只有组内哪些 rollout 好"的信息，没有"轨迹内哪些 token 好"的信息[2]。因此 GRPO 的步级信用只能是隐式的：组相对优势在奖励面上不同时区分任意 token。GRPO-is-PRM 进一步证明该隐式结构与轨迹级 PRM 估计等价：共享前缀的 rollout 按均值向各自前缀分配步级奖励[10]。

**隐式信用成立的条件与失效。** RLVR Implicit 的工作证明，在 Logic Prior（正确 CoT 比错误 CoT 更可能导出正确答案，α>β）下，GRPO 优势对 CoT 正确性做符号分离，隐式奖励正确的推理过程；但先验失效时（错误 CoT 碰巧得出正确答案，例如"聪明的错误"或可读性误导），优势会把错误推理标记为"好"并强化它——被归因为 R1-Zero 训练中的 CoT 可读性退化与多语言退化[1]。评估口径必须随之区分：答案 Pass@K 在 K 增大后被 base LLM 追平，但 CoT-Pass@K 在 AIME24/25 上全 K≤1024 保持显著差距——答案级指标掩盖了 RLVR 对推理边界本身的扩展[1]。

**两个结构边界。** 其一，秩塌缩：Nemotron-4B 在 GSM8K 上的实测梯度有效秩约等于 2（R=组内采样数，实测 R∈{2,4,8} 均如此），GRPO 更新每步只沿约两个方向移动，加大组规模带来的边际信息收益递减[2]。其二，多轮偏差：组均值基线估计的是 v(s₀)；在多步奖励场景下，优势混入了已发生与可影响的奖励，偏差 Bias_h（h 为步序号）随步数线性增长——这正是搜索/工具智能体必须绕开结果级基线的原因[2]。

**过程信号自身的偏见。** PRISM 证明过程奖励模型（PRM）的假阳性是"硬天花板"：在 Best-of-N 选择下 lim_{N→∞} P = p/(p+(1−p)α) < 1（N=采样数，P=被选中轨迹最终正确的概率，p=单条轨迹最终正确的概率，α=错误步被判为正确的假阳性率），无论采样多少都无法突破；假阴性只放慢收敛，非对称。pointwise 训练的 PRM（如 Qwen-PRM-7B）系统性高估正确步（TPR 95.36 vs TNR 30.66），把"看起来对"当"对"[6]。该偏见在 OOD 分布下进一步放大[6]。过程信号不是免费的——它自带一个需要在优化前处理的偏差结构。

## 步级信用：显式归因、门控与免标注信号

结果级信用的两个边界（多轮偏差、隐式 CoT 失效）驱动了把信用显式下沉到步/token 的三条子路线。动机来自两侧：PRPO 观察到结果奖励与过程奖励在免批判框架下可以直接对齐[8]；VeriGate 则诊断出两个失败模式——结果奖励退化（组内全 0 奖励时 GRPO 优势全零，Qwen2.5-1.5B 在 DAPO-MATH 上 82.9% 的提示零奖励）与 PRM-as-ORM 过优化[7]。

**外部验证器归因。** SGPO（Dr. GRPO）用步级 judge 模型事后定位错误轨迹中的"第一个实质性错误"，以有效推理段长度占比定义 Reasoning Trajectory Score（RTS），用 sigmoid 把 RTS 映射为负样本的差异化结果奖励；与 PRM 的关键区别是不做前缀价值预测、不引导搜索，只做事后错误定位，在全负样本组中仍提供稳定信用信号。在线训练 R1-Distill-Qwen-7B 九基准平均 62.85→63.72（GRPO）→66.19（SGPO+DeepSeek-V3）[11]。PRPO 补充了过程优势与结果优势的数值对齐：过程优势按 PRM 输出的先验统计（均值 0.5、均匀分布标准差 0.289）标准化，结果优势仅减组均值以避免 std 缩放偏差；Qwen2.5-Math-1.5B MATH pass@1 从 GRPO 61.2% 到 PRPO 64.4%（+3.2）[8]。

**门控、聚合与信号纠偏。** 显式步级信号怎么用、何时用是关键设计点。VeriGate 的门控做法：验证器优势可用时保留（不替代 RLVR），仅当组内奖励全 0（验证器静默）时回退到 PRM 步级分数（future-cumulated 步奖励 + 组内 token 级标准化）。Qwen2.5-7B AIME 6.67→10.00、AMC 42.17→45.78；Qwen2.5-1.5B 上门控版本 AMC 27.71（GRPO 15.10），去门控（纯 PRM 奖励）掉至 7.23[7]。聚合侧，PURE 主张 min-form：测试时 BoN 按最差步选择答案，因此 RL 目标应是最大化 min(r₁..rₙ)；Theorem 1 给出 min-form 的 Q 值误差界为 ε，而 sum-form 随时域放大至 ε/(1−γ)，即 min-form 抑制 PRM 误差传播。Qwen2.5-7B 五基准 Base 38.6 → PURE-PRM 45.6 → PURE-PRM+VR 47.6[12]。信号纠偏侧，PRISM 用策略感知的对比式（Step-Contrastive）训练在既有步级标注上重训 PRM（FPR 69.34→47.13），在 OOD 生成器上增益最大[6]。

**免标注内在信号。** GTPO 不引入任何外部模型，把策略熵重利用为"认知努力"启发式：成功序列中高熵 token 获得熵奖励加成（奖励有价值探索），失败序列中低置信 token 用反熵施加更大惩罚（抑制自信错误）；并证明 token 级均值基线的方差严格不高于序列级基线。Qwen2.5-7B AIME2025 Pass@32 从 DAPO 0.1667 到 GTPO 0.2667（相对 +60%）；32B AIME2024 +16.8%，小模型相对增益更大[13]。熵尖峰同时与逻辑连接词对齐，可作为 PRM 评测的免标注分段点[8]。

**两个崩溃模式。** 纯过程奖励训练坍缩（PRPO Hypothesis 1）：早期负优势对前缀概率乘性累积，单个后期正优势无法补偿，前缀概率随之坍缩[8]。PRM-as-ORM 崩溃（VeriGate）：把 PRM 分数 min/乘积聚合为轨迹奖励直接优化放大 PRM 偏见并诱发奖励破解，1.5B 下 AMC 3.61 vs GRPO 15.10、GSM8K 31.16 vs 71.11[7]。步级信用实证全部在数学推理域；向搜索/工具域的有效性作为开放问题记录（见"开放问题"）。

## 树级信用：分支点价值与 rollout 树

树级路线的核心洞察：GRPO 的组 rollout 天然共享前缀，构成一棵前缀树；树结构本身就是一个免费的细粒度信用结构，无需任何外部验证器。四条代表方法在这棵树上各取一个信用量。

**分支点时间差分。** TEMPO 在前缀树 V 上定义分支感知 TD：δ = V(s_{t+1}) − V(s_t)，δ 仅在分支点（rollout 发散处）非零——TD 信号自然落在高杠杆的决策 token 上，而非分支点之间的陈述性 token 上；且 δ 的构造只依赖分支点两侧的后代回报，不需要价值网络[3]。实验上 Qwen3-1.7B/4B 在 MATH 与 MedQA 上均超过 PPO/GRPO/HEPO 基线（组大小 3–9 全范围超 GRPO 0.5–2 点，小采样预算下更稳健）[3]。

**树内蒙特卡洛。** RTMC 把 rollout 树当作经验回报表：为状态-动作构造签名（state signature），树上 first-visit MC 为每条边给出独立回报估计，配先验平滑（n_prior=2 消融 +2.5pp）；SWE-bench Verified pass@1 从 GRPO 49.0 逐级提升至 52.2[4]。DeepSearch 走 MCTS 路线：熵引导选择最自信的负例采样、深度衰减 q 回溯传播步级价值；1.5B 六基准平均 62.95%（先前最佳 61.70%）[14]。

**生成后剪枝的检索树。** TreePS-RAG 面向 agentic RAG：先按树生成多候选，再剪枝得子序列树，用后代 MC 计算过程优势；四个模型七基准平均 49.0/44.9/48.7/49.0%，一致超越各训练基线（对 GiGPO 的一致超越在 Qwen3 系列上给出）[15]。

树级方法的共性：免外部验证器、步级粒度、与 GRPO 组相对框架兼容（树就是组结构）。代价是树构建/维护与签名工程，以及探索深度不足时树上访问稀疏——树的形状决定信用的质量。

## 搜索智能体信用：行为塑形、反事实与结构化价值

搜索智能体的特殊问题——工具边界、延迟奖励、OOD 步分布——把三族方法带上前沿：行为塑形与阶段课程、反事实与信息增益、价值/批评者与结构化状态。13 篇搜索智能体专用方法（另含 1 篇经典 RL 理论锚点 Counterfactual Shapley）在本节按族展开，评估域（Web 搜索、ALFWorld、WebShop、SWE、RAG）在每处注明。

**搜索行为塑形与阶段课程。** 检索行为需要先被"看见"才能被信用。Search-R1 引入检索 token 掩码：检索段的 token 级梯度由检索奖励驱动而非答案奖励，防止检索行为被结果噪声淹没；附录 F 实证 GRPO 收敛快但会奖励坍缩、PPO 稳定[16]。R1-Searcher 用两阶段结果级课程（Stage-1 只学调用检索、Stage-2 引入答案 F1 奖励），ProRAG 用四阶段过程监督管线（SFT 格式化热身 → MCTS 兄弟对比训练 PRM → 推理精化 → 过程监督 RL）把检索纳入显式监督[17][18]。CriticSearch 则训练一个回顾式 critic 对检索质量事后打分，把稀疏结果奖励转化为检索步的稠密信号[19]。ABSeeker 从最终答案回溯检索链：只有当检索到的信息确实进入答案时，检索步才获得信用[20]。

**反事实与信息增益信用。** 这类方法把"这次检索值多少"定义为反事实问题。IG-Search 定义步级信息增益 IG_t = log(P(黄金答案 | 检索证据)) − log(P(黄金答案 | 随机反事实))，配死区（δ=0.5）、非对称负缩放（λ=0.1，防搜索规避）与软裁剪稳定器；在 NQ/TriviaQA/PopQA/HotpotQA/2Wiki/Musique/Bamboogle 七个 QA 基准上平均 EM 0.430（Qwen2.5-3B），超越最强轨迹级基线 MR-Search 0.414[5]。Counterfactual Shapley 给出公理化版本：φ-值满足因果公理 D1–D4，且奖励重分配保持最优策略等价（Theorem 3.7）——但要求可仿真的环境动力学[21]。ReBel 把"一致性"而非动作作为奖励目标：对齐的信念轨迹（beliefs）获得信用，奖励信念而非动作，缓解长时域延迟[22]。BiCAA 做双向归因：前向可解性增益与后见成功关键性非对称融合（g≥0 时 r=ω·g、g<0 时 r=ω⁻¹·g），有益检索按关键性放大、负向信号按关键性倒数校准惩罚[23]。

**价值/批评者与结构化状态信用。** 多轮 GRPO 基线偏差（见"理论基础"）催生了显式价值估计。TRACE 用冻结参考模型的 log-ratio 值 V(S_k) = log(d₀/d_k)（d_k=−ℓ̄_k+ε，ℓ̄_k 为状态 S_k 前缀上黄金答案的平均对数似然，ε 为小常数）作为步价值，在工具边界做 TD，配 K=3 前瞻，无需批评者或值网络[24]。CARL 用 SMDP option 段级优势拆出 invoke/assimilate/commit 三段，配 transient/persistent 双状态价值，学"何时问"而非"怎么答"[25]。STAMP 面向深度搜索代理：把搜索路径的溯源（provenance）作为结构化状态，信用按溯源链分配[26]。PiCA 用 pivot（支点）把长搜索轨迹分解为可归因的中间决策段[27]。层级分解的最高形式是 HiPER：Plan-Execute 结构把优势显式分解为 switch（是否切换层级）、subgoal（子目标选择）、action（动作）三层；7B 下 ALFWorld 97.4 vs GiGPO 90.8、WebShop SR 83.3 vs 75.2——层级分解的增量在同协议下被量化[28]。

三族的共同设计约束是稳定器：信息增益的死区与软裁剪[5]、检索奖励的掩码[16]、以及冻结参考模型[24]——细粒度信用放大了奖励噪声，稳定器把噪声控制在可学范围。

## 横向比较：信用粒度、信号来源与失效模式

**粒度轴。** 从粗到细：结果级（GRPO 均匀）→ 段级（CARL option 段）→ 步级（SGPO/PRPO/PURE/VeriGate/RTMC/TreePS-RAG）→ token 级（GTPO 熵、PG Foundations 均匀定理的对象）→ 分支级（TEMPO 分支点 δ）→ 层级（HiPER switch/subgoal/action）。粒度不是越细越好：纯过程坍缩[8]与 token 级估计的方差控制[13]表明细粒度信号必须伴随机制上的防护。

**信号源轴。** 五类信号源对应五类代价结构：外部验证器（judge/PRM）质量依赖模型与标注；树结构（TEMPO/RTMC/DeepSearch/TreePS-RAG）免外部模型但依赖 rollout 树的形状与深度；反事实/信息增益（IG-Search/Shapley/BiCAA/ABSeeker）免训练验证器但需要黄金答案或可仿真环境，且需稳定器防规避；价值/批评者（CriticSearch/TRACE/CARL）引入值估计偏差；熵（GTPO）免费但启发式——高熵≠关键[13]。

**失效轴。** 每个信号源有已知的崩溃模式：结果级在零奖励组内静默（退化）[7]；PRM 在 BoN 框架下受 FP 天花板约束[6]；PRM-as-ORM 直接优化崩溃[7]；纯过程训练乘性坍缩[8]；反事实可被策略规避（检索规避）[5]。

**选择指引。** 三步决策：(1) 先过滤硬约束——多轮工具场景必须处理多轮偏差，选价值/段级或层级（TRACE/CARL/HiPER[24][25][28]），而非裸 GRPO；(2) 数学推理（有可验证答案）且可接受训练外部验证器（PRM/judge）→ 结果级+显式步级叠加（SGPO/PRPO/PURE/VeriGate 在数学域均有增益[11][8][12][7]）；代码/工具域的步级实证尚缺失，可先用树级 RTMC[4]；(3) 免训练外部验证器 → 树（TEMPO/RTMC，免训练外部验证器与步级标注，但以结果级可验证奖励为前提；黄金答案不参与步级信用计算）或反事实（IG-Search，需黄金答案但免训练验证器[5]；Shapley 需可仿真环境[21]）。

## 开放问题

1. **OOD 过程信号鲁棒性。** PRISM 的 OOD 生成器实验显示 FP 偏见在分布外放大[6]；而搜索智能体的步分布天然 OOD。PRM 系方法在真实 Agent 域能否维持对齐，尚无直接证据。
2. **反事实信用保真度。** Shapley 公理体系要求可仿真的环境动力学[21]；LLM 场景只能退化为模型自身似然的反事实近似（IG-Search 式）。反事实近似的保真度尚无量化方法。
3. **粒度选择原则。** token/步/段/分支/层级各有方法，但没有任何工作在同协议下系统比较粒度——各方法在各自基准上报告增益，HiPER vs GiGPO 是少见的同协议跨方法对照[28]。粒度-样本效率-方差三者关系未形式化。
4. **跨域迁移证据。** 步级信用实证集中在数学推理（SGPO/PRPO/PURE/VeriGate/GTPO 全为数学基准）；秩塌缩实证仅单任务[2]。向真实 Agent 域的系统性迁移量化缺失。

## 证据范围与核验说明

**窗口与语料。** 检索窗口 2025-01-01 至 2026-08-16；留存语料 28 篇一手文献（arXiv，最早 2025-03-07，最新 2026-08-05），全部为窗口内出版物。前沿反召回通过 DeepXiv 近期扫描与 Web 独立反检索双通道完成；最新留存论文（2026-08-05）在检索当日（2026-08-16）11 天内。

**主源证据门。** 每篇保留论文的机制级声明与关键数字均对照论文原文核验，不基于摘要或检索元数据；无法获取原文的记录如实标记为证据缺口，而非以推测补全。报告引用的关键数字（如 TreePS-RAG 四模型 49.0/44.9/48.7/49.0%、RTMC SWE-bench 49.0→52.2）均已对照论文原文核对，与原文不符的表述已按原文修正。

**评估口径警示。** 答案 Pass@K 与 CoT-Pass@K 不同构：前者在 K 增大后被 base 追平，后者保持差距[1]。横向比较时必须核对指标定义；本报告引用增益时均注明基准与模型规模。

**冲突处理。** 同域同协议下的对照（如 HiPER vs GiGPO[28]、RTMC vs GRPO[4]）按原文数字并陈；跨域方法不强行比较，只作机制级归纳。对"过程信号优于结果信号"的总判断，本报告持条件化立场：显式步级在数学域一致增益，但在搜索域由 CriticSearch/ABSeeker 等提供的是不同性质的证据[19][20]。

## 结论

三条可操作判断：

1. **结果级信用是默认基线，但其两个边界必须被显式处理**：多轮场景的组均值偏差随步数线性增长[2]，需要价值/段级信用接管（TRACE/CARL/HiPER[24][25][28]）；组内零奖励时 GRPO 优势全零，需要门控回退[7]。
2. **免验证器细粒度信用已被多个独立方法验证可行**：树（TEMPO/RTMC/DeepSearch/TreePS-RAG[3][4][14][15]）与反事实（IG-Search[5]）在数学、代码、搜索域各有实证锚点；数学域还可叠加显式步级（SGPO/PRPO/PURE/VeriGate[11][8][12][7]）。
3. **在 Best-of-N / 验证器引导选择场景下 PRM 假阳性构成对齐硬天花板**：OOD 场景优先门控（VeriGate[7]）、min-form 聚合（PURE[12]）或策略感知对比式 PRM 重训（PRISM[6]），而非直接优化 PRM 聚合分数。

决策口诀：**多轮工具→价值/段级或层级；数学可验证答案+可接受验证器→叠加显式步级；免训练验证器→树或反事实。** 2026 下半年的可预期方向：反事实保真度的量化、粒度选择的形式化原则、以及步级信用向真实 Agent 域的迁移实证。

## References

1. Xumeng Wen, Zihan Liu, Shun Zheng, Shengyu Ye, Zhirong Wu, Yang Wang, Zhijian Xu, Xiao Liang, Junjie Li, Ziming Miao, Jiang Bian, Mao Yang “Reinforcement Learning with Verifiable Rewards Implicitly Incentivizes Correct Reasoning in Base LLMs.” 2025 arXiv 2506.14245; https://arxiv.org/abs/2506.14245
2. Amritansh Mishra, Supriyo Chakraborty, Berkcan Kapusuzoglu “On the Policy Gradient Foundations of Group Relative Policy Optimization: Credit Assignment, Gradient Sparsity, and Rank Collapse.” 2026 arXiv 2606.29238; https://arxiv.org/abs/2606.29238
3. Hieu Tran, Zonghai Yao, Hong Yu “Exploiting Tree Structure for Credit Assignment in RL Training of LLMs.” 2025 arXiv 2509.18314; https://arxiv.org/abs/2509.18314
4. Tao Wang, Suhang Zheng, Xiaoxiao Xu “RTMC: Step-Level Credit Assignment via Rollout Trees.” 2026 arXiv 2604.11037; https://arxiv.org/abs/2604.11037
5. Zihan Liang, Yufei Ma, Ben Chen, Zhipeng Qian, Huangyu Dai, Lingtao Mao, Xuxin Zhang, Chenyi Lei, Wenwu Ou “IG-Search: Step-Level Information Gain Rewards for Search-Augmented Reasoning.” 2026 arXiv 2604.15148; https://arxiv.org/abs/2604.15148
6. Aakriti Agrawal, Souradip Chakraborty, Armin Saghafian, Nihal Sharma, Rizal Fathony, Nam H Nguyen, C. Bayan Bruss, Amrit Singh Bedi, Furong Huang “The Hidden Bias of Process Reward Models: PRISM for Rewarding the Right Reasoning.” 2026 arXiv 2606.09078; https://arxiv.org/abs/2606.09078
7. Aakriti Agrawal, Minghui Liu, Furong Huang “VeriGate: Verifier-Gated Step-Level Supervision for GRPO.” 2026 arXiv 2605.30451; https://arxiv.org/abs/2605.30451
8. Ruiyi Ding, Yongxuan Lv, Xianhui Meng, Jiahe Song, Chao Wang, Chen Jiang, Yuan Cheng “PRPO: Aligning Process Reward with Outcome Reward in Policy Optimization.” 2026 arXiv 2601.07182; https://arxiv.org/abs/2601.07182
9. Chenchen Zhang “From Reasoning to Agentic: Credit Assignment in Reinforcement Learning for Large Language Models.” 2026 arXiv 2604.09459; https://arxiv.org/abs/2604.09459
10. Michael Sullivan, Alexander Koller “GRPO is Secretly a Process Reward Model.” 2025 arXiv 2509.21154; https://arxiv.org/abs/2509.21154
11. Peter Chen, Xiaopeng Li, Ziniu Li, Xi Chen, Tianyi Lin “Stepwise Guided Policy Optimization: Coloring your Incorrect Reasoning in GRPO.” 2025 arXiv 2505.11595; https://arxiv.org/abs/2505.11595
12. Jie Cheng, Gang Xiong, Ruixi Qiao, Lijun Li, Chao Guo, Junle Wang, Yisheng Lv, Fei-Yue Wang “Stop Summation: Min-Form Credit Assignment Is All Process Reward Model Needs for Reasoning.” 2025 arXiv 2504.15275; https://arxiv.org/abs/2504.15275
13. Hongze Tan, Zihan Wang, Jianfei Pan, Jinghao Lin, Hao Wang, Yifan Wu, Tao Chen, Zhihang Zheng, Zhihao Tang, Haihua Yang “GTPO and GRPO-S: Token and Sequence-Level Reward Shaping with Policy Entropy.” 2025 arXiv 2508.04349; https://arxiv.org/abs/2508.04349
14. Fang Wu, Weihao Xuan, Heli Qi, Ximing Lu, Aaron Tu, Li Erran Li, Yejin Choi “DeepSearch: Overcome the Bottleneck of Reinforcement Learning with Verifiable Rewards via Monte Carlo Tree Search.” 2025 arXiv 2509.25454; https://arxiv.org/abs/2509.25454
15. Tianhua Zhang, Kun Li, Junan Li, Yunxiang Li, Hongyin Luo, Xixin Wu, James Glass, Helen Meng “TreePS-RAG: Tree-based Process Supervision for Reinforcement Learning in Agentic RAG.” 2026 arXiv 2601.06922; https://arxiv.org/abs/2601.06922
16. Bowen Jin, Hansi Zeng, Zhenrui Yue, Jinsung Yoon, Sercan Arik, Dong Wang, Hamed Zamani, Jiawei Han “Search-R1: Training LLMs to Reason and Leverage Search Engines with Reinforcement Learning.” 2025 arXiv 2503.09516; https://arxiv.org/abs/2503.09516
17. Huatong Song, Jinhao Jiang, Yingqian Min, Jie Chen, Zhipeng Chen, Wayne Xin Zhao, Lei Fang, Ji-Rong Wen “R1-Searcher: Incentivizing the Search Capability in LLMs via Reinforcement Learning.” 2025 arXiv 2503.05592; https://arxiv.org/abs/2503.05592
18. Zhao Wang, Ziliang Zhao, Zhicheng Dou “ProRAG: Process-Supervised Reinforcement Learning for Retrieval-Augmented Generation.” 2026 arXiv 2601.21912; https://arxiv.org/abs/2601.21912
19. Yaocheng Zhang, Haohuan Huang, Zijun Song, Yuanheng Zhu, Qichao Zhang, Zijie Zhao, Dongbin Zhao “CriticSearch: Fine-Grained Credit Assignment for Search Agents via a Retrospective Critic.” 2025 arXiv 2511.12159; https://arxiv.org/abs/2511.12159
20. Yijun Lu, Rui Ye, Jiajun Wang, Yuwen Du, Tian Jin, Songhua Liu, Siheng Chen “ABSeeker: Training Long-Horizon Search Agents via Answer-Backtracked Credit Assignment.” 2026 arXiv 2608.05102; https://arxiv.org/abs/2608.05102
21. Mingxuan Li, Kai-Zhan Lee, Elias Bareinboim “Counterfactual Shapley Credit Assignment.” 2026 arXiv 2607.16999; https://arxiv.org/abs/2607.16999
22. Wenjie Tang, Minne Li, Sijie Huang, Liquan Xiao, Yuan Zhou “Rewarding Beliefs, Not Actions: Consistency-Guided Credit Assignment for Long-Horizon Agents.” 2026 arXiv 2605.20061; https://arxiv.org/abs/2605.20061
23. Yibin Huang, Bin Xu, Hailong Cao, Conghui Zhu “BiCAA: Bidirectional Credit Assignment for Search-Augmented Agent.” 2026 arXiv 2608.01321; https://arxiv.org/abs/2608.01321
24. Leitian Tao, Baolin Peng, Wenlin Yao, Tao Ge, Hao Cheng, Mike Hang Wang, Jianfeng Gao, Sharon Li “TRACE: Turn-level Reward Assignment via Credit Estimation for Long-Horizon Agents.” 2026 arXiv 2607.13988; https://arxiv.org/abs/2607.13988
25. Abhijit Kumar, Zoey Wu, Mohit Suley “Knowing When to Ask: Segment-Level Credit Assignment for LLM Tool Use.” 2026 arXiv 2605.27788; https://arxiv.org/abs/2605.27788
26. Ke Xu, Han Xu, Xinran Chen, Yuqian Wang, Zhixuan Li, Xiaojian Liu, Changwo Wu, Jianqiang Xia, Yuchen Li “STAMP: Provenance-Guided Credit Assignment for Deep Search Agents.” 2026 arXiv 2607.11172; https://arxiv.org/abs/2607.11172
27. Dongyi Liu, Yifan Niu, Qinwen Wang, Han Xiao, Jia Li “PiCA: Pivot-Based Credit Assignment for Search Agentic Reinforcement Learning.” 2026 arXiv 2605.09287; https://arxiv.org/abs/2605.09287
28. Jiangweizhi Peng, Yuanxin Liu, Ruida Zhou, Charles Fleming, Zhaoran Wang, Alfredo Garcia, Mingyi Hong “HiPER: Hierarchical Reinforcement Learning with Explicit Credit Assignment for Large Language Model Agents.” 2026 arXiv 2602.16165; https://arxiv.org/abs/2602.16165
