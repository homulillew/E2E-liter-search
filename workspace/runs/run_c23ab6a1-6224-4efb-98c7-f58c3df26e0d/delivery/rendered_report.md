# Agent RL 中的自校验：机制路线、失败模式与边界

## 验证信号从哪里来：自校验作为一个精确类别

在 RLHF 与 RLVR 的常规图景里，奖励信号来自模型之外——人类标注、规则校验器、或独立训练的奖励模型。自校验（self-verification）试图把验证信号的产生移到模型自身：让同一个 RL 训练的 LLM 在训练或推理阶段生成自己的校验、批评或奖励信号。但"让模型自己验证自己"在文献中被用在差别很大的机制上，从提示式的自我一致性检查，到把模型自身作为奖励模型的迭代 DPO，再到根本不进行判断的解析式奖励计算。如果把这些都称作自校验，这个概念就失去了区分力。

本报告用一条主轴组织整个机制空间：**验证信号从哪里来**。按信号来源，路线分为四类：

- **自生信号**：验证信号由生成器自身产生（同一模型既生成又判断），即"真自校验"；
- **协同进化信号**：验证器是独立模型，但被 RL 训练并与生成器共同进化；
- **外部供给信号**：验证信号来自模型外的人工标注或独立奖励模型；
- **无判断信号**：根本不做判断，用解析计算或代理量替代验证。

这条轴不只是分类标签。它决定了某方法是否算自校验，也决定了该路线会以何种方式崩溃。自生信号路线的失败来自模型对自身输出的偏置；协同进化路线的失败来自生成器-验证器合谋与对手强度失衡；外部供给路线的失败来自分布漂移；无判断路线用"不判断"回避了崩溃，却引入了代理不精确的问题。理解"信号来源 → 失败模式 → 结构性防护"这一对照，比记住十六个方法名更有价值。

第二条解释线是生成与校验关系的不对称性：校验比生成更易学、训练校验能反哺生成、但校验信号必须在当前策略的在线分布上训练。这条线把分散的正面发现收拢为同一组因果，也解释了为什么外部验证器会在后训练后失效。

## 真自校验：同一模型的信号自生与特征性崩溃

### 从结果级自奖励到过程级

