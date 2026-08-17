# 搜索智能体强化学习中的信用分配：2024–2026 技术路线、冲突与开放问题

## 执行摘要

搜索智能体（以搜索、检索、工具调用与多步推理为核心、经强化学习训练的大语言模型策略）面临的核心瓶颈，是稀疏且往往只在轨迹末端（甚至连末端都不可验证）的奖励如何被归因回生成过程——这个问题在文献中被称为信用分配。本报告把 2024–2026 年间的技术路线组织在"信用粒度 × 优势估计器"两个坐标上：

- **结果级组相对信用**（GRPO 族）：组内均值基线加上（可选的）组标准差除法，把末端结果优势广播到整条响应。除以组标准差这一单步操作在二元可验证奖励下是一种方差稳定变换，它把优化目标从原始正确率换成其 arcsine 变换，并内在地产生难度偏差（相对不除以 $\sigma$ 的无偏基线，过难或过易——即 $p\to0$ 或 $p\to1$——的极端正确率提示被过度加权；绝对梯度仍在最不确定的提示处最大）；同质组还会诱发优势坍缩[1](https://arxiv.org/abs/2607.00152)。
- **无偏 MC 与价值型信用**：Dr.GRPO 移除长度归一化与组标准差，恢复精确的 PPO 目标；VAPO 以价值预训练加解耦 GAE 恢复逐 token 时间结构[2][3]。
- **步级/词级与树级信用**：过程奖励（监督、无监督或可验证）与 min-form/求和聚合，以及把搜索树当作信用载体的树级方法[4][5][6]。
- **搜索智能体结构化信用**：把信用指向检索/工具/枢轴/里程碑动作，且过程信用在搜索设定中通常需要锚定终端结果[7][8][9]。
- **多轮/分层信用**：把长程轨迹分解为轮次/段/组/子目标，解决广播式信用的早期稀释[10][11][12]。

文献中存在至少三组方向相反的实证或理论证据：一是除以组标准差（方差稳定目标）与不除以（原始正确率目标）的目标差异；二是"G=2 即可"、"最优组规模在 6–8"与"有效梯度秩≈2"的组规模分歧[13][14][15]；三是"纯过程信用不足"（BiCAA 去掉结果奖励下降 6.3 个点[7]）与 IGPO 例外、以及层级"施加 vs 涌现"的分歧[16]。这些冲突多数源于实验条件与奖励确定性不同，本报告不给出无条件排序，而把每条路线改变什么、代价转移到哪里、在什么条件下成立逐一展开。

## 引言：信用分配问题与全文坐标

大语言模型智能体经强化学习训练时，策略在一个回合内生成大量 token，但监督信号往往只有最后的正确/错误二元验证；在带工具调用的搜索设定中，有时连最终结果都不可验证。把这一稀疏的末端信号"翻译"成对中间每个生成单元（token、步、轮、树节点）的梯度贡献，就是信用分配问题[17](https://arxiv.org/abs/2604.09459)。从推理任务延伸到智能体任务时，问题形态发生系统变化：奖励更稀疏、轨迹更长、存在工具调用与状态切换，单一的末端二元奖励已不足以刻画哪些中间动作值得鼓励[17][18](https://arxiv.org/abs/2510.01132)。

本报告使用两个稳定坐标组织全部路线，而非按论文列表罗列：

1. **信用粒度**——训练信号被归因到的最小生成单元：结果级、步级/词级、树级（分支点）、轮次/分层。粒度判据是"信号被归因到的最小单元"，其中步级与词级共享过程奖励的本质、只是切分方式不同，树级以分支决策为核心[1][4][6]。
2. **优势估计器族**——计算优势的方式：组相对标准化、无偏 MC 基线、价值/GAE 类估计、过程奖励聚合（min-form 与求和）、因果/反事实/信息论归因。

阅读顺序按认知依赖推进：先建立形式化基础（基线、优势估计、方差/信噪比），再从最主流的结果级组相对信用出发，随后沿价值型、步级/词级、树级、搜索智能体结构化、多轮/分层展开，最后统一比较冲突、开放问题与证据边界。纯 SFT/蒸馏、非 LLM 神经网络内部归因、非强化学习的多智能体通信协议不在范围内，判据详见"覆盖边界与证据边界"一节。

## 形式化基础：基线、优势估计与方差/信噪比视角

策略梯度把期望回报的梯度写成对优势的期望：对任意与动作无关的基线 $b$，有 $\mathbb{E}[(R-b)\nabla\log\pi]=\nabla\mathbb{E}[R]$[19](https://arxiv.org/abs/1301.2315)。因此基线不改变梯度的期望，只改变方差——这为"基线是信用分配的调音旋钮"提供了形式基础：最优常数基线接近平均奖励，可以把方差降到最小[19]。

GAE 把这一思想从"整条轨迹一个优势"推广到"逐 token 优势"：参数 $\gamma$ 截断远期回报，参数 $\lambda$ 在每步估计的偏差与方差之间做加权交换（迹估计）[20](https://arxiv.org/abs/1506.02438)。后续基于价值的逐 token 信用方法大多以 GAE 的 $\gamma/\lambda$ 分解为参照系，区别只在 $\lambda$ 的取值、以及是否由评论家提供基线与自举[3][21][22]。

把信用分配放到从推理到智能体的全景中看，可归纳为两阶段范式：单轮、结果可验证的推理 RL 先把末端二元奖励变成可用的训练信号；多轮、工具/搜索驱动的智能体 RL 则必须处理更稀疏的奖励与更长的时间跨度，信用分配从"把结果广播到 token"升级为"在轮次、步与动作之间分配"[17]。本报告后续每一节都以这两个阶段为背景坐标。

## 结果级信用：组相对标准化与无偏 MC

结果级信用是带可验证奖励的强化学习（RLVR）的主流起点：对同一个提示采样一组响应，用组内均值把每个响应的结果优势化，再把它广播到该响应内的全部 token。GRPO 及其变体把结果级优势做到极致，是本报告深入的第一条路线。这一节的三个小节依次回答三个问题：除以组标准差这一操作到底做了什么；同质组与组规模如何让该操作失败；以及把两个归一化都去掉会得到什么。

### 组相对标准化：单步操作与隐式目标

把 GRPO、Dr.GRPO 与 DAPO 放在同一个框架下看，它们的差别归结为"是否对均值中心化后的奖励除以组内标准差 $\sigma$"这一单步操作：GRPO 的组优势为 $(R-\mu)/\sigma$，Dr.GRPO 去掉 $\sigma$ 除法（$R-\mu$），DAPO 保留除法但丢弃 $\sigma=0$ 的同质组[1]。对二元可验证奖励，$\sigma$ 有精确的 Bernoulli 形式 $\sigma=\sqrt{k(G-k)}/G$，其中 $k$ 为组内正确数、$G$ 为组大小；均值中心化本身只是留一法（RLOO）的 $(G-1)/G$ 缩放，不是三者的分歧点[1]。

这一步除法不是方差缩减技巧，而是改变隐式目标的非线性变换。以策略参数 $\theta$ 与二元可验证奖励、每提示正确率 $p$ 为参照，在大组极限下 GRPO 的每提示期望梯度（对 $\theta$ 的期望更新）趋于 $\sqrt{p(1-p)}$：这正是方差稳定目标 $\mathbb{E}[2\cdot\arcsin\sqrt{p}]$ 对 $\theta$ 的梯度——arcsin 变换的导数 $f'(p)=1/\sqrt{p(1-p)}$ 乘以 Bernoulli 方差因子 $p(1-p)$——即 arcsin 变换是统计意义上的方差稳定变换；而 Dr.GRPO 的梯度趋于 $p(1-p)$，即原始正确率 $\mathbb{E}[p]$ 对 $\theta$ 的梯度[1]。两者共享同一固定点，但把训练压力分配到不同难度的提示上：绝对意义上两者都在 $p=1/2$（最不确定的提示）处给出最大更新；而相对无偏基线（Dr.GRPO）而言，GRPO 的每提示权重等于两者梯度之比 $w(p)=\sqrt{p(1-p)}/\,p(1-p)=1/\sqrt{p(1-p)}$，恰等于 arcsin 方差稳定变换的导数 $f'(p)$——方差稳定正是把每提示权重按 $f'(p)$ 重排。该权重呈浴缸形，在 $p=1/2$ 处取最小值 2，在 $p=0.05$ 或 $p=0.95$ 处约为 4.6，即相对 Dr.GRPO，5% 与 95% 正确率（过难与过易两个极端）的提示获得两倍以上的相对权重[1]。这一难度偏差是方差稳定的内在价格而非实现缺陷，也为 Dr.GRPO 在实验中观测到的偏置给出了形式解释[1][2]。

同一形式框架可重新刻画为对比/偏好学习：把组标准化优势化简为自适应权重 $A^{+}=\sqrt{(1-p)/p}$ 与 $A^{-}=-\sqrt{p/(1-p)}$ 后，GRPO 的目标坍缩为正负响应平均 token 似然的符号差分，与 DPO 同属对比损失族，其绝对方差权重 $\sqrt{p(1-p)}$（与上文的相对权重 $w(p)$ 互为倒数，对应不同度量）恰好对不确定的提示加重、对确定的提示抑制[23](https://arxiv.org/abs/2503.06639)[13]。[2-GRPO](https://arxiv.org/abs/2510.00977)据此证明 G=2 即可：量化优势 $\{+1,-1,0\}$、从单一正/负响应对构造优势，在数学后训练上与 16-GRPO 相当（保留约 97.6% 性能、仅约 12.5% 的 rollout 与约 21% 的训练时间）[13]。这一结果把结果级组相对信用与偏好学习（DPO）在形式上连接起来，也直接挑起了组规模的最小配置之争（见下小节）。

### 优势坍缩、组规模与标准化代价

结果级组相对信用的第一个真实失败模式是优势坍缩：当组内响应全部正确或全部错误时 $k=0$ 或 $k=G$，$\sigma=0$，所有标准化优势归零、梯度消失[1][14]。优势坍缩对弱模型与低质量提示尤为严重：[AVSPO](https://arxiv.org/abs/2605.21125)把坍缩比率从 GRPO 的 0.28–0.45 降到 0.11–0.18，并发现组规模 6–8 最优、难度与坍缩率呈 U 形关系（过易与过难都坍缩）[14]。缓解路线有三条：一是 [DAPO](https://arxiv.org/abs/2503.14476)动态采样——丢弃全对/全错同质组[24]；二是 AVSPO 虚拟样本——向组内注入虚拟样本以恢复归一化统计，其分层注入 +8.6%、错误注入比正确注入更有效[14]；三是 [BV-Blend](https://arxiv.org/abs/2606.28707)——用不确定性加权历史基线替代组内标准差，避免近确定性组的归一化退化（优势坍缩）导致的训练不稳定[25]。

第二个冲突是组规模。三个方向上的证据并存：

- **G=2 即可**：2-GRPO 在多个数学基准上 G=2 与 G=16 相当（如 Qwen-1.5B MATH-500 Mean@32 69.28 vs 70.24）[13]；
- **最优组规模 6–8**：AVSPO 的经验扫描在 6–8 处取最佳[14]；
- **有效梯度秩≈2**：[策略梯度基础分析](https://arxiv.org/abs/2606.29238)表明，GRPO 的梯度矩阵在 G∈{2,4,8} 下有效秩始终约为 2（信息量不随组大小线性增长），大组只改善优势方向的估计、收益递减[15]。

第三个冲突是标准化代价本身。当奖励具有随机性（噪声）时，组标准差会对过度自信形成正反馈：[Uncalibrated](https://arxiv.org/abs/2508.11800)在随机/噪声奖励下测得，含组标准差的 GRPO 期望校准误差高达 0.239–0.292，而去掉标准差的变体近似无偏（≤0.04）[26]。与之呼应，[GDPO](https://arxiv.org/abs/2601.05242)在多奖励 RL 中发现去掉组标准差对信用多样性的帮助甚微，且可能破坏格式收敛[27]。这些证据共同指向：是否付出标准化代价在结果级内部存在真实分歧，取舍取决于奖励的确定性与任务形态，本报告在"跨路线横向比较与冲突"一节统一说明条件。

### 无偏 MC 基线：移除长度与难度偏差

[Dr.GRPO](https://arxiv.org/abs/2503.20783)指出结果级信用的两个隐性偏差。其一是长度归一化：主流开源实现普遍把结果优势除以响应长度 $|o_i|$，这在正优势时偏向更短的响应、负优势时偏向更长的响应，与精确的 PPO 目标不一致，并可能复现"长度与奖励同步上升"的现象——因此"长思维链是涌现能力"的叙事需要与长度偏置解耦来看[2]。其二是组内 $\sigma$ 除法对低 $\sigma$ 提示（过易或过难、组内奖励几乎全同）的过度加权，即上文的难度偏差——注意此处的低 $\sigma$ 指近极端难度提示，与恰好 $\sigma=0$ 时优势坍缩、梯度消失的情形不同[2][1]。Dr.GRPO 的修正配方是：去掉长度归一化与组标准差除法，以常数生成预算作长度分母，保留组均值基线、用蒙特卡洛返回优势与无偏基线，解析上恢复精确 PPO 目标[2]。实证上，Dr.GRPO 在 Qwen2.5-1.5B 数学设定中匹配或超越 GRPO，同时阻止奖励平台期的长度失控、缩短错误响应（抑制过度思考）[2]。

作为同一轴线上的对照，DAPO 的 token 级损失与超长奖励塑形是刻意设计：它保留组标准化，但明确把 token 级信用与长度归一化区分开，说明"响应级 vs token 级"本身也是信用分配的一个自由度[24]。

## 价值型信用：恢复评论家与 GAE 类估计

结果级组相对信用把末端结果优势均匀广播到整条响应，缺少 token/步级的时间结构。价值型信用恢复一条评论家（价值函数），用它构造逐 token 的 GAE/λ-return，让优势随状态变化。这条路线的成败由三个杠杆决定。

其一是**价值初始化**。价值网络初始化不当（如由奖励模型初始化，使优势与 token 位置正相关、偏向早期 token）叠加 GAE $\lambda<1$ 的奖励信号衰减，是 [VC-PPO](https://arxiv.org/abs/2503.01491)识别出的 PPO 长思维链塌缩诱因[28]。[VAPO](https://arxiv.org/abs/2504.05118)以离策略蒙特卡洛返回预训练价值（Value-Pretraining），避免早期价值误差[3]。其二是 **λ 解耦**：VAPO 的 Decoupled-GAE 让评论家一侧的 $\lambda_c\approx1.0$（信任长时间自举）、策略一侧的 $\lambda_p\approx0.95$，并用长度自适应 $\lambda=1-1/(\alpha l)$ 处理超长序列[3]。其三是**分段边界**：[SAE](https://arxiv.org/abs/2601.07320)在上下文分段边界做自举，减少长上下文上逐 token 价值误差的累积，其估计器与蒙特卡洛 rollout 估计的近似真值优势（记作 A\*，由 32 次 rollout 估计 $V^*(s_{t+m})-V^*(s_t)$）的相关性在各方法中最高[21]。

价值型路线的代价与失败模式同样明确：[Hista 和 Numca](https://arxiv.org/abs/2605.29782)观察到普通训练的评论家会退化到组均值基线，价值校准才是成败关键[29]。VAPO 在 AIME 2024 上以 Qwen-32B、5000 步达到 60.4，在相同设置下超过 DAPO 超过 10 个点，但代价是额外的价值网络与预训练阶段、以及 λ 解耦的两个超参[3]。[GRPO-λ](https://arxiv.org/abs/2510.00194)则是介于免评论家与价值型之间的一条中间路线：它为组相对优势加一个 λ 迹（迹估计），在免评论家的前提下取得部分 GAE 的时间结构收益，多个规模上稳定超过 GRPO[22]。

## 步级与词级信用：过程奖励与聚合形式

当末端结果信号不足以指导长推理或工具交互时，步级/词级信用把奖励下沉到推理步骤。过程奖励的来源族包括：监督训练的过程奖励模型（PRM）、无监督联合评分的 [uPRM](https://arxiv.org/abs/2605.10158)、可验证的过程奖励（[VPR](https://arxiv.org/abs/2605.10325)），以及免 PRM 的步信号（如生成式信用）[30][31][32]。但在这些来源之外，聚合形式本身可能是更关键的变量。

**min-form 与求和形式的冲突**是本节最重要的分歧。[PURE](https://arxiv.org/abs/2504.15275)证明 min-form（以最差步分数主导）的 Q 值误差不随步数累积（$\epsilon$ vs 求和形式的 $\epsilon/(1-\gamma)$），而求和形式在长推理中训练塌缩（其求和变体在训练早期就塌缩）；据此主张过程奖励模型的求和与 min-form 训练终将奖励黑客[4]。与之相对的 [CRM](https://arxiv.org/abs/2509.26578)在 log 空间求和（$S(T)=\prod e^{r_t}$）实现条件奖励分解，声称对奖励黑客稳健，并把失败归因于步分数与结果的不一致而非聚合形式本身，在无验证奖励的 RL 中超过 PURE（AIME24 43.3% vs 26.6%）[5]。

**训练信号本身可能决定黑客倾向**：uPRM 在 PURE 框架下只用无监督联合评分的过程奖励就完成了完整 RL 训练且无黑客迹象，而其监督训练（SFT 标注）孪生模型在几十次迭代内塌缩[30]。这暗示"PRM-only 是否必然黑客"不仅取决于信用方案，还取决于过程分数的来源。VPR 从另一个方向给出稀释理论：步信号的信息量按 $\Theta(T)$ 增长、结果信号按 $\Theta(T\cdot p^{T})\to0$ 衰减，因而可验证过程奖励在长程智能体任务中既更密集也更稳；同时证明过弱的 oracle 反而有害（例如 Tic-Tac-Toe 中浅的 MCTS oracle 使域内表现低于基线）[31]。

**免 PRM 的步级信用**是另一族：[CAPO](https://arxiv.org/abs/2508.02298)以生成式信用分配直接对推理步骤打分[32]，[ProcessThinker](https://arxiv.org/abs/2606.11209)面向多模态长程推理[33]，"Every Step Counts"与截断步级采样等方法把步级过程奖励用在工具集成与检索增强的 RL 中[34](https://arxiv.org/abs/2605.04719)[35](https://arxiv.org/abs/2602.23440)。

## 树级信用：搜索树作为信用载体

树级信用把搜索树当作信用分配的载体：树的节点/分支携带全局与局部优势，既能注入在线策略梯度目标，也能生成离线偏好/监督语料。搜索树同时承担两个角色——**信号生成器**与**困难轨迹发现器**。

在线树 RL 的代表是 [TreeRL](https://arxiv.org/abs/2506.11902)与[DeepSearch](https://arxiv.org/abs/2509.25454)。TreeRL 在策略树搜索上直接定义树级优势，用熵边界分数控制分支展开，其（全局+局部优势）/√n 的归一化在多个推理基准上超过 ChainRL 与 SFT[6]。DeepSearch 用 MCTS 突破 RLVR 的瓶颈：它给 token 提供更细的置信度分数，并把"最自信的错误轨迹"当作高质量训练信号，在 AIME24/AMC 上超越此前 1.5B 规模 SOTA（Pass@1 n=32：平均 62.95 vs 61.70，AIME24 53.65 vs 51.77，AMC 90.39 vs 88.83），其搜索树的关键作用是发现标准 RLVR 采样难以碰到的困难轨迹[36]。

离线/自训练代表把树搜索的结果固化为语料。[ReST-MCTS*](https://arxiv.org/abs/2406.03816)用过程奖励引导树搜索做自训练，在 MATH 上超过 CoT+自洽与基于奖励模型的 Best-of-N[37]。[MCTS-DPO](https://arxiv.org/abs/2405.00451)用树搜索的迭代偏好学习做后训练，步级在线学习在常识推理上优于实例级与离线变体[38]。树级过程监督则面向检索增强与搜索智能体：[TreePS-RAG](https://arxiv.org/abs/2601.06922)在树节点上做过程监督，在多跳问答上（HotpotQA 0.507 vs GiGPO 0.416、Search-R1-GRPO 0.386）超过 GRPO 式基线与组内组方法[39]；[GroundedPRM](https://arxiv.org/abs/2510.14942)用树引导、保真度感知的方式训练过程奖励，并在 MCTS 搜索中回传有符号步标签[40]。值得注意的是，树级信用可以退化为结果级或步级信用——树叶子的值既可以是蒙特卡洛结果也可以是学习/启发式 q 值，分支选择与信用规则是两个可分离的设计维度[36][6]。

## 搜索智能体的结构化信用

搜索智能体的轨迹由检索、工具调用、推理与答案轮组成，均匀广播的结果优势会错误地鼓励低效检索。结构化信用把信用指向具体的检索/工具/枢轴/里程碑动作，信号来源多元，但它们共享一条普通规律：**中间/过程信用需要锚定到终端结果信号**。

[BiCAA](https://arxiv.org/abs/2608.01321)的双向信用（前向过程信号 + 后向结果信号）在消融中显示，去掉终端结果奖励使平均 F1 从 52.1 掉到 45.8（6.3 个点），是所有消融中下降最大的——单独的过程监督不足以支撑搜索智能体训练[7]。里程碑锚定证据同向：[Milestone-Guided](https://arxiv.org/abs/2605.06078)显示，GRPO 在训练中期仍留下 39% 的零奖励部分成功轨迹，样本利用率仅 23.7%，而里程碑信用把它提升到 82.0%[41]。

结构化信用的信号来源至少四族：

- **信息增益**：[IGPO](https://arxiv.org/abs/2510.14967)以检索的信息增益作为结构化信用。其信息增益-only 消融（52.8）在 Qwen2.5-7B 上已与 GRPO（51.9）持平且无奖励黑客，完整版（信息增益+结果 F1）达 58.7；但它是"过程信号可独立成立"的例外，且完整版仍保留答案轮的结果奖励[8]。
- **工具前后差分/反事实**：[TACO](https://arxiv.org/abs/2606.30251)用工具动作的前后结果差分消除工具增益混杂，在 12 个多模态基准上以 7B 达到 68.1 的平均准确率，领先同规模代码-工具智能体[42]；[BiPACE](https://arxiv.org/abs/2606.25556)用行动反事实基线估计 $Q(s,a)-V(s)$（行动对等组 + 状态聚类），在 ALFWorld 7B 聚合达到 97.1[43]。
- **枢轴/里程碑锚定**：[PiCA](https://arxiv.org/abs/2605.09287)训练一个判别枢轴动作的奖励模型，把信用锚定在搜索决策的枢轴点上（相对结果-only PPO 在 3B 上 EM 提升 15.1%）[9]；Milestone-Guided 用里程碑成功率对长程信用加权（Qwen2.5-1.5B ALFWorld 91.4 vs GRPO 72.8）[41]。
- **前缀复用/行为簇对等基线**：[PRAISE](https://arxiv.org/abs/2604.03675)复用前缀 rollout 生成前缀-回答样本，以相邻前缀回答质量的增益估计步级过程奖励，在 5 基准问答套件（NQ/HotpotQA/2Wiki/Bamboogle/MuSiQue）平均 F1 50.02（检索 RL 基线 Search-R1 42.05）[44]。

这些方法的共同点是：过程/结构化信号负责细粒度分配，终端结果信号负责把整条轨迹拉向正确方向；两者叠加而非二选一[7][8][42]。

## 多轮、多智能体与分层信用

多轮智能体的轨迹由多个轮次组成，把结果优势（或轮次优势）广播到整条轨迹会稀释早期轮次的信用——早期检索与探索即使后来被修正，也几乎得不到梯度[10][18]。这一族的共同修正是**把长程轨迹分解为轮次/段/组/子目标**。

轮次级分解把优势放在轮次而不是整条轨迹：[GTPO](https://arxiv.org/abs/2511.14846)用轮次奖励 + 折扣 + 塑形（在 AIME 2024/2025、MATH 500 等平均 51.26% vs GRPO 49.78%）[45]；[TCPO](https://arxiv.org/abs/2608.01667)用轮次级优势 + 反事实预算，在 MATH-500/AIME 上以 Qwen3-4B 达到 86.8%/51.1% 的最优或并列最优[10]；[SWEET-RL](https://arxiv.org/abs/2503.15478)直接学习轮次优势，在 ColBench 上以 8B 匹配更大的模型[46]。组/图/分层级分解进一步把信用按状态分组或按层级聚合：[GiGPO](https://arxiv.org/abs/2505.10978)用组内组相对信用（ALFWorld 7B 90.8 vs GRPO 77.6）[47]；[G2PO](https://arxiv.org/abs/2606.22995)用状态组图 + 边级优势（ALFWorld 7B 96.9 vs GRPO 77.6）[11]；[HGPO](https://arxiv.org/abs/2602.22817)用历史上下文分组分层（如 ALFWorld K=2 相对 GiGPO 平均提升 4.01%）[48]。

显式分层路线把信用分配到显式构造的子目标/计划层级：[HiPER](https://arxiv.org/abs/2602.16165)用 Plan-Execute 层次显式信用分配，ALFWorld 7B 97.4、采样效率约为 PPO/GRPO 的 2.8 倍[12]；[ArCHer](https://arxiv.org/abs/2402.19446)是早期分层多轮 RL 的代表（Twenty Questions 上样本效率提升约两个数量级）[49]。

与"施加层级"相对的是**层级涌现**：[HICRA](https://arxiv.org/abs/2509.03646)用纯结果奖励的 RL 让推理层级自然涌现，其对规划 token 的重加权在 AIME24 上超过 GRPO 5.4 个点（Qwen3-4B），且不依赖显式层级构造[16]。这意味着"层级应被施加还是涌现"是有双向证据的设计冲突；显式分层在长而嘈杂的轨迹上增益更大，而强模型、短轨迹上显式构造的边际收益变小[12][48][16]。

## 接口：记忆、验证器与长程分解

信用分配与智能体的记忆/上下文管理、验证器设计是共设计接口，而非各自独立的模块。

**记忆接口**：[MemAct](https://arxiv.org/abs/2510.12635)把记忆编辑（保留/修剪上下文记录）当作策略的可信用动作，用段级组相对轨迹优势训练，在 14B 上以约 3,500 token/步的平均上下文达到 59.1% 的多目标准确率（超过更大规模基线）[50]。但 MemAct 明确只能归因到段级，无法回答"具体哪一次记忆保留决策贡献了结果"——记忆的细粒度因果归因仍是空白[50]。

**验证器接口**：VPR 把"步骤是否可验证"当作信号源，其稀释理论为长程智能体任务提供更稳的信用，同时证明过弱 oracle 有害[31]。验证器的设计因此成为信用质量的边界条件：验证器提供方向、信用方案决定幅度（本报告检索中"验证器定方向、教师调幅度"的思想因一手源不可得仅作观察，见"覆盖边界与证据边界"一节）。

**长程分解接口**：多轮智能体强化学习的实践配方——奖励密度、SFT 先验、有偏/无偏基线的取舍——构成工程侧接口，其中 PPO 在复杂多轮任务上保持优势，无偏基线对奖励密度的敏感性更低（RLOO 在 Dense 1/Dense 2 奖励密度下稳定于约 0.55），而 GRPO 并不自然延伸到多轮[18]。

## 跨路线横向比较与冲突

把五条路线放在"信用粒度 × 估计器族"坐标上，各自的取舍清晰可见：

| 路线 | 改变的量 | 代价 | 收益 | 代表 |
|---|---|---|---|---|
| 结果级组相对 | 目标函数（方差稳定 vs 原始正确率） | 难度偏差、优势坍缩、校准成本 | 免评论家、实现简单、G=2 高效 | GRPO / Dr.GRPO / 2-GRPO |
| 价值型 | 评论家 + λ 解耦 | 额外价值网络、预训练阶段 | 逐 token 时间结构、长序列稳定 | VAPO / VC-PPO / SAE |
| 步级/词级 | 过程分数源 + 聚合形式 | 需锚定终端、聚合形式存疑 | 稠密信号、步级纠错 | PURE / CRM / uPRM / VPR |
| 树级 | 搜索树结构 | 推理成本 | 信号生成 + 困难轨迹发现 | DeepSearch / TreeRL |
| 搜索结构化 | 信用先验（因果/信息增益） | 需结果锚定、信号工程 | 检索/工具动作的定向激励 | BiCAA / IGPO / PiCA |
| 多轮/分层 | 时间/层级分解 | 层级与组图构造 | 早期轮次不稀释、长程稳定 | TCPO / HiPER / G2PO |

跨路线至少存在五组真实冲突，且每一组都伴随条件说明：

1. **标准化 vs 无偏**（结果级内部）：GRPO 的方差稳定目标与 Dr.GRPO 的原始正确率目标不同但固定点相同，难度偏差与校准成本是标准化的固有价格[1][2][26]。
2. **组规模**：G=2 量化优势、最优组 [6,8]、有效梯度秩≈2 三向证据并存，尚无一致答案[13][14][15]。
3. **过程信用是否不足**：BiCAA 去掉结果奖励下降 6.3 点[7]、Milestone-Guided 报告 GRPO 39% 零奖励轨迹[41]；IGPO 的信息增益-only 可持平 GRPO 但完整版保留结果奖励[8]。
4. **min-form vs 求和**：PURE 断言求和终将黑客[4]、CRM 在 log 空间求和并声称稳健[5]。
5. **层级施加 vs 涌现**：HiPER/HGPO 显式构造层级并在各自实验设置中带来可观收益（如 HiPER 7B ALFWorld 97.4% vs GiGPO 约 90.8%）[12][48]，HICRA 纯结果 RL 即涌现层级[16]。

在这些冲突之外，因果/反事实/信息论归因是细粒度信用的前沿：[φ-Shapley](https://arxiv.org/abs/2607.16999)以反事实 Shapley 值分配信用，在噪声奖励下保持最优策略并降低方差（O(1) 直接传播 vs O(T) 的时序估计）[51]；[CCA](https://arxiv.org/abs/2011.09464)用条件化基线分离技能与运气，在带外生噪声的强化学习环境中对噪声稳健[52]；[DAE](https://arxiv.org/abs/2109.06093)直接回归优势函数，训练早期因强偏置低于 GAE，收敛后在 MinAtar/ALE 控制任务上超过 GAE[53]。它们共同挑战 GAE/TD 的纯时序邻近性先验——信用不一定在时间上相邻。

综合判断是：五组冲突多数源于实验条件与奖励确定性不同，而非非此即彼的路线之争；正确的信用粒度本身是开放问题而非可排序的选择。

## 开放问题

- **正确的信用粒度**：结果级太稀疏、token 级太嘈杂、轮/步级需要更稠密监督；最优粒度是否随任务（搜索/推理/工具调用）与地平线长度而变，尚无定论[4][10]。
- **标准化 vs 无偏的权衡体制**：什么组规模、奖励确定性、难度分布下除以 σ 值得；是否存在中间路线（如 GRPO-λ 的迹估计）[1][2][22]。
- **组相对信用的最小组规模**：G=2、[6,8]、有效秩≈2 三个方向未能闭合[13][14][15]。
- **非可验证状态信用**：只有末端（或连末端都不可验证）时如何归因；弱信号源有害（VPR 的弱 oracle 观察）还是可稳健利用[31]。
- **层级施加 vs 涌现**：显式分层的必要性边界，以及自动发现层级的方法[12][16]。
- **信用与记忆/上下文的细粒度因果归因**：哪些上下文保留决策对结果有贡献，仍基本是空白[50]。
- **PRM-only 是否必然黑客**：训练信号来源与信用方案谁决定黑客倾向，uPRM 的成功与 PURE 的断言相矛盾[30][4]。

## 覆盖边界与证据边界

- **检索窗口**：以 2024–2026 年的一手文献为主，经典基础（最优基线、GAE）仅作背景；最近一次检索覆盖至 2026-08，最新纳入的活跃论文（TCPO 2026-08-03[10]、BiCAA 2026-08-02[7]）均在此窗口内。除语料库检索外，本报告执行了独立 Web 前沿反查（Dr.GRPO 定位[2]、长程分层方法、2026 年前沿核实），"最新/尚无"等表述以检索截止为界。
- **粒度分类判据**：按"训练信号被归因到的最小生成单元"区分结果级、步级/词级、树级与轮次/分层；步级与词级共享过程奖励本质。
- **排除项**：纯 SFT/蒸馏（除作为 RL 信用信号的对照，如 uPRM 的 SFT 孪生[30]）、非 LLM 神经网络内部归因（反向传播、可解释性、activation patching）、非强化学习的多智能体通信协议、提示词工程。
- **证据强度边界**："Teach the Magnitude, Not the Direction"（验证器有界信用分配）因一手源不可得，仅为摘要级观察，不充当正式证据；"长思维链是涌现能力"与长度偏置的关系作为实证冲突记录而非裁决[2]；大模型规模（32B+）与多轮智能体设置下的行为多属推断。

## 结论

Agent Search RL 的信用分配问题，不是一个"选哪个算法"的工程问题，而是一个"在信用粒度与估计器族两个坐标上做取舍"的结构问题。结果级组相对信用以最简单的操作获得可用信号，但方差稳定、难度偏差、优势坍缩与校准成本是它的固有代价[1]；无偏 MC 与价值型信用以牺牲方差稳定或引入评论家为代价恢复更精确的目标[2][3]；步级过程信用在搜索设定中普遍需要锚定终端结果，其聚合形式本身可能是因果变量[4][5][7]；树级信用把搜索树同时用作信号生成器与困难轨迹发现器[6][36]；多轮/分层信用解决广播式信用的稀释，但层级应施加还是涌现仍无定论[10][12][16]；因果/反事实/信息论归因正成为细粒度信用的前沿，共同挑战纯时序邻近先验[51][52][53]。

五组真实冲突——标准化 vs 无偏、组规模、过程信用是否不足、min-form vs 求和、层级施加 vs 涌现——多数源于实验条件与奖励确定性不同。对实践者，这意味着信用方案的选择应当以任务的可验证性、轨迹长度与奖励确定性为前提，而非遵循单一方法崇拜；对研究者，正确的信用粒度、标准化与无偏的取舍、非可验证状态的归因、记忆的细粒度因果归因，以及 PRM-only 是否必然黑客，是 2024–2026 窗口之后最值得投入的开放方向。

## References

1. Yong Yi Bay, Kathleen A. Yearick “GRPO, Dr. GRPO, and DAPO Are Three Operations on One Number: The Group-Standard-Deviation Identity.” 2026 arXiv 2607.00152; https://arxiv.org/abs/2607.00152
2. Zichen Liu, Changyu Chen, Wenjun Li, Penghui Qi, Tianyu Pang, Chao Du, Wee Sun Lee, Min Lin “Understanding R1-Zero-Like Training: A Critical Perspective.” 2025 arXiv 2503.20783; https://arxiv.org/abs/2503.20783
3. Yu Yue, Yufeng Yuan, Qiying Yu, Xiaochen Zuo, Ruofei Zhu, Wenyuan Xu, Jiaze Chen, Chengyi Wang, TianTian Fan, Zhengyin Du, Xiangpeng Wei, Xiangyu Yu, Gaohong Liu, Juncai Liu, Lingjun Liu, Haibin Lin, Zhiqi Lin, Bole Ma, Chi Zhang, Mofan Zhang, Wang Zhang, Hang Zhu, Ru Zhang, Xin Liu, Mingxuan Wang, Yonghui Wu, Lin Yan “VAPO: Efficient and Reliable Reinforcement Learning for Advanced Reasoning Tasks.” 2025 arXiv 2504.05118; https://arxiv.org/abs/2504.05118
4. Jie Cheng, Gang Xiong, Ruixi Qiao, Lijun Li, Chao Guo, Junle Wang, Yisheng Lv, Fei-Yue Wang “Stop Summation: Min-Form Credit Assignment Is All Process Reward Model Needs for Reasoning.” 2025 arXiv 2504.15275; https://arxiv.org/abs/2504.15275
5. Zheng Zhang, Ziwei Shan, Kaitao Song, Yexin Li, Kan Ren “Linking Process to Outcome: Conditional Reward Modeling for LLM Reasoning.” 2025 arXiv 2509.26578; https://arxiv.org/abs/2509.26578
6. Zhenyu Hou, Ziniu Hu, Yujiang Li, Rui Lu, Jie Tang, Yuxiao Dong “TreeRL: LLM Reinforcement Learning with On-Policy Tree Search.” 2025 arXiv 2506.11902; https://arxiv.org/abs/2506.11902
7. Yibin Huang, Bin Xu, Hailong Cao, Conghui Zhu “BiCAA: Bidirectional Credit Assignment for Search-Augmented Agent.” 2026 arXiv 2608.01321; https://arxiv.org/abs/2608.01321
8. Guoqing Wang, Sunhao Dai, Guangze Ye, Zeyu Gan, Wei Yao, Yong Deng, Xiaofeng Wu, Zhenzhe Ying “Information Gain-based Policy Optimization: A Simple and Effective Approach for Multi-Turn LLM Agents.” 2025 arXiv 2510.14967; https://arxiv.org/abs/2510.14967
9. Dongyi Liu, Yifan Niu, Qinwen Wang, Han Xiao, Jia Li “PiCA: Pivot-Based Credit Assignment for Search Agentic Reinforcement Learning.” 2026 arXiv 2605.09287; https://arxiv.org/abs/2605.09287
10. Sicong Liao, Zhi Chen, Yaohua Tang “TCPO: Turn-Level Credit Policy Optimization.” 2026 arXiv 2608.01667; https://arxiv.org/abs/2608.01667
11. Yunan Wang, Minghui Song, Zihan Zhang, Shaohan Huang, Haizhen Huang, Furu Wei, Weiwei Deng, Feng Sun, Qi Zhang “Group-Graph Policy Optimization for Long-Horizon Agentic Reinforcement Learning.” 2026 arXiv 2606.22995; https://arxiv.org/abs/2606.22995
12. Jiangweizhi Peng, Yuanxin Liu, Ruida Zhou, Charles Fleming, Zhaoran Wang, Alfredo Garcia, Mingyi Hong “HiPER: Hierarchical Reinforcement Learning with Explicit Credit Assignment for Large Language Model Agents.” 2026 arXiv 2602.16165; https://arxiv.org/abs/2602.16165
13. Yihong Wu, Liheng Ma, Lei Ding, Muzhi Li, Xinyu Wang, Kejia Chen, Zhan Su, Zhanguang Zhang, Chenyang Huang, Yingxue Zhang, Mark Coates, Jian-Yun Nie “It Takes Two: Your GRPO Is Secretly DPO.” 2025 arXiv 2510.00977; https://arxiv.org/abs/2510.00977
14. Xixiang He, Qiyao Sun, Ao Cheng, Xingming Li, Xuanyu Ji, Hailun Lu, Runke Huang, Qingyong Hu “Advantage Collapse in Group Relative Policy Optimization: Diagnosis and Mitigation.” 2026 arXiv 2605.21125; https://arxiv.org/abs/2605.21125
15. Amritansh Mishra, Supriyo Chakraborty, Berkcan Kapusuzoglu “On the Policy Gradient Foundations of Group Relative Policy Optimization: Credit Assignment, Gradient Sparsity, and Rank Collapse.” 2026 arXiv 2606.29238; https://arxiv.org/abs/2606.29238
16. Haozhe Wang, Qixin Xu, Che Liu, Junhong Wu, Fangzhen Lin, Wenhu Chen “Emergent Hierarchical Reasoning in LLMs through Reinforcement Learning.” 2025 arXiv 2509.03646; https://arxiv.org/abs/2509.03646
17. Chenchen Zhang “From Reasoning to Agentic: Credit Assignment in Reinforcement Learning for Large Language Models.” 2026 arXiv 2604.09459; https://arxiv.org/abs/2604.09459
18. Ruiyi Wang, Prithviraj Ammanabrolu “A Practitioner's Guide to Multi-turn Agentic Reinforcement Learning.” 2025 arXiv 2510.01132; https://arxiv.org/abs/2510.01132
19. Lex Weaver, Nigel Tao “The Optimal Reward Baseline for Gradient-Based Reinforcement Learning.” 2013 arXiv 1301.2315; https://arxiv.org/abs/1301.2315
20. John Schulman, Philipp Moritz, Sergey Levine, Michael I. Jordan, Pieter Abbeel “High-Dimensional Continuous Control Using Generalized Advantage Estimation.” 2015 arXiv 1506.02438; https://arxiv.org/abs/1506.02438
21. Xue Gong, Qi Yi, Ziyuan Nan, Guanhua Huang, Kejiao Li, Yuhao Jiang, Ruibin Xiong, Zenan Xu, Jiaming Guo, Shaohui Peng, Bo Zhou “Segmental Advantage Estimation: Enhancing PPO for Long-Context LLM Training.” 2026 arXiv 2601.07320; https://arxiv.org/abs/2601.07320
22. Prasanna Parthasarathi, Mathieu Reymond, Boxing Chen, Yufei Cui, Sarath Chandar “GRPO-$\\\\lambda$: Credit Assignment improves LLM Reasoning.” 2025 arXiv 2510.00194; https://arxiv.org/abs/2510.00194
23. Youssef Mroueh “Reinforcement Learning with Verifiable Rewards: GRPO's Effective Loss, Dynamics, and Success Amplification.” 2025 arXiv 2503.06639; https://arxiv.org/abs/2503.06639
24. Qiying Yu, Zheng Zhang, Ruofei Zhu, Yufeng Yuan, Xiaochen Zuo, Yu Yue, Weinan Dai, Tiantian Fan, Gaohong Liu, Lingjun Liu, Xin Liu, Haibin Lin, Zhiqi Lin, Bole Ma, Guangming Sheng, Yuxuan Tong, Chi Zhang, Mofan Zhang, Wang Zhang, Hang Zhu, Jinhua Zhu, Jiaze Chen, Jiangjie Chen, Chengyi Wang, Hongli Yu, Yuxuan Song, Xiangpeng Wei, Hao Zhou, Jingjing Liu, Wei-Ying Ma, Ya-Qin Zhang, Lin Yan, Mu Qiao, Yonghui Wu, Mingxuan Wang “DAPO: An Open-Source LLM Reinforcement Learning System at Scale.” 2025 arXiv 2503.14476; https://arxiv.org/abs/2503.14476
25. Yupeng Chang, Yuan Wu, Yi Chang “BV-Blend: Uncertainty-Weighted Historical Baselines for Stable Critic-Free RL with Verifiable Rewards.” 2026 arXiv 2606.28707; https://arxiv.org/abs/2606.28707
26. Michael Bereket, Jure Leskovec “Uncalibrated Reasoning: GRPO Induces Overconfidence for Stochastic Outcomes.” 2025 arXiv 2508.11800; https://arxiv.org/abs/2508.11800
27. Shih-Yang Liu, Xin Dong, Ximing Lu, Shizhe Diao, Peter Belcak, Mingjie Liu, Min-Hung Chen, Hongxu Yin, Yu-Chiang Frank Wang, Kwang-Ting Cheng, Yejin Choi, Jan Kautz, Pavlo Molchanov “GDPO: Group reward-Decoupled Normalization Policy Optimization for Multi-reward RL Optimization.” 2026 arXiv 2601.05242; https://arxiv.org/abs/2601.05242
28. Yufeng Yuan, Yu Yue, Ruofei Zhu, Tiantian Fan, Lin Yan “What's Behind PPO's Collapse in Long-CoT? Value Optimization Holds the Secret.” 2025 arXiv 2503.01491; https://arxiv.org/abs/2503.01491
29. Zizhe Chen, Jiqian Dong, Yizhou Tian, Garry Yang, Yongqiang Chen, Zhitang Chen, James Cheng “Hista and Numca: Estimate State Value Effectively for LLM Reinforcement Learning.” 2026 arXiv 2605.29782; https://arxiv.org/abs/2605.29782
30. Artyom Gadetsky, Maxim Kodryan, Siba Smarak Panigrahi, Hang Guo, Maria Brbic “Unsupervised Process Reward Models.” 2026 arXiv 2605.10158; https://arxiv.org/abs/2605.10158
31. Huining Yuan, Zelai Xu, Huaijie Wang, Xiangmin Yi, Jiaxuan Gao, Xiao-Ping Zhang, Yu Wang, Chao Yu, Yi Wu “Verifiable Process Rewards for Agentic Reasoning.” 2026 arXiv 2605.10325; https://arxiv.org/abs/2605.10325
32. Guofu Xie, Yunsheng Shi, Hongtao Tian, Ting Yao, Xiao Zhang “CAPO: Towards Enhancing LLM Reasoning through Generative Credit Assignment.” 2025 arXiv 2508.02298; https://arxiv.org/abs/2508.02298
33. Jingpei Wu, Xiao Han, Weixiang Shen, Boer Zhang, Zifeng Ding, Volker Tresp “ProcessThinker: Enhancing Multi-modal Large Language Models Reasoning via Rollout-based Process Reward.” 2026 arXiv 2606.11209; https://arxiv.org/abs/2606.11209
34. Yaxun Dai, Baolin Sun, Junying Wang, Pengfei Wang, Yingqi Gao, Xuemei Dong, Mengdie Chu, Xiang Qi, Pingfu Chao “Every Step Counts: Step-Level Credit Assignment for Tool-Integrated Text-to-SQL.” 2026 arXiv 2605.04719; https://arxiv.org/abs/2605.04719
35. Chris Samarinas, Haw-Shiuan Chang, Hamed Zamani “Truncated Step-Level Sampling with Process Rewards for Retrieval-Augmented Reasoning.” 2026 arXiv 2602.23440; https://arxiv.org/abs/2602.23440
36. Fang Wu, Weihao Xuan, Heli Qi, Ximing Lu, Aaron Tu, Li Erran Li, Yejin Choi “DeepSearch: Overcome the Bottleneck of Reinforcement Learning with Verifiable Rewards via Monte Carlo Tree Search.” 2025 arXiv 2509.25454; https://arxiv.org/abs/2509.25454
37. Dan Zhang, Sining Zhoubian, Ziniu Hu, Yisong Yue, Yuxiao Dong, Jie Tang “ReST-MCTS\*: LLM Self-Training via Process Reward Guided Tree Search.” 2024 arXiv 2406.03816; https://arxiv.org/abs/2406.03816
38. Yuxi Xie, Anirudh Goyal, Wenyue Zheng, Min-Yen Kan, Timothy Lillicrap, Kenji Kawaguchi, Michael Shieh “Monte Carlo Tree Search Boosts Reasoning via Iterative Preference Learning.” 2024 arXiv 2405.00451; https://arxiv.org/abs/2405.00451
39. Tianhua Zhang, Kun Li, Junan Li, Yunxiang Li, Hongyin Luo, Xixin Wu, James Glass, Helen Meng “TreePS-RAG: Tree-based Process Supervision for Reinforcement Learning in Agentic RAG.” 2026 arXiv 2601.06922; https://arxiv.org/abs/2601.06922
40. Yao Zhang, Yu Wu, Haowei Zhang, Weiguo Li, Haokun Chen, Jingpei Wu, Guohao Li, Zhen Han, Volker Tresp “GroundedPRM: Tree-Guided and Fidelity-Aware Process Reward Modeling for Step-Level Reasoning.” 2025 arXiv 2510.14942; https://arxiv.org/abs/2510.14942
41. Zixuan Wang, Yuchen Yan, Hongxing Li, Teng Pan, Dingming Li, Ruiqing Zhang, Weiming Lu, Jun Xiao, Yueting Zhuang, Yongliang Shen “Milestone-Guided Policy Learning for Long-Horizon Language Agents.” 2026 arXiv 2605.06078; https://arxiv.org/abs/2605.06078
42. Mingkuan Feng, Jinyang Wu, Hao Gu, Fangrui Lv, Ruihan Jin, Chuyuan Zhang, Zhengqi Wen, Jianhua Tao “TACO: Tool-Augmented Credit Optimization for Agentic Tool Use.” 2026 arXiv 2606.30251; https://arxiv.org/abs/2606.30251
43. Hanyang Wang, Weijieying Ren, Yuxiang Zhang, Ding Cao, Zhizhao Zeng, Ke Zeng, Tianxiang Zhao “BiPACE: Bisimulation-Guided Policy Optimization with Action Counterfactual Estimation for LLM Agents.” 2026 arXiv 2606.25556; https://arxiv.org/abs/2606.25556
44. Erhan Zhang, Yiqun Chen, Zechun Niu, Wei Yang, Xiaochi Wei, Yan Gao, Yi Wu, Yao Hu, Jiaxin Mao “PRAISE: Prefix-Based Rollout Reuse in Agentic Search Training.” 2026 arXiv 2604.03675; https://arxiv.org/abs/2604.03675
45. Yifeng Ding, Hung Le, Songyang Han, Kangrui Ruan, Zhenghui Jin, Varun Kumar, Zijian Wang, Anoop Deoras “Empowering Multi-Turn Tool-Integrated Reasoning with Group Turn Policy Optimization.” 2025 arXiv 2511.14846; https://arxiv.org/abs/2511.14846
46. Yifei Zhou, Song Jiang, Yuandong Tian, Jason Weston, Sergey Levine, Sainbayar Sukhbaatar, Xian Li “SWEET-RL: Training Multi-Turn LLM Agents on Collaborative Reasoning Tasks.” 2025 arXiv 2503.15478; https://arxiv.org/abs/2503.15478
47. Lang Feng, Zhenghai Xue, Tingcong Liu, Bo An “Group-in-Group Policy Optimization for LLM Agent Training.” 2025 arXiv 2505.10978; https://arxiv.org/abs/2505.10978
48. Shuo He, Lang Feng, Qi Wei, Xin Cheng, Lei Feng, Bo An “Hierarchy-of-Groups Policy Optimization for Long-Horizon Agentic Tasks.” 2026 arXiv 2602.22817; https://arxiv.org/abs/2602.22817
49. Yifei Zhou, Andrea Zanette, Jiayi Pan, Sergey Levine, Aviral Kumar “ArCHer: Training Language Model Agents via Hierarchical Multi-Turn RL.” 2024 arXiv 2402.19446; https://arxiv.org/abs/2402.19446
50. Yuxiang Zhang, Jiangming Shu, Ye Ma, Xueyuan Lin, Shangxi Wu, Jitao Sang “Memory as Action: Autonomous Context Curation for Long-Horizon Agentic Tasks.” 2025 arXiv 2510.12635; https://arxiv.org/abs/2510.12635
51. Mingxuan Li, Kai-Zhan Lee, Elias Bareinboim “Counterfactual Shapley Credit Assignment.” 2026 arXiv 2607.16999; https://arxiv.org/abs/2607.16999
52. Thomas Mesnard, Théophane Weber, Fabio Viola, Shantanu Thakoor, Alaa Saade, Anna Harutyunyan, Will Dabney, Tom Stepleton, Nicolas Heess, Arthur Guez, Éric Moulines, Marcus Hutter, Lars Buesing, Rémi Munos “Counterfactual Credit Assignment in Model-Free Reinforcement Learning.” 2020 arXiv 2011.09464; https://arxiv.org/abs/2011.09464
53. Hsiao-Ru Pan, Nico Gürtler, Alexander Neitz, Bernhard Schölkopf “Direct Advantage Estimation.” 2021 arXiv 2109.06093; https://arxiv.org/abs/2109.06093
