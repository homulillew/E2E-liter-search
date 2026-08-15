# Agent Search RL 领域的记忆机制：2025–2026 技术路线综述

## 摘要

2025 年起，强化学习训练的搜索智能体确立了「检索-推理交替 rollout + 结果奖励」的基础范式，记忆随之从管线式组件升级为与策略共同学习的核心机制。本报告基于 2025-01 至 2026-08 一手文献的原始来源定向阅读，按作用域梳理四条技术路线：搜索工作记忆与上下文状态管理（显式状态、O(1) 增长、预算感知压缩）、RL 训练的记忆读写操作策略（决策与内容解耦、写入门控、下游奖励校准）、情景与长期记忆的组织-检索-导航（情境坐标、层级金字塔、记忆 MDP），以及自进化搜索智能体的经验记忆管线（自对弈技能记忆、目标导向搜索）。实证证据表明：常数级工作记忆可行，外化记忆状态的跨场景迁移强于权重内化；在记忆决策空间足够大时 RL 记忆策略优于 SFT 蒸馏，蒸馏是有效冷启动；长期记忆的瓶颈在情境化召回，选择性遗忘是系统性弱点；记忆在预算受限、难题、且记忆形式匹配目标决策过程时有效，反之可能有害。三组冲突结论（写时压缩 vs 查询时蒸馏、RL vs SFT、训练小模型 vs 未训练大模型）以条件化表述处理；六个开放问题集中于完全 RL 驱动记忆、压缩-蒸馏折中理论、搜索轨迹基准、情境结构推广、迁移判据与记忆动作信用分配。全部机制级与实验级结论均经原始来源定向阅读与独立 Web 反查核验。

## 领域概览

### 当前问题与研究对象