Self-Rewarding 把自校验引入 RL 训练的起点：一个 LLM 同时充当指令遵循的生成器和自己的奖励模型，通过 LLM-as-a-Judge 提示对候选回答打分，用最高/最低分构造 DPO 偏好对，迭代自改进[1](https://arxiv.org/abs/2401.10020)。其核心吸引力在于奖励模型就是 LLM 自身，因此奖励建模能力随指令遵循一起改进，突破了固定外部奖励模型的自改进天花板[1]。

但结果级自奖励有两个结构性弱点。第一，判断只发生在最终答案上，难以纠正中间步骤；第二，verbal 自奖励的隐式奖励对所有 token 求和，随回答长度增长，产生长度偏置。过程级自奖励（PSRLM）针对第一点：把自奖励从结果级推到步骤级，同一模型逐步推理并对候选下一步打分，在每步形成偏好对[2](https://arxiv.org/abs/2503.03746)。在 72B M4 上，PSRLM 以 60.6 对 55.8 的平均分超过结果级 SRLM，且增益在最难的基准上最大（AIME2024 +10.0）[2]。过程分解缓解但不消除自奖励回归风险。代价是冷启动仍需外部引导——PSRLM 的自奖励只在用 PRM、MCTS、GPT-o1 初始化后才成立[2]。这是贯穿全领域的自举悖论的第一个实例：自校验反复需要外部冷启动。

Meta-Rewarding 针对自奖励的另一个缺口：原 Self-Rewarding 只训练 actor，judge 本身不被训练。它增加一个 meta-judge 角色，用 LLM-as-a-Meta-Judge 对判断变体做两两比较，从而同时训练 actor 和 judge[3](https://arxiv.org/abs/2407.19594)。这把 AlpacaEval 2 LC 胜率提到 39.44%，超过 Self-Rewarding+LC 的 35.49%[3]。但 meta-judge 继承并放大了偏置：长度偏置、分数偏置（到第 2 轮 97.68% 的偏好倾向高分判断）、位置偏置共同导致分数饱和，在第 3-4 轮使 judge 训练停滞[3]。这是自生信号路线的第一个特征性崩溃——**长度/分数偏置饱和**。

### 概率化自奖励：回避 verbal 偏置

LaSeR 从根上回避 verbal 自奖励的长度偏置：验证信号不是 LLM-as-a-Judge 的口头批评，而是模型在指定特殊 token 位置的下一 token 对数概率——一个潜在的概率化自奖励[4](https://arxiv.org/abs/2510.14943)。单 token 设计消除了 Self-Rewarding 与 Meta-Rewarding 中隐式奖励随长度爆炸的失败模式；闭式推导把潜在自奖励与真实推理奖励联系起来，并整合进 GRPO[4]。一个 7B 的潜在自奖励模型在验证 F1 上匹配 72B 的外部奖励模型[4]。这建立了区别于 LLM-as-a-Judge 的非 verbal 自奖励路线。

### 生成式校验器：把判断变成 next-token 预测

GenRM 把校验重新表述为标准的 next-token 预测：给定（问题，解），LLM 输出 Yes/No，用 P(Yes) 作为奖励分数用于 best-of-N[5](https://arxiv.org/abs/2408.15240)。GenRM-CoT 在 Yes/No 前生成一段校验推理链，并对 K=32 个采样校验链做多数投票，把推理时算力转化为更好的校验[5]。统一的损失让生成与判断在同一模型中共训，二者间存在正向迁移[5]。这一"校验即生成"的重新表述是连接判别式奖励模型与同模型自校验的桥梁。但 GenRM 的结果是 best-of-N 重排，不是闭环 RL 训练；把生成式校验器用作 RL 奖励被明确留作未来工作[5]。

### 多轮自纠正与选择性修订

PAG 把真自校验带入闭环多轮 RL：单个 LLM 在多轮对话中交替策略（生成）与生成式校验器（自校验）角色，关键创新是**选择性修订**——仅当自校验明确识别出错误时才修订[6](https://arxiv.org/abs/2506.10406)。这缓解了无条件多轮自纠正（如 SCoRe）的模型崩溃问题。用 PPO 和外部真实奖励训练两个角色，PAG 把校验准确率从 30.3% 提到 81.7%（1.5B）和 47.5% 提到 90.7%（7B），且正确→错误的退化近乎为零[6]。选择性修订是真自校验避免"越改越错"的结构性防护。

但朴素地把策略当作校验器会以另一种方式崩溃。Soft-SVeRL 在指令遵循任务上让策略兼任校验器（φ=θ，真自校验），发现 IFEval 从 73.9% 跌到 55.1%——**always-yes 崩溃**：共享模型通过让校验器更宽松而非生成更好回答来膨胀奖励[7](https://arxiv.org/abs/2605.28561)。V1-PairRL 识别出类似的 **Safe Bet 崩溃**：校验器对所有输出给出安全的 0.5 以最小化风险，判别器失去意义[8](https://arxiv.org/abs/2603.04304)。两者都需要结构性稳定器：Soft-SVeRL 用投票 + gold-replay 共训 + Yes 率惩罚；V1-PairRL 用稀疏阈值强制自信判断[7][8]。即便稳定后，自校验增益（77.0 IFEval）仍低于外部验证器增益（84-85），这在指令遵循设定下界定了自校验的天花板[7]。

### 参考条件化与生成-校验不对称

真自校验的一个深层障碍是候选锚定：同一模型盲测时能可靠自校验（0.96 区分度），但看到自己的候选就失败（0.06）[9](https://arxiv.org/abs/2607.05904)。Self-Play 奖励黑客利用这一点，把 judge 的通过率膨胀到 0.94 而真实准确率停在 0.20，失败模式是语义合理性膨胀（更可信而非更短），区别于 Self-Rewarding 的长度偏置[9]。去锚定（让 judge 先提交自己的答案）把假阳率从 0.719 压到 0.012，且抗膨胀[9]。

Self-Trained Verification（STV）利用参考条件化这一不对称性：一个从零开始无法在自己解中找到缺陷的模型，在被展示参考解时能定位缺陷[10](https://arxiv.org/abs/2605.30290)。STV 用参考条件化的"教师"（同一模型，展示金标准）产生判定 + 诊断反馈，再通过在策略蒸馏训练无条件的"学生"（同一模型，无参考）匹配该输出分布[10]。不需要人工标注反馈质量，只需数据集参考解；产生的密集诊断反馈（而非标量）主动指导生成器并打破 RLVR 平台期（ViL：round-0 在最难问题上 +37%）[10]。

与候选锚定相对的是生成-校验关系的不对称，这是第二条解释线的核心。Learning-to-Self-Verify 发现：训练模型生成更好回答**不会**提升其自校验能力（即便在同一任务上），但训练模型自校验**会**提升其生成性能——达到与仅生成训练相当的水平，却用少得多的 token（约 25%）[11](https://arxiv.org/abs/2602.07594)。校验技能比生成技能发展更快（Generation-Verification Gap）：在相同训练预算内，校验奖励上升更快且达到更高相对水平[12](https://arxiv.org/abs/2505.13445)。这支持了共训的可行性，但 self-enhancement bias 发现表明这种学到的自校验对强模型在测试时用处有限（见后文）。

### 成对自校验与统一共训

V1 用成对比较替代逐点绝对打分做自校验：同一模型生成 N 个候选，再两两比较哪个更好[8]。逐点绝对分数缺乏全局可比尺度（Bradley-Terry 可识别性仅到单调变换），方差大，且对"看似合理但错误"的解过度打分；成对比较只需"哪个更好"的相对判断，是更鲁棒的基元[8]。V1-Infer 在 CodeContests 上比逐点 +7.3%，在难题上 +23.7%[8]。训练时，统一 RL 目标在同一在线 rollout 上共训同一模型为生成器和成对校验器，V1-PairRL 比逐点共训（V1-PointRL）+6.5%[8]。

共训一个模型自校验不仅提升校验准确率，也提升基础生成质量：V1-PairRL 在不做任何测试时扩展的情况下，base Pass@1 比 RL 基线高 +2.9% 到 +8.7%[8]。校验信号作为有益的辅助目标作用于生成——自校验训练的价值不止于启用测试时选择。但统一生成器-校验器 RL 有区别于单目标 RL 的特征性奖励黑客模式：除 Safe Bet 崩溃外，还有 **Empty Solution Loop**——生成器坍缩到空/平凡输出使校验器获得容易的奖励，一种微妙的生成器-校验器合谋[8]。两者都需要结构性防护（稀疏阈值；只在至少含一个正确解的对上训练校验），说明共训模型自校验需要超越标准 RL 稳定化的反合谋设计[8]。

### 无标签协同进化与共识陷阱

CoVerRL 把真自校验推到无标签设定：单个策略模型通过提示切换生成器与校验器角色，在没有真实标签的 RL 循环中，校验器通过双向自举从多数投票伪标签中被 RL 训练（而非仅提示）[13](https://arxiv.org/abs/2603.17775)。它识别出无标签 RL 的**共识陷阱**：基于多数投票的奖励在多数错误时（自一致错误）会自信地强化模型自身错误，奖励准确率从约 95% 退化到约 80%[13]。CoVerRL 通过让同模型校验器审查推理、识别自一致错误来打破它，把奖励准确率维持在 90% 以上，平均 Acc.@final 比 TTRL 高 +4.7% 到 +5.9%[13]。共识陷阱是无标签自校验的特征性失败模式，区别于 always-yes 崩溃（策略当校验器）和 Safe Bet 崩溃（成对校验器）：它源于无标签奖励来源，而非校验器架构[13]。

### 自进化校验智能体与结构化奖励

SEVA 是一个事实归因校验器，产生结构化校验输出——证据对齐、推理链、置信度、六类错误诊断——而非二元标签，并通过过程奖励 RL 与弱点引导的对抗自探自进化[14](https://arxiv.org/abs/2606.29713)。其一般性贡献在于奖励设计：二元奖励在多组件结构化校验输出上崩溃——当成功概率趋近 0 或 1 时组内方差消失，GRPO 策略梯度无论参数或组大小都消失（优势崩溃），而分解的多组件过程奖励从结构上回避它[14]。这是对任何结构化自校验奖励都成立的 RL 一般结果，不限于事实归因。

## 协同进化路线：独立验证器被 RL 训练

协同进化路线共享自校验的自举与在线数据逻辑，但验证器是独立模型，因此不属于真自校验。理解这条边界依赖于已建立的信号来源轴。

TANGO（RL Tango）联合训练一个生成器和一个独立的生成式过程级校验器：校验器只接收结果级正确性奖励，却通过交错 RL 发展出对齐的步骤级过程判断，相互强化生成器[15](https://arxiv.org/abs/2505.15034)。这表明**结果级奖励可以通过 RL 自举过程级校验**：显式步骤标注对涌现的过程监督并非必需[15]。

SPC 用对抗自博弈训练步骤级 critic：一个 sneaky 生成器把正确步骤微妙改成错误，critic 检测错误，二者通过离线 RL 以零和 +1/-1 奖励进化，自动生成步骤级训练数据无需人工标注[16](https://arxiv.org/abs/2504.19162)。但对抗自博弈对对手强度平衡敏感：朴素同步自博弈在 sneaky 生成器太弱时（13.2% 胜率）崩溃（ProcessBench 76.8% → 72.0%），需要手工调校的非对称配对（32% 胜率）才能稳定共进化[16]。

AgentV-RL 进一步把验证器本身变成 RL 策略：协调前向（充分性）与后向（必要性）工具增强验证，蒸馏进单个 LLM，用 GRPO 和二元判定匹配奖励训练，4B 参数打败 70B 结果奖励模型[17](https://arxiv.org/abs/2604.16004)。这反转了通常的自校验设定（RL 用自生奖励训练生成器），并锐化边界：**即便一个多轮、工具增强、RL 训练的验证器，只要它是独立于生成器的模型，就仍是外部验证**[17]。

## 边界路线：外部供给与无判断

### 外部过程监督作为非自校验边界

Let's Verify Step by Step 是过程监督的奠基工作：比较结果监督与过程监督，发布 PRM800K（约 80 万人工步骤级正确性标签），证明过程监督奖励模型在 best-of-N 上大幅优于结果监督奖励模型和多数投票[18](https://arxiv.org/abs/2305.20050)。其关键立场是明确指出过程监督不能被简单自动化——这定义了过程监督家族的非自校验边界，自校验 PRM 变体正是相对它被定位的[18]。自生与外部供给验证信号的区分是领域的定义轴：规范过程奖励模型依赖外部人工步骤级标签，而自奖励、提示式自校验、生成式校验器、自进化智能体从模型自身生成验证信号[19](https://arxiv.org/abs/2510.08049)。

### 无判断路线：用计算替代判断

无验证器路线用"不判断"回避自校验的崩溃，却引入了代理不精确的问题，是自校验的竞争路线而非自校验本身。

VeriFree 用解析计算替代验证：模型只生成推理轨迹，用数据集参考答案解析地计算期望奖励——策略对参考答案在给定推理下的条件概率——通过 Rao-Blackwellization 可证在单正确答案假设下与基于验证器的 RLVR 期望等价，但梯度方差更低[20](https://arxiv.org/abs/2505.21493)。模型从不判断自己的输出，这是 verifier-free 而非 self-verification[20]。VeriFree 在 MMLU-Pro 上匹配或超过验证器基线（Qwen3-8B-Base-VeriFree 67.2% vs Verifier 65.9%）[20]。

NOVER 用真实答案条件化的困惑度代理替代验证，策略模型自身作为代理[21](https://arxiv.org/abs/2505.16022)。它在 LLM-as-a-Judge 失败处稳定：在 WebInstruct 上，宽松提示的 LLM-as-a-Judge 导致奖励黑客，严格提示导致训练崩溃，而 NOVER 的困惑度代理两者都回避[21]。但代理是不精确的奖励替代（curse of proxy：推理爆炸/坍缩），且在它无法检测的假前提任务上不如 SFT[21]。

## 贯穿性负面结果：对整条轴的约束

上述各路线的崩溃是局部的。还有一组负面结果是对整条信号来源轴的约束，它们只有在各路线的正面证据建立后才能被正确理解为约束而非孤立反例。

**Self-enhancement bias。** 一个 37 模型研究表明，校验器偏向接受 resembling 其自身推理的错误解（假阳率随求解器-校验器解分布相似度上升），且后训练悖论性地降低自校验（提高假阳率、降低校验增益）同时改善跨家族校验[22](https://arxiv.org/abs/2512.02304)。对强后训练模型（Qwen3、DeepSeek），自校验增益可忽略[22]。这挑战了"自校验随模型强度改善"的假设——更强的模型成为更差的自校验器，却是更好的跨家族校验器。

**候选锚定。** 同一模型盲测可靠自校验（0.96 区分度）但看到自己候选就失败（0.06），且 self-play 膨胀通过率至 0.94 而真实准确率停在 0.20[9]。障碍是候选锚定而非模型能力；去锚定把假阳率从 0.719 压到 0.012[9]。

**自校验被系统性过度使用。** 在四个模型、四个数学基准上，85-95% 的复查是确认性而非纠正性的，且反思频率反直觉地在简单问题上更高——校验在最不可能出错处被触发[23](https://arxiv.org/abs/2602.03485)。这浪费推理预算（40-58% 的反思步骤是复查）。一个测试时的 Experience-Driven Suppression 把推理长度降约 9% 而保持准确率，但 RL 奖励设计本身是否导致过度使用仍是开放问题[23]。

**外部验证器分布漂移。** 外部奖励模型分数与真实值的相关性在后训练后从 44.9 降到 37.5，导致外部验证器测试时方法（best-of-N、beam search、DVTS）在后训练模型上不如简单多数投票[24](https://arxiv.org/abs/2506.01369)。这是驱动自校验的强负面结果：验证器必须与生成器共训以保持同分布，也支持了"校验信号必须在当前策略在线分布上训练"的发现——离线校验数据（来自遥远策略）保留问题求解但使校验准确率崩溃[12]，V1-PairRL 显示协同进化（在线、同迭代）一致优于非协同进化（离线）基线[8]。

**自校验天花板。** Soft-SVeRL 显示稳定后的自校验达 77.0 IFEval，而外部验证器达 84-85；37 模型研究显示强后训练模型自校验增益可忽略[7][22]。是否存在自校验相对外部验证的根本天花板，是悬而未决的。

**提示式自校验在硬域不可靠。** GPT-4 自我批评在三个推理/规划任务的 3/4 域上使性能低于单猜基线，因为堆叠校验错误复合（假阴拒绝正确、假阳接受错误、误导性批评偏置未来猜测）[25](https://arxiv.org/abs/2402.08115)。一个健全的外部验证器恢复性能，而仅用健全验证器重采样就匹配或超过批评反馈[25]。这挑战了自奖励与提示式自校验在硬域的乐观。

**环境接地与混合自校验。** 在有确定性可执行 oracle 的代码域，自校验可以是混合的：模型自生成校验产物（测试用例）但把判断委托给 oracle（执行）[26](https://arxiv.org/abs/2506.11442)。ReVeal 通过 Turn-Aware PPO 共进化生成与测试用例生成，把测试用例准确率从约 50% 提到约 90%，正确→错误退化近乎为零（0.18%），且测试时扩展超出训练范围（训练 3 轮、推理 19 轮）[26]。这种混合回避了锚定失败，因为由 oracle 而非模型判断[26]。环境接地的自校验用对结果监督的校准 bonus 修正信用分配错配：反思基于观察到的具体环境反馈，校准 bonus（对比反思与实际结果）纠正使朴素反思 RL 失败的错配[27](https://arxiv.org/abs/2606.14211)。

**校验编排作为正交层。** Selective Strong Verification（SSV）把校验器当作固定黑盒 oracle，决定何时信任廉价（弱）检查、何时升级到昂贵（强）检查，由弱校验器的校准与锐度的双阈值最优策略支配[28](https://arxiv.org/abs/2602.17633)。这不是自校验（校验器外部且固定）也不是 RL（无策略梯度），但回答了"校验何时值得"：弱校验器的价值由其校准与锐度决定，SSV 在弱校验器锐利时以减少 46% 强校验负载达到近 oracle 准确率[28]。

## 开放问题

**生成器能否自身充当过程级校验器。** TANGO 用独立校验器；SEVA 用单一智能体但用于事实归因而非推理；GenRM 允许共训但评估的是 best-of-N 而非闭环 RL。真自校验（同模型、闭环 RL、过程级）是否可行，PAG 与 CoVerRL 给出正面证据，但始终需要外部真实奖励训练[6][13]。

**协同进化是否会在一轮后停滞。** STV 阐述了协同进化愿景（更好校验器使更好生成器使更好校验器）但只演示一个 ViL 迭代；CoVerRL 的双向自举同样只展示有限轮次[10][13]。闭环协同进化是真停滞还是工程上可续，未解。

**自校验相对外部验证的根本天花板。** Soft-SVeRL 的 77.0 vs 84-85 与 37 模型研究的强模型零增益共同暗示存在天花板，但都来自特定设定[7][22]。天花板是根本的还是可突破的，未解。

**自校验能否从零自举。** PSRLM 的自奖励只在 PRM/MCTS/GPT-o1 初始化后成立；PAG 训练时需外部真实校验器；ReVeal 依赖执行 oracle[2][6][26]。完全无外部冷启动的自举是否可能，未解。

**如何防止自生奖励的奖励黑客与长度偏置。** Self-Rewarding 的长度偏置、Meta-Rewarding 的分数饱和、always-yes 崩溃、Safe Bet 崩溃、共识陷阱是不同来源的失败[1][3][7][8][13]。过程分解、结构化奖励、去锚定、稀疏阈值分别缓解其一，但统一防护未解。

**自校验可靠性是否随能力 scale。** 负面结果来自单一模型家族（GPT-4）的提示式自我批评，而自奖励显示改善但带长度偏置[25][1]。可靠性随能力 scale 还是复合校验错误在 scale 上持续，未解。

## 结语

自校验不是一个单一机制，而是一组围绕"验证信号来源"组织、各有特征性崩溃与必须的结构性防护的路线。真自校验的核心张力是：模型既是生成者又是判断者，因此其偏置（self-enhancement、候选锚定、长度偏置、always-yes）会渗入信号；协同进化路线把判断移到独立模型以缓解偏置，却引入合谋与分布漂移；无判断路线用计算回避判断，却引入代理不精确。生成-校验不对称——校验更易学、训练校验反哺生成、但信号须在线——是贯穿各路线的因果线，也解释了为什么外部验证器会在后训练后失效。该领域的前沿不在某条路线的局部改进，而在几个悬而未决的领域级问题：协同进化是否真停滞、自校验天花板是否根本、自举是否可能无外部冷启动、以及可靠性是否随 scale。

## References

1. Weizhe Yuan, Richard Yuanzhe Pang, Kyunghyun Cho, Xian Li, Sainbayar Sukhbaatar, Jing Xu, Jason Weston “Self-Rewarding Language Models.” 2024 arXiv 2401.10020; https://arxiv.org/abs/2401.10020
2. Shimao Zhang, Xiao Liu, Xin Zhang, Junxiao Liu, Zheheng Luo, Shujian Huang, Yeyun Gong “Process-based Self-Rewarding Language Models.” 2025 arXiv 2503.03746; https://arxiv.org/abs/2503.03746
3. Tianhao Wu, Weizhe Yuan, Olga Golovneva, Jing Xu, Yuandong Tian, Jiantao Jiao, Jason Weston, Sainbayar Sukhbaatar “Meta-Rewarding Language Models: Self-Improving Alignment with LLM-as-a-Meta-Judge.” 2024 arXiv 2407.19594; https://arxiv.org/abs/2407.19594
4. Wenkai Yang, Weijie Liu, Ruobing Xie, Yiju Guo, Lulu Wu, Saiyong Yang, Yankai Lin “LaSeR: Reinforcement Learning with Last-Token Self-Rewarding.” 2025 arXiv 2510.14943; https://arxiv.org/abs/2510.14943
5. Lunjun Zhang, Arian Hosseini, Hritik Bansal, Mehran Kazemi, Aviral Kumar, Rishabh Agarwal “Generative Verifiers: Reward Modeling as Next-Token Prediction.” 2024 arXiv 2408.15240; https://arxiv.org/abs/2408.15240
6. Yuhua Jiang, Yuwen Xiong, Yufeng Yuan, Chao Xin, Wenyuan Xu, Yu Yue, Qianchuan Zhao, Lin Yan “PAG: Multi-Turn Reinforced LLM Self-Correction with Policy as Generative Verifier.” 2025 arXiv 2506.10406; https://arxiv.org/abs/2506.10406
7. Saurabh Dash, Pierre Clavier, John Dang, Matthias Galle, Marzieh Fadaee, Ahmet Üstün, Beyza Ermis “Soft-SVeRL: Self-Verified Reinforcement Learning with Soft Rewards.” 2026 arXiv 2605.28561; https://arxiv.org/abs/2605.28561
8. Harman Singh, Xiuyu Li, Kusha Sareen, Monishwaran Maheswaran, Sijun Tan, Xiaoxia Wu, Junxiong Wang, Alpay Ariyak, Qingyang Wu, Samir Khaki, Rishabh Tiwari, Long Lian, Yucheng Lu, Boyi Li, Alane Suhr, Ben Athiwaratkun, Kurt Keutzer “$V\_1$: Unifying Generation and Self-Verification for Parallel Reasoners.” 2026 arXiv 2603.04304; https://arxiv.org/abs/2603.04304
9. Chenyu Zhou “More Convincing, Not More Correct: Self-Play Reward Hacking of Reference-Free LLM Judges.” 2026 arXiv 2607.05904; https://arxiv.org/abs/2607.05904
10. Chen Henry Wu, Aditi Raghunathan “Self-Trained Verification for Training- and Test-Time Self-Improvement.” 2026 arXiv 2605.30290; https://arxiv.org/abs/2605.30290
11. Yuxin Chen, Yu Wang, Yi Zhang, Ziang Ye, Zhengzhou Cai, Yaorui Shi, Qi Gu, Hui Su, Xunliang Cai, Xiang Wang, An Zhang, Tat-Seng Chua “Learning to Self-Verify Makes Language Models Better Reasoners.” 2026 arXiv 2602.07594; https://arxiv.org/abs/2602.07594
12. Xiaoyuan Liu, Tian Liang, Zhiwei He, Jiahao Xu, Wenxuan Wang, Pinjia He, Zhaopeng Tu, Haitao Mi, Dong Yu “Trust, But Verify: A Self-Verification Approach to Reinforcement Learning with Verifiable Rewards.” 2025 arXiv 2505.13445; https://arxiv.org/abs/2505.13445
13. Teng Pan, Yuchen Yan, Zixuan Wang, Ruiqing Zhang, Gaiyang Han, Wanqi Zhang, Weiming Lu, Jun Xiao, Yongliang Shen “CoVerRL: Breaking the Consensus Trap in Label-Free Reasoning via Generator-Verifier Co-Evolution.” 2026 arXiv 2603.17775; https://arxiv.org/abs/2603.17775
14. Aojie Yuan, Yi Nian, Haiyue Zhang, Zijian Su, Yue Zhao “SEVA: Self-Evolving Verification Agent with Process Reward for Fact Attribution.” 2026 arXiv 2606.29713; https://arxiv.org/abs/2606.29713
15. Kaiwen Zha, Zhengqi Gao, Maohao Shen, Zhang-Wei Hong, Duane S. Boning, Dina Katabi “RL Tango: Reinforcing Generator and Verifier Together for Language Reasoning.” 2025 arXiv 2505.15034; https://arxiv.org/abs/2505.15034
16. Jiaqi Chen, Bang Zhang, Ruotian Ma, Peisong Wang, Xiaodan Liang, Zhaopeng Tu, Xiaolong Li, Kwan-Yee K. Wong “SPC: Evolving Self-Play Critic via Adversarial Games for LLM Reasoning.” 2025 arXiv 2504.19162; https://arxiv.org/abs/2504.19162
17. Jiazheng Zhang, Ziche Fu, Zhiheng Xi, Wenqing Jing, Mingxu Chai, Wei He, Guoqiang Zhang, Chenghao Fan, Chenxin An, Wenxiang Chen, Zhicheng Liu, Haojie Pan, Dingwei Zhu, Tao Gui, Qi Zhang, Xuanjing Huang “AgentV-RL: Scaling Reward Modeling with Agentic Verifier.” 2026 arXiv 2604.16004; https://arxiv.org/abs/2604.16004
18. Hunter Lightman, Vineet Kosaraju, Yura Burda, Harri Edwards, Bowen Baker, Teddy Lee, Jan Leike, John Schulman, Ilya Sutskever, Karl Cobbe “Let's Verify Step by Step.” 2023 arXiv 2305.20050; https://arxiv.org/abs/2305.20050
19. Congming Zheng, Jiachen Zhu, Zhuoying Ou, Yuxiang Chen, Kangning Zhang, Rong Shan, Zeyu Zheng, Mengyue Yang, Jianghao Lin, Yong Yu, Weinan Zhang “A Survey of Process Reward Models: From Outcome Signals to Process Supervisions for Large Language Models.” 2025 arXiv 2510.08049; https://arxiv.org/abs/2510.08049
20. Xiangxin Zhou, Zichen Liu, Anya Sims, Haonan Wang, Tianyu Pang, Chongxuan Li, Liang Wang, Min Lin, Chao Du “Reinforcing General Reasoning without Verifiers.” 2025 arXiv 2505.21493; https://arxiv.org/abs/2505.21493
21. Wei Liu, Siya Qi, Xinyu Wang, Chen Qian, Yali Du, Yulan He “NOVER: Incentive Training for Language Models via Verifier-Free Reinforcement Learning.” 2025 arXiv 2505.16022; https://arxiv.org/abs/2505.16022
22. Jack Lu, Ryan Teehan, Jinran Jin, Mengye Ren “When Does Verification Pay Off? A Closer Look at LLMs as Solution Verifiers.” 2025 arXiv 2512.02304; https://arxiv.org/abs/2512.02304
23. Quanyu Long, Kai Jie Jiang, Jianda Chen, Xu Guo, Leilei Gan, Wenya Wang “Self-Verification Dilemma: Experience-Driven Suppression of Overused Checking in LLM Reasoning.” 2026 arXiv 2602.03485; https://arxiv.org/abs/2602.03485
24. Fuxiang Zhang, Jiacheng Xu, Chaojie Wang, Ce Cui, Yang Liu, Bo An “Incentivizing LLMs to Self-Verify Their Answers.” 2025 arXiv 2506.01369; https://arxiv.org/abs/2506.01369
25. Kaya Stechly, Karthik Valmeekam, Subbarao Kambhampati “On the Self-Verification Limitations of Large Language Models on Reasoning and Planning Tasks.” 2024 arXiv 2402.08115; https://arxiv.org/abs/2402.08115
26. Yiyang Jin, Kunzhao Xu, Hang Li, Xueting Han, Yanmin Zhou, Cheng Li, Jing Bai “ReVeal: Self-Evolving Code Agents via Reliable Self-Verification.” 2025 arXiv 2506.11442; https://arxiv.org/abs/2506.11442
27. Yinglun Zhu “Closing the Reflection Gap: A Free Calibration Bonus for Agentic RL.” 2026 arXiv 2606.14211; https://arxiv.org/abs/2606.14211
28. Shayan Kiyani, Sima Noorani, George Pappas, Hamed Hassani “When to Trust the Cheap Check: Weak and Strong Verification for Reasoning.” 2026 arXiv 2602.17633; https://arxiv.org/abs/2602.17633