强化学习（RL）训练的搜索智能体在 2025 年确立了「检索-推理交替 rollout + 结果奖励」的基础范式，其奠基性工作是 [Search-R1](https://arxiv.org/abs/2503.09516)[1]。这类智能体的多轮轨迹天然承载大量状态：当前查询、检索证据、已排除候选、验证状态与推理中间结论。上下文随轮数线性增长、噪声不断累积，使记忆从管线式组件升级为与策略共同学习的核心机制——2025 年下半年起，记忆管理本身开始成为 RL 的动作空间与训练对象。

本报告的范围界定如下：

- **对象**：Agent Search RL 与 Memory 的交叉——搜索历史与工具调用的状态管理、工作记忆与上下文压缩、情景/长时记忆的组织与检索、记忆增强的 RL 训练管线、记忆评估基准；
- **窗口**：2025-01-01 至 2026-08-15 的 arXiv/OpenReview 一手文献；2024 年及以前的工作仅作背景，不作路线证据；
- **排除**：与搜索智能体无关的通用 LLM 记忆研究（如纯对话助手的个性化记忆）。

报告的组织方式：先建立领域概览（研究对象、概念模型与技术路线总览）；随后按四条技术路线展开代表工作；再以横向比较集中处理跨路线、跨范式的对照证据；接着给出最新进展与趋势、六个开放问题与结论；最后说明研究范围与证据边界。

### 领域基本机制与概念模型

[Memory in the Age of AI Agents](https://arxiv.org/abs/2512.13564) 将智能体记忆的动态过程解耦为三个基本过程[2]：**Memory Formation**（从原始经验中提取信息密集知识，涵盖五类操作：语义摘要、知识蒸馏、结构化构建、潜表示与参数内化）、**Memory Evolution**（巩固、更新与遗忘）与 **Memory Retrieval**（四步：时机与意图判断、查询构造、检索策略、检索后处理）。这套操作语言足以描述本领域几乎所有方法，本文沿用。

[Rethinking Memory Mechanisms of Foundation Agents in the Second Half](https://arxiv.org/abs/2602.06052) 按学习信号区分三种记忆策略范式[3]：提示式（检索与聚合逻辑由模板固定）、SFT 式（以人工或蒸馏数据监督微调记忆行为）与 RL 式（把记忆操作暴露给奖励信号）。该综述进一步把 RL 式策略按时间尺度三分：步级记忆决策（如 Memory-R1 的 CRUD 动作）、轨迹级记忆表示（如 MemSearcher 的跨上下文优势传播）与跨回合/多智能体记忆（可迁移经验）。其结构性质判断是：提示式与 SFT 式的共同缺陷是无显式信用分配、训练后固定，RL 式正试图同时克服这两点。

[A Comprehensive Survey on RL-based Agentic Search](https://arxiv.org/abs/2510.16724) 从搜索智能体侧给出镜像定位：把「上下文与记忆管理」列为推理-检索集成功能角色下的子类，指出现有工作限于摘要-清理类早期方法，并把分层记忆（工作/情景/语义）、基于长期效用的 RL 选择性保留-压缩-丢弃、时间推理集成列为未来方向[4]。

### 主要技术路线概览

- **路线 A：搜索工作记忆与上下文状态管理**——把工作记忆/上下文本身建模为策略可显式管理的状态，以显式状态、O(1) 增长、预算感知对抗上下文膨胀；
- **路线 B：RL 训练的记忆读写操作策略**——把「是否写入、写什么、何时删」建模为可学习决策，共同机制是决策与内容解耦、写入门控、下游奖励校准；
- **路线 C：情景与长期记忆的组织、检索与导航**——以正确的情境结构召回长期记忆，对抗记忆稀释与情境坍缩；
- **路线 D：自进化搜索智能体的经验记忆管线**——让经验/技能记忆进入 RL 训练闭环，成为训练时的课程与策略资产。

## 技术路线与代表工作

### 路线 A：搜索工作记忆与上下文状态管理

Search-R1 的 rollout 上下文是 append-only 的检索历史——无任何记忆管理或压缩，长轨迹下上下文膨胀，这是后续记忆工作的共同出发点[1]。本路线的方法共同主张：把工作记忆/上下文本身建模为策略可显式管理的**状态**，并通过接口设计、容量约束与预算感知对抗膨胀。其设计支柱有三：显式状态、O(1) 增长、预算感知。

#### 显式状态与外化状态

[Harness-1](https://arxiv.org/abs/2606.02373) 把记忆外部化为有状态检索界面：策略动作被定义为对工作记忆的编辑（候选池、全文库、重要性标注），而非自由文本追加[5]。其实验证据是本路线最硬的迁移性证据之一：该保留策略在 held-out 新场景上提升 17.0 分，约为同策略权重内化训练的 7.9 分的 2.2 倍；且仅用 4,352 个训练项即达到 Search-R1 需 221,328 项的水平。

#### O(1) 工作区

[IterResearch](https://arxiv.org/abs/2511.07327) 把每轮状态限定为（问题、演化报告、上一轮交互）三元组，实现 O(1) 工作区：报告作为压缩记忆由模型在结构化决策中重构，实验显著优于长上下文方法[6]。[MemSearcher](https://arxiv.org/abs/2511.02805) 则让第 i 轮只接收（问题、记忆 m_{i-1}），读完工具观察后覆写记忆（≤1024 token），同样实现 O(1) 上下文，并优于以原始交互历史为上下文的方法[7]。

#### 交错检索-推理与训练期记忆处理

[Search-R1](https://arxiv.org/abs/2503.09516) 用 PPO/GRPO 训练与检索结果交错的 rollout，并以 retrieved-token 损失掩码保证策略梯度只作用于 LLM 生成 token——模型只学「如何查询与如何基于检索结果推理」，不学检索内容本身[1]。[DeepResearcher](https://arxiv.org/abs/2504.03160) 把同一思想推进到真实动态 Web 环境：GRPO 训练深度研究智能体，其中浏览子智能体承载查询级短期记忆（当前查询的证据链状态）[8]。

#### 压缩与预算感知

[ZipRL](https://arxiv.org/abs/2605.28069) 按检索文本与查询的相关性选择 5 档压缩粒度（相关内容保留、弱相关内容激进压缩），并用 Hindsight Response Replay 缓解稀疏奖励下压缩动作的信用分配问题[9]。[ContextBudget](https://arxiv.org/abs/2604.01664) 把剩余预算显式暴露给策略，并延迟加载观察内容（先整理上下文再见观察），结果优于无预算感知基线[10]。[LongSeeker](https://arxiv.org/abs/2605.05191) 在推理与工具调用之间插入 Context-ReAct 元动作层，以 Skip/Compress/Rollback/Snippet/Delete 五种原子元操作按需编排上下文[11]。

#### 外部化上下文管理组件

[AdaCoM](https://arxiv.org/abs/2605.30785) 把上下文管理剥离为外部可学习组件：冻结 ReAct 智能体 + 小型外部上下文管理器（SFT+GRPO）。其消融显示，去掉 GRPO 训练仅靠 SFT 时性能下降 8.9%，是「RL 记忆策略优于 SFT」在本路线上的直接证据[12]。

本路线的小结：常数级工作记忆在多个独立实现中成立；记忆状态的外化（而非权重内化）带来更强的跨场景迁移；预算感知的压缩优于无条件压缩。本路线的证据边界是：各方法评测于自有环境或 GAIA/BrowseComp 等异构基准，横向数字仅作同方法内部证据，跨方法比较以机制对比为准。

### 路线 B：RL 训练的记忆读写操作策略

写入本身有成本——错误记录会随检索-执行-再写入循环自我传播。实证研究 [MemImpact](https://arxiv.org/abs/2505.16067) 在四个智能体上显示：全量写入（add-all）全面劣于固定记忆（如 CIC-IoT 上 59.90 vs 71.50）[13]。因此本路线把「是否写入、写什么、何时删」本身建模为可学习决策，其共同机制是**决策与内容解耦、写入门控、下游奖励校准**。

#### CRUD 动作空间

[Memory-R1](https://arxiv.org/abs/2508.19828) 用 RL 训练两个策略：Memory Manager 对提取信息选择 ADD/UPDATE/DELETE/NOOP，Answer Agent 对检索到的记忆做 distillation 过滤噪声[14]。[AgeMem](https://arxiv.org/abs/2601.01885) 把长期与短期记忆统一为工具化操作集——LTM 侧 ADD/UPDATE/DELETE、STM 侧 RETRIEVE/SUMMARY/FILTER——以三阶段课程 RL 训练，在 EvoMemBench 的跨回合与 LoCoMo 等评测上全面超越基线[15]。

#### 生成式记忆策略与弃权决策

[Mem-π](https://arxiv.org/abs/2605.21463) 把自适应记忆建模为与下游智能体分离的生成式策略：决策（[GENERATE]/[ABSTAIN] 决策 token）与内容解耦训练。值得注意的证据结构是：阶段一经验蒸馏（无 RL）即与 Memory-R1/MemRL 相当，阶段二 GRPO 进一步拉开差距；消融显示去掉各组件损失 5.2/6.8/4.8 个百分点[16]。这说明「蒸馏是 RL 的有效冷启动」与「RL 增益显著」两个结论同时成立。

#### 奖励设计的精细化

[Mem-α](https://arxiv.org/abs/2509.25911) 把记忆构建形式化为 RL：逐块处理对话流，每块可发出多个写操作维护 core/episodic/semantic 三类记忆，奖励由四部分组成（含信息增益与一致性），学到何时、如何、是否更新的动态权衡[17]。[R²-Mem](https://arxiv.org/abs/2605.13486) 用多维度评分细则引导的评估器加自反思学习者做经验优化[18]。[MemCoE](https://arxiv.org/abs/2605.00702) 则把记忆更新规则当作可优化的自然语言参数，用对比轨迹生成文本梯度迭代精化 guideline（学「如何」更新记忆）[19]。

#### 查询时蒸馏

[DeferMem](https://arxiv.org/abs/2605.22411) 把蒸馏推迟到查询时刻：高召回 segment-link 检索器保持原始消息，DistillPO（RL 偏好优化）训练查询条件证据蒸馏器把噪声候选集转化为忠实自包含证据[20]。其证据在 LongMemEval-S 上：70.00 超过写时压缩的 LightMem 68.64，且运行时 3.1× 更快、记忆操作零商业 API token。该结果与路线 A 各压缩方法的张力在「横向比较」一章处理。

本路线的小结：RL 记忆策略优于 SFT 蒸馏（AdaCoM −8.9%、Mem-π GRPO 增益），但蒸馏是有效的冷启动；无门控的写入是负收益（MemImpact）；门控（ABSTAIN/NOOP）与内容解耦是本路线收敛出的共同设计。

### 路线 C：情景与长期记忆的组织、检索与导航

本路线对抗记忆稀释与情境坍缩。诊断性证据来自 [RaMem](https://arxiv.org/abs/2606.22844)[21]：最强基线在 43.66%（GPT-4.1-mini）/45.88%（Qwen3-8B）/54.14%（Qwen2.5-3B）的样本中把**情境干扰项**（语义相似但情境不兼容的记忆）排第一——语义检索的系统性失败模式。本路线的方法主张：长期记忆的问题主要不在「存」，而在「以正确的情境结构被召回」。

#### 情境坐标与复现

RaMem 的情境复现机制（事件时间/会话时间分离 + 召回条件归纳 + 选择性情境重激活）使 LoCoMo F1 从 39.06 升至 51.66（GPT-4o），验证了情境结构信号的价值[21]。

#### 记忆路径与回溯

[MemSearch-o1](https://arxiv.org/abs/2604.17265) 用 POS 切分的记忆种子（主体/谓词/宾语）与记忆路径回溯修复长轨迹中的记忆稀释[22]。

#### 层级金字塔与导航策略

[NapMem](https://arxiv.org/abs/2607.05794) 构建四级记忆金字塔（原始对话→记忆记录→主题轨道→用户画像，溯源链接），用 GRPO 训练 5 粒度记忆导航策略（4 步预算）[23]。其对照实验是本领域最尖锐的规模证据：RL 训练的 9B 模型平均分 62.74，超过未训练的 397B 变体 59.85，且大幅领先 AgeMem 基线 40.18 与传统记忆系统 Mem0 59.25 / Zep 53.96 / MemOS 49.24。

#### 效用三元组与蒙特卡洛 Q

[MemRL](https://arxiv.org/abs/2601.03192) 在 M-MDP 形式化下让冻结 LLM 经非参数 RL 自我演化：Intent-Experience-Utility 三元组记忆 + 两阶段检索 + 蒙特卡洛 Q 更新，不修改模型权重[24]。

#### 主题文档与写时巩固的限制

[Infini Memory](https://arxiv.org/abs/2606.10677) 用主题文档 + CURRENT 缓冲区的写时巩固维护持久记忆；其写时巩固在选择性遗忘多跳任务（FC-MH）上从 81% 骤降至 35%，暴露写时信息损失的结构性限制[25]。

#### 记忆 MDP 控制

[MemCon](https://arxiv.org/abs/2607.13591) 把记忆调用决策建模为 Memory MDP：状态融合任务进度与记忆状态信号，动作是带参数的记忆操作（Retrieve/PlanIn 等），UCB 平衡探索-利用[26]。

#### 认知科学框架

[Episodic Memory 立场论文](https://arxiv.org/abs/2502.06975) 主张把认知科学情景记忆的五性质组合（长期存储、显式推理、单次学习、实例级内容、时间结构）系统化迁移到 LLM 智能体，并以系统 1/2 交互（CLS）理论框架组织记忆与推理的交互[27]。

本路线的崩溃点证据：选择性遗忘/修订是系统性弱点。[MemoryAgentBench](https://arxiv.org/abs/2507.05257) 的 FC-MH 任务使长上下文智能体降至 2-7 分、全体方法接近随机[28]；EvoMemBench 的 Finding 2 确认记忆方法「擅长保留、不擅长修订」[29]。这与 Infini Memory 的 81→35 一致，构成本领域最明确的系统边界。

### 路线 D：自进化搜索智能体的经验记忆管线

本路线回答经验/技能记忆如何进入 RL 训练闭环，把记忆从「查询时的状态」升级为「训练时的课程与策略资产」。

#### 自对弈与技能记忆

[SESA](https://arxiv.org/abs/2607.29468) 在零外部问题集的自对弈框架上叠加非参数技能记忆：proposer 生成搜索问题、solver 用固定检索工具作答，frontier shaping 引导挑战者生成难度匹配的问题；三阶段训练（solver→skills→transfer）使技能记忆在 4 个数据集上迁移[30]。

#### 目标导向搜索 vs 压缩

[SUMER](https://arxiv.org/abs/2511.21726) 用 RL 训练智能体在多会话对话记忆库上做目标导向记忆搜索（search_memory 多轮交互 + submit_answer），不做显式 CRUD[31]。其对照实验构成「横向比较」一章第一个冲突的核心：目标导向搜索 J 66.79 约为压缩式管理 MemMachine 33.70 的 2 倍。

#### 理论基础

[Agentic Transformers](https://arxiv.org/abs/2606.00183) 证明：在隐藏 k 叉树的风格化交互搜索环境中（仅在到达目标时获得正奖励），策略梯度 + 深度课程可以**证明性地**诱导 Transformer 学习 DFS 搜索策略；token 间互信息与 Transformer 表达能力是充分条件[32]。这为「稀疏终端奖励足以学出结构化搜索行为」提供了本领域唯一的理论保证。

本路线的小结：压缩式管理与目标导向搜索之间存在张力（SUMER vs 路线 A/路线 C 各压缩方法）；理论结果目前限定于风格化树搜索环境；自进化管线在真实 Web 搜索上的规模化验证仍缺。

## 横向比较

本章集中跨路线与跨范式的对照证据。对冲突结论的处理方式是**条件化表述**：在缺乏同条件可比实验时，不裁决任何一方，只精确陈述两面的证据与适用条件。

### 评估与实证：记忆何时有效、何时有害

#### 能力分解基准：MemoryAgentBench

[MemoryAgentBench](https://arxiv.org/abs/2507.05257) 定义四能力：Accurate Retrieval（AR）、Test-Time Learning（TTL）、Long-Range Understanding（LRU）与 Selective Forgetting（SF，基于 MQUAKE 反事实编辑对的 6K-262K 上下文单跳/多跳）[28]。其系统性发现[28]：长上下文智能体总体最强（Claude-3.7-Sonnet 49.6、GPT-4o 48.8）；商业记忆系统普遍较弱（Mem0 21.1、Cognee 20.6、Zep 24.0）；结构增强 RAG（RAPTOR/GraphRAG/MemoRAG 23.4-30.9）整体弱于简单 RAG（BM25 41.5）——结构复杂化并不自动带来记忆能力。

#### 自进化双轴基准：EvoMemBench

[EvoMemBench](https://arxiv.org/abs/2605.18421) 以六数据集双轴矩阵（回合内/跨回合 × 知识/执行）给出 8 条 Finding，其中对本报告最重要的几条[29]：

- **预算效应**：预算受限时记忆增益最大——16K 时最佳记忆方法相对无记忆基线 +14.5 分；128K 时若干方法反而低于基线。
- **难度效应**：记忆帮助难题、损害易题——CrossEp-Know Easy 上无记忆 52.1 > 最佳记忆 50.0；Hard 上无记忆 0.0，记忆方法 ACE 达 13.0。
- **执行状态风险**：压缩执行状态有风险（MemAgent/MemoBrain 低于基线）；瓶颈是形成可复用知识，而非存储更多信息。
- **域特异性**：记忆形式有效性域相关——Tool Using 最佳是检索增强记忆、Web Search 最佳是通用长期记忆（证据与验证习惯的累积）、Embodied 最佳是程序性记忆。
- **迁移条件**：跨环境迁移取决于记忆是否匹配目标决策过程。

#### 控制变量实证：MemImpact

[MemImpact](https://arxiv.org/abs/2505.16067) 在四个智能体、多数据集上系统测量记忆管理的收益结构[13]：

- **添加**：全量写入劣于固定记忆（如 CIC-IoT 59.90 vs 71.50）；仅 300 条轨迹微调评估器（C3）即逼近人工严格评估水平。
- **删除**：严格评估器下的历史式删除（按过去检索的平均未来执行效用删除低质记录）提升性能（EHRAgent 38.67→42.06、CIC-IoT 85.40→89.60），甚至超过误差自由基线；周期性删除以小代价大幅压缩记忆。
- **错误传播**：错误记录随检索-执行-再写入循环自我传播；经验跟随属性与错位经验回放（misaligned experience replay）被刻画为经验复用的两大风险源。

实证小结：记忆的有效性边界可操作化为三个条件——预算受限时、难题上、且记忆形式匹配目标决策过程时有效；上下文充足、易题、压缩执行状态、跨环境迁移不匹配时可能有害。

### 写时压缩 vs 查询时蒸馏

- **支持保留细节/搜索优先**：SUMER 的目标导向搜索 66.79 约为压缩式管理 33.70 的 2 倍[31]；Infini Memory 的写时巩固在 FC-MH 上 81→35[25]；EvoMemBench 显示执行状态任务上压缩有害、程序性记忆有益[29]。
- **支持写时压缩/按需蒸馏**：DeferMem 的查询时蒸馏 70.00 超过写时压缩 LightMem 68.64，且 3.1× 更快[20]；MemSearcher/IterResearch 的 O(1) 工作区均依赖写时压缩。
- **条件化结论**：证据密集型任务与执行状态追踪宜保留细节；访问成本敏感且可再访问的任务宜推迟蒸馏。DeferMem 的查询时蒸馏同时满足「保留细节」与「访问高效」，可能指向两者折中的可行解，但该结论目前仅有单边证据（DeferMem 自身评测），尚未被独立复现。

### RL 记忆策略 vs SFT 蒸馏

AdaCoM（无 GRPO −8.9%）[12]与 Mem-π（GRPO 阶段拉开差距、消融损失 5.2/6.8/4.8 个百分点）[16]显示 RL 增益显著；但 Mem-π 阶段一纯蒸馏已与 Memory-R1/MemRL 相当。两派证据在「蒸馏是 RL 的有效冷启动」上一致；RL 的增益大小依赖基线的提示/SFT 强度，因此不宣称「RL 在一切条件下优于 SFT」，而表述为「在记忆决策空间足够大、写入门控与信用分配是主要瓶颈时，RL 增益显著」。

### 训练小模型 vs 未训练大模型

NapMem-9B（RL 导航）62.74 > NapMem-397B 59.85 支持「训练策略优先于模型规模」[23]；但 EvoMemBench 与 MemoryAgentBench 显示强长上下文模型（Gemini-3-Flash、GPT-5-mini、Claude-3.7 等）在预算充足时保持竞争力[29]。条件化结论：预算受限与结构化管理需求强时训练策略优先；预算充足时原生长上下文是强基线。

## 最新进展与趋势

[Memory in the Age of AI Agents](https://arxiv.org/abs/2512.13564) 提出本领域的演化三阶段[2]：**RL-free**（提示与启发式规则覆盖全部生命周期）、**RL-assisted**（RL 只覆盖生命周期子集——如 Mem-α 自动化了写入但检索仍手工、MemSearcher 只覆盖短期工作记忆）、**fully RL-driven**（形成-演化-检索全周期联合学习）。其断言是：截至该综述，完全 RL 驱动的记忆系统**尚不存在**。这一断言构成「开放问题」一章清单的起点。

需要说明的是：三篇综述的收录窗口均未覆盖 2026 年出现的记忆 RL 方法集群（Mem-π、NapMem、AgeMem、DeferMem、RaMem 等），上文技术路线章节的路线证据即构成「综述滞后于前沿」的演进记录。

## 开放问题

1. **完全 RL 驱动的记忆系统尚不存在**。现有方法只覆盖生命周期子集，端到端联合学习形成-演化-检索全周期是否可行未知[2]。
2. **写时压缩与查询时访问的最优折中缺乏统一理论框架**。目前只有方法级的点证据（DeferMem vs LightMem、SUMER vs MemMachine），没有刻画「何时压缩、何时保留、何时查询时蒸馏」的决策理论[20]。
3. **搜索智能体轨迹的专门记忆基准缺失**。现有基准以对话/任务执行为主（MemoryAgentBench 四能力、EvoMemBench Web 子集仅约 270 样本且以跨回合经验复用为主），「检索-浏览-答案」轨迹的记忆能力分解（查询历史、证据累积、候选取舍、验证状态）无标准化评测[29]。
4. **情境坍缩与记忆稀释的解法尚未推广到搜索轨迹**。RaMem 的情境坐标与 MemSearch-o1 的记忆路径均在对话/单查询场景验证；搜索轨迹的情境结构（查询演化链、证据可信度、时间敏感信息）如何定义、能否并入 RL 训练的记忆策略，仍是空白[21]。
5. **记忆策略的跨环境迁移判别准则未知**。迁移取决于记忆是否匹配目标决策过程（工具域正迁移稳定、具身域中性或负向），但可迁移性的先验判据缺失，目前只能靠实验试错[29]。
6. **记忆写/删动作的长期效用估计仍依赖启发式**。MemRL 用蒙特卡洛 Q、MemImpact 用历史平均效用阈值、AgeMem/Mem-α 用任务奖励回传，而写删的正确性常在数十步或数回合后才显现；Agentic Transformers 的证明仅覆盖搜索策略而非记忆动作。记忆动作的信用分配尚无理论保证或系统性消融[24]。

## 结论

**领域状态**。记忆已成为 RL 搜索智能体的核心可学习机制：从 append-only 上下文的 Search-R1 基线出发，领域在两年内走过了外化状态、O(1) 工作区、预算感知压缩、写入门控、情境坐标、记忆导航策略到自进化经验管线的演进路径。但完全 RL 驱动的记忆系统——形成、演化、检索全周期联合学习——尚不存在。

**四条路线的核心结论**。工作记忆层面，常数级上下文在多个独立实现中成立，记忆状态外化带来更强跨场景迁移，预算感知压缩优于无条件压缩。读写策略层面，RL 优于 SFT 蒸馏（在决策空间足够大、门控与信用分配是瓶颈时），蒸馏是有效冷启动，无门控写入是负收益。长期记忆层面，瓶颈在情境化召回而非存储容量，选择性遗忘与修订是系统性弱点。经验管线层面，压缩式管理与目标导向搜索存在张力，稀疏终端奖励加课程可证明诱导结构化搜索。

**有效性边界**。记忆在预算受限时、难题上、且记忆形式匹配目标决策过程时有效；上下文充足、易题、压缩执行状态、跨环境迁移不匹配时可能有害。

**冲突的处理**。三组冲突——写时压缩 vs 查询时蒸馏、RL vs SFT、训练小模型 vs 未训练大模型——均以条件化表述处理：证据密集型与执行状态追踪宜保留细节，访问成本敏感宜推迟蒸馏；预算受限宜训练策略，预算充足时原生长上下文是强基线。

**开放问题**。六个开放问题（见「开放问题」一章）构成该领域下一阶段的技术议程：完全 RL 驱动记忆、压缩-蒸馏折中理论、搜索轨迹基准、情境结构推广、迁移判据与记忆动作信用分配。

以上结论以 2025-01 至 2026-08 一手文献的原始来源定向阅读为界，经独立 Web 反查交叉核验；多数 2026 年工作为 arXiv 预印本，未经同行评审。

## 研究范围与证据说明

**证据纪律**：所有代表性方法的机制级与实验级结论均来自对原始来源方法章节与实验章节的定向阅读；数字与条件（模型/基线/数据/预算）随文保留。本报告不提供超出所读原始来源的新实验，所有判断以一手证据为界。

**前沿窗口核验**：除文献数据库检索外，以原生 Web 独立反查对 2025-2026 前沿窗口做交叉核验，并对数据库未覆盖的候选做身份核验——例如 Search-R1 的 arXiv 身份 2503.09516 经独立核验确认，纠正了检索元数据中的一处错误身份[1]。本报告引用的最晚出版文献集中在 2026-06 至 2026-07（RaMem 2026-06-22、NapMem 2026-07-07、MemCon 2026-07-15、SESA 2026-07-31），覆盖调研窗口末段。

本报告所引用的全部代表性方法均完成了对原始来源方法章节与实验章节的定向阅读，未发现影响结论的过程性缺陷；前沿窗口经独立 Web 反查交叉核验（见上文「前沿窗口核验」）。

**已知边界**：

- 多数 2026 年工作为 arXiv 预印本，未经同行评审；跨方法比较受各自评测协议差异限制；
- 基准评测域以对话/文档/任务执行为主，搜索轨迹记忆的评测证据薄弱（见开放问题 3）；非英语文献与工业闭源系统不在本报告范围；
- 本报告不宣称覆盖领域全部工作：未纳入的工作不代表不重要，只代表不在本调研的路线代表性与证据密度取舍之内。

---

*本报告以 2025–2026 年一手文献为界。所有数字与条件均可沿文内引文回查到原始来源对应章节。*

## References

1. Bowen Jin, Hansi Zeng, Zhenrui Yue, Jinsung Yoon, Sercan Arik, Dong Wang, Hamed Zamani, Jiawei Han “Search-R1: Training LLMs to Reason and Leverage Search Engines with Reinforcement Learning.” 2025 arXiv 2503.09516; https://arxiv.org/abs/2503.09516
2. Yuyang Hu, Shichun Liu, Yanwei Yue, Guibin Zhang “Memory in the Age of AI Agents: A Survey — Forms, Functions and Dynamics.” 2025 arXiv 2512.13564; https://arxiv.org/abs/2512.13564
3. Wei-Chieh Huang, Weizhi Zhang, Yueqing Liang, Yuanchen Bei, Yankai Chen, Tao Feng, Xinyu Pan, Zhen Tan, Yu Wang, Tianxin Wei, Shanglin Wu, Ruiyao Xu, Liangwei Yang, Rui Yang, Wooseong Yang, Chin-Yuan Yeh, Hanrong Zhang, Haozhen Zhang, Siqi Zhu, Henry Peng Zou, Wanjia Zhao, Song Wang, Wujiang Xu, Zixuan Ke, Zheng Hui, Dawei Li, Yaozu Wu, Langzhou He, Chen Wang, Xiongxiao Xu, Baixiang Huang, Juntao Tan, Shelby Heinecke, Huan Wang, Caiming Xiong, Ahmed A. Metwally, Jun Yan, Chen-Yu Lee, Hanqing Zeng, Yinglong Xia, Xiaokai Wei, Ali Payani, Yu Wang, Haitong Ma, Wenya Wang, Chenguang Wang, Yu Zhang, Xin Wang, Yongfeng Zhang, Jiaxuan You, Hanghang Tong, Xiao Luo, Xue Liu, Yizhou Sun, Wei Wang, Julian McAuley, James Zou, Jiawei Han, Philip S. Yu, Kai Shu “Rethinking Memory Mechanisms of Foundation Agents in the Second Half: A Survey.” 2026 arXiv 2602.06052; https://arxiv.org/abs/2602.06052
4. Minhua Lin, Zongyu Wu, Zhichao Xu, Hui Liu, Xianfeng Tang, Qi He, Charu Aggarwal, Hui Liu, Xiang Zhang, Suhang Wang “A Comprehensive Survey on Reinforcement Learning-based Agentic Search: Foundations, Roles, Optimizations, Evaluations, and Applications.” 2025 arXiv 2510.16724; https://arxiv.org/abs/2510.16724
5. Pengcheng Jiang, Zhiyi Shi, Kelly Hong, Xueqiang Xu, Jiashuo Sun, Jimeng Sun, Hammad Bashir, Jiawei Han “Harness-1: Reinforcement Learning for Search Agents with State-Externalizing Harnesses.” 2026 arXiv 2606.02373; https://arxiv.org/abs/2606.02373
6. Guoxin Chen, Zile Qiao, Xuanzhong Chen, Donglei Yu, Haotian Xu, Wayne Xin Zhao, Ruihua Song, Wenbiao Yin, Huifeng Yin, Liwen Zhang, Kuan Li, Minpeng Liao, Yong Jiang, Pengjun Xie, Fei Huang, Jingren Zhou “IterResearch: Rethinking Long-Horizon Agents with Interaction Scaling.” 2025 arXiv 2511.07327; https://arxiv.org/abs/2511.07327
7. Qianhao Yuan, Jie Lou, Zichao Li, Jiawei Chen, Yaojie Lu, Hongyu Lin, Le Sun, Debing Zhang, Xianpei Han “MemSearcher: Training LLMs to Reason, Search and Manage Memory via End-to-End Reinforcement Learning.” 2025 arXiv 2511.02805; https://arxiv.org/abs/2511.02805
8. Yuxiang Zheng, Dayuan Fu, Xiangkun Hu, Xiaojie Cai, Lyumanshan Ye, Pengrui Lu, Pengfei Liu “DeepResearcher: Scaling Deep Research via Reinforcement Learning in Real-world Environments.” 2025 arXiv 2504.03160; https://arxiv.org/abs/2504.03160
9. Zhexin Hu, Li Wang, Xiaohan Wang, Jiajun Chai, Xiaojun Guo, Wei Lin, Guojun Yin “ZipRL: Adaptive Multi-Turn Context Compression with Hindsight Response Replay.” 2026 arXiv 2605.28069; https://arxiv.org/abs/2605.28069
10. Yong Wu, YanZhao Zheng, TianZe Xu, ZhenTao Zhang, YuanQiang Yu, JiHuai Zhu, Chao Ma, BinBin Lin, BaoHua Dong, HangCheng Zhu, RuoHui Huang, Gang Yu “ContextBudget: Budget-Aware Context Management for Long-Horizon Search Agents.” 2026 arXiv 2604.01664; https://arxiv.org/abs/2604.01664
11. Yijun Lu, Rui Ye, Yuwen Du, Jiajun Wang, Songhua Liu, Siheng Chen “LongSeeker: Elastic Context Orchestration for Long-Horizon Search Agents.” 2026 arXiv 2605.05191; https://arxiv.org/abs/2605.05191
12. Lu Yi, Runlin Lei, Liuyi Yao, Yuexiang Xie, Yuyang Li, Wenhao Zhang, Zhewei Wei, Yaliang Li, Jian-Yun Nie “Learning Agent-Compatible Context Management for Long-Horizon Tasks.” 2026 arXiv 2605.30785; https://arxiv.org/abs/2605.30785
13. Zidi Xiong, Yuping Lin, Wenya Xie, Pengfei He, Zirui Liu, Jiliang Tang, Himabindu Lakkaraju, Zhen Xiang “How Memory Management Impacts LLM Agents: An Empirical Study of Experience-Following Behavior.” 2025 arXiv 2505.16067; https://arxiv.org/abs/2505.16067
14. Sikuan Yan, Xiufeng Yang, Zuchao Huang, Ercong Nie, Zifeng Ding, Zonggen Li, Xiaowen Ma, Jinhe Bi, Kristian Kersting, Jeff Z. Pan, Hinrich Schütze, Volker Tresp, Yunpu Ma “Memory-R1: Enhancing Large Language Model Agents to Manage and Utilize Memories via Reinforcement Learning.” 2025 arXiv 2508.19828; https://arxiv.org/abs/2508.19828
15. Yi Yu, Liuyi Yao, Yuexiang Xie, Qingquan Tan, Jiaqi Feng, Yaliang Li, Libing Wu “Agentic Memory: Learning Unified Long-Term and Short-Term Memory Management for Large Language Model Agents.” 2026 arXiv 2601.01885; https://arxiv.org/abs/2601.01885
16. Xiaoqiang Wang, Chao Wang, Hadi Nekoei, Christopher Pal, Alexandre Lacoste, Spandana Gella, Bang Liu, Perouz Taslakian “Mem-π: Adaptive Memory through Learning When and What to Generate.” 2026 arXiv 2605.21463; https://arxiv.org/abs/2605.21463
17. Yu Wang, Ryuichi Takanobu, Zhiqi Liang, Yuzhen Mao, Yuanzhe Hu, Julian McAuley, Xiaojian Wu “Mem-{\\\\alpha}: Learning Memory Construction via Reinforcement Learning.” 2025 arXiv 2509.25911; https://arxiv.org/abs/2509.25911
18. Xinyuan Wang, Wenyu Mao, Junkang Wu, Xiang Wang, Xiangnan He “R^2-Mem: Reflective Experience for Memory Search.” 2026 arXiv 2605.13486; https://arxiv.org/abs/2605.13486
19. Derong Xu, Shuochen Liu, Pengfei Luo, Pengyue Jia, Yingyi Zhang, Yi Wen, Yimin Deng, Wenlin Zhang, Enhong Chen, Xiangyu Zhao, Tong Xu “Learning How and What to Memorize: Cognition-Inspired Two-Stage Optimization for Evolving Memory.” 2026 arXiv 2605.00702; https://arxiv.org/abs/2605.00702
20. Jianing Yin, Tan Tang “DeferMem: Query-Time Evidence Distillation via Reinforcement Learning for Long-Term Memory QA.” 2026 arXiv 2605.22411; https://arxiv.org/abs/2605.22411
21. Wei Yang, Bryce Kan, Shixuan Li, Li Li, Yuehan Qin, Jiate Li, Paul Bogdan, Jesse Thomason “RaMem: Contextual Reinstatement for Long-term Agentic Memory.” 2026 arXiv 2606.22844; https://arxiv.org/abs/2606.22844
22. Sheng Zhang, Junyi Li, Yingyi Zhang, Pengyue Jia, Yichao Wang, Xiaowei Qian, Wenlin Zhang, Maolin Wang, Yong Liu, Xiangyu Zhao “MemSearch-o1: Empowering Large Language Models with Reasoning-Aligned Memory Growth in Agentic Search.” 2026 arXiv 2604.17265; https://arxiv.org/abs/2604.17265
23. Yue Xu, Yutao Sun, Yihao Liu, Mengyu Zhou, Jiayi Qiao, Lu Ma, Kai Tang, Wenjie Wang, Xiaoxi Jiang, Guanjun Jiang “From Passive Retrieval to Active Memory Navigation: Learning to Use Memory as a Structured Action Space.” 2026 arXiv 2607.05794; https://arxiv.org/abs/2607.05794
24. Shengtao Zhang, Jiaqian Wang, Ruiwen Zhou, Junwei Liao, Yuchen Feng, Weinan Zhang, Ying Wen, Zhiyu Li, Feiyu Xiong, Yutao Qi, Bo Tang, Muning Wen “MemRL: Self-Evolving Agents via Runtime Reinforcement Learning on Episodic Memory.” 2026 arXiv 2601.03192; https://arxiv.org/abs/2601.03192
25. Suozhao Ji, Baodong Wu, Zehao Wang, Lei Xia, Qingping Li, Ruisong Wang, Wenbo Ding, Zhenhua Zhu, Boxun Li, Guohao Dai, Yu Wang “Infini Memory: Maintainable Topic Documents for Long-Term LLM Agent Memory.” 2026 arXiv 2606.10677; https://arxiv.org/abs/2606.10677
26. Eric Hanchen Jiang, Zhi Zhang, Yuchen Wu, Levina Li, Dong Liu, Xiao Liang, Rui Sun, Yubei Li, Edward Sun, Haozheng Luo, Zhaolu Kang, Aylin Caliskan, Kai-Wei Chang, Ying Nian Wu “Memory as a Controlled Process: Learned Adaptive Memory Management for LLM Agents.” 2026 arXiv 2607.13591; https://arxiv.org/abs/2607.13591
27. Mathis Pink, Qinyuan Wu, Vy Ai Vo, Javier Turek, Jianing Mu, Alexander Huth, Mariya Toneva “Position: Episodic Memory is the Missing Piece for Long-Term LLM Agents.” 2025 arXiv 2502.06975; https://arxiv.org/abs/2502.06975
28. Yuanzhe Hu, Yu Wang, Julian McAuley “Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions.” 2025 arXiv 2507.05257; https://arxiv.org/abs/2507.05257
29. Yuyao Wang, Zhongjian Zhang, Mo Chi, Kaichi Yu, Yuhan Li, Miao Peng, Bing Tong, Cheng Zhang, Yan Zhou, Jia Li “EvoMemBench: Benchmarking Agent Memory from a Self-Evolving Perspective.” 2026 arXiv 2605.18421; https://arxiv.org/abs/2605.18421
30. Zenghuang Fu, Zhaoyang Li, Qiuyuan Ai, Haoyu Wu, Minghui Wu, Chenxu Zhao, Ante Wang, Guannan He, Changwei Wang “Self-Play Meets Skill Evolution: Self-Evolving Search Agents that Pose, Solve, and Remember.” 2026 arXiv 2607.29468; https://arxiv.org/abs/2607.29468
31. Yicong Zheng, Kevin L. McKee, Thomas Miconi, Zacharie Bugaud, Mick van Gelderen, Jed McCaleb “Goal-Directed Search Outperforms Goal-Agnostic Memory Compression in Long-Context Memory Tasks.” 2025 arXiv 2511.21726; https://arxiv.org/abs/2511.21726
32. Tong Yang, Yu Huang, Yingbin Liang, Yuejie Chi “Agentic Transformers Provably Learn to Search via Reinforcement Learning.” 2026 arXiv 2606.00183; https://arxiv.org/abs/2606.00183
