# 搜索智能体强化学习中的信用分配：技术路线与取舍

## 问题：稀疏最终奖励如何归因到搜索动作

当一个大语言模型在多轮交互中一边推理一边调用搜索引擎时，它生成的是一条由文本推理、搜索查询与检索观察交替构成的轨迹。这条轨迹通常很长——从几轮到几十轮工具调用，对应的 token 序列可以跨越数万乃至数十万量级。然而训练时真正能稳定获得的监督信号，往往只有轨迹末尾一个二元或近二元的最终答案正确性。把这一个稀疏信号广播到整条轨迹上，是这一训练范式最自然的做法，也是它最根本的困难所在。

这一困难并非搜索场景独有，但在搜索场景里被放大到一个特定的形态。纯粹的推理强化学习轨迹长度通常在数千到数万 token，而带工具调用的智能体轨迹可以长得多，且每一步的环境反馈（检索到的文档）既非策略生成、也不应计入策略梯度，却会实质改变后续决策可用的信息。由此，搜索智能体的信用分配问题被压缩成一句问话：在一整条以"最终答对/答错"为唯一可靠信号的轨迹里，到底哪一次搜索、哪一段推理真正推进了答案，哪一些只是噪声甚至有害？

围绕这个问题，近两年的工作给出了多条机制迥异的回答。它们共享一个几乎不证自明的起点：检索到的内容不参与策略梯度。无论是 ReSearch[ReSearch](https://arxiv.org/abs/2503.19470) 用 `<result>` 标签注入检索结果并在损失中掩码[1], 还是 Search-R1[Search-R1](https://arxiv.org/abs/2503.09516) 把检索 token 的指示函数置零使外部内容不获得信用[2], 抑或 R-Search[R-Search](https://arxiv.org/abs/2506.04185) 进一步把"外部检索文档"与"模型自行生成的证据段"区分对待、只对前者掩码[3], 都建立在同一共识上——外部信息不应获得信用，信用只能分配给策略自己生成的查询与推理。这一"检索结果掩码"范式是所有后续信用分配方法的共同地基，分歧只在于：在掩码之后，剩下的策略 token 之间，信用又该如何细分。

理解这些路线的差异，需要一个能同时容纳它们的解释视角。

## 解释视角：信用信号的粒度—来源—可计算性

同一条搜索轨迹可以从截然不同的角度被"打分"。一条轨迹可以整体看成一个结果，按它答对与否给一个标量；可以在每一轮工具调用处切开，问这一轮是否推进了答案；可以下探到每一个动作甚至每一个 token，问这一步相对于替代动作贡献了多少；也可以不去追问单条轨迹，而是把一组 rollout 组织成树或图，让分叉处或同状态处的回报差异来反推局部信用。这些做法在三个维度上各有位置：

- **粒度**——信用被分配的单位是轨迹、轮次、步骤、动作，还是 token。
- **来源**——信用信号从哪里来：从最终结果反推、从外部评估器打的过程分、从策略自身对答案的概率变化、从反事实或前缀增益做的因果归因，还是从树/图结构做的子组比较。
- **可计算性**——获得这个信号要付出什么代价：是否需要额外 rollout、是否需要训练独立的价值模型或奖励模型、是否依赖 gold answer 这类训练时才有的特权信息、是否需要可逆的环境重放。

这三个维度并非独立，而是构成一种系统性的取舍。把粒度做细，往往意味着要引入新的信号来源，而新的来源又带来新的计算代价与新的依赖；反过来，最省力的 outcome-only 基线之所以难以超越，恰恰因为它在"来源"上几乎免费——它只读最终结果——却在"粒度"上意外地不全是粗的。下面沿粒度从粗到细展开主要路线，沿途看清每条路线引入了什么来源、付出了什么代价。

## 轨迹级结果反推：outcome-only 基线及其隐式信用

最粗的粒度是轨迹级。ReSearch 与 Search-R1 是这一路线的代表：用 GRPO 以组内平均奖励为基线，把轨迹级优势广播到该轨迹所有生成 token[1][2]。R1-Searcher[R1-Searcher](https://arxiv.org/abs/2503.05592) 在此之上加了一层课程化的奖励塑造——先用检索奖励鼓励模型发起搜索，再切换到答案奖励要求它有效整合检索结果[4]。这些方法都不试图区分轨迹内部的步骤，信用只随最终结果流动。

这条路线之所以仍是难以超越的强锚点，并非因为它在粒度上真的"粗"。一个关键的理论结果指出，GRPO 并非纯粹的轨迹级广播：当一组采样轨迹共享前缀时，GRPO 的优势计算等价于在一棵前缀共享树上为每个共享子轨迹分配一个步骤级奖励，该奖励等于该过程集中所有轨迹结局奖励的 Monte Carlo 均值[5](https://arxiv.org/abs/2509.21154)。也就是说，GRPO 隐式地诱导了一个过程奖励模型，只是这个隐式 PRM 的精细度完全取决于前缀共享的自然出现程度，而非主动设计的步骤边界。在搜索智能体里，工具调用边界未必与文本前缀共享对齐，但只要 rollout 之间存在前缀重叠，GRPO 就已经在悄悄地做某种步骤级信用分配。

这一结论重塑了对 outcome-only 的简单判断。它意味着后续所有"显式步骤信用"的方法，真正要回答的不是"要不要做步骤级信用"，而是"在 GRPO 已经隐式做了某种步骤级信用的前提下，显式地做还能净增益多少"。一个受控实证研究在统一条件下比较了四条路线，发现 outcome 奖励在五个设定中仍有三个取得最高 EM，是稳健的强基线[6](https://arxiv.org/abs/2605.27881)。这构成了对"显式步骤信用必要性"的直接挑战，也是整个领域当前最值得关注的张力之一。

outcome-only 的代价不在计算，而在稳定性与信号质量。Search-R1 的 PPO 与 GRPO 对比显示，GRPO 收敛更快但长时间训练会出现 reward collapse，PPO 更稳定却收敛更慢[2]。CalibAdv[CalibAdv](https://arxiv.org/abs/2604.18235) 进一步诊断出两个具体的失败模式：粗粒度轨迹级优势使"最终答案错误但中间步骤正确"的步骤被错误惩罚——在其 Qwen2.5-7B 实验中这一比例达 43.97%；以及正负优势不平衡导致的训练崩溃[7]。这些失败正是更细粒度路线的动机所在。

## 轮次级：把轨迹切成回合

把粒度从轨迹下移到轮次，是最自然的第一步细化。这一层的方法不再把整条轨迹看成一个整体，而是在每次工具调用处切开，问每一轮是否、以及贡献了多少。

一种做法是直接设计轮次级奖励并把它与结果奖励分离。MT-GRPO[MT-GRPO](https://arxiv.org/abs/2505.11821) 指出已有方法的一个根本缺陷：把轮次奖励与结果奖励先求和再轨迹归一化（$R_i = R_i^O + R_i^T$），会让强结果奖励淹没轮次信号；它的修正是先分别组归一化再组合，保留每轮的独立贡献[8]。这一"先归一化再组合"的原则对任何多信号信用分配都有方法论意义——分离的信号一旦在归一化前混合，较弱的那个就会被抹平。

另一种做法是用模型对答案的概率变化来度量每一轮的进展。IGPO[IGPO](https://arxiv.org/abs/2510.14967) 把每一轮交互后策略生成 ground-truth 答案概率的边际增量作为回合级信息增益奖励 $r_{i,t} = \pi(a \mid q, o_{\le t}) - \pi(a \mid q, o_{\le t-1})$，在 teacher forcing 下计算[9]。它的吸引力在于信号始终有效——即使所有 rollout 都答错也能提供学习信号，直接缓解 GRPO 的 advantage collapse。但用策略自身概率变化作奖励，存在"让模型更确信"而非"真正获取信息"的自我确认偏误风险。

TRACE[TRACE](https://arxiv.org/abs/2607.13988) 把这一"用模型对答案的概率作进展度量"的思路推向长周期：用冻结的参考模型估计前缀对 gold answer 的对数似然，转为对数比状态值 $V(S_k) = \log(d_0 / d_k)$，以 TD 差分 $\delta_k = \log(d_k / d_{k+1})$ 作为回合信用[10]。对数比变换解决了一个微妙问题：相同的原始似然增益在不同接近度下意义不同（从 0.2 到 0.1 移除了一半不确定性，从 5.1 到 5.0 几乎不变），把它归一化为"闭合的初始差距比例"才让信用可比。TRACE 明确针对最多 60 轮的长周期，弥补了多数方法只评估 4–10 轮的空白。

轮次级方法把粒度推进了一层，但"轮次"本身仍是一个较粗的单位——一轮里可能包含多次推理与一次检索，把整轮当成一个信用单位会丢失轮内的结构。更细的路线继续下探。

## 步骤级：过程奖励、势函数与边际增益

把粒度下探到步骤，方法开始分化出几条机制迥异的来源路线。

**外部评估器打过程分**是最直观的一类。CriticSearch[CriticSearch](https://arxiv.org/abs/2511.12159) 用一个冻结的 critique LLM 以回溯视角对每个搜索动作做 Good/Bad 二元判断，转化为回合级优势后与 GRPO 的全局轨迹级优势加权混合[11]。它直接针对 Search-R1 轨迹级广播的粗粒度问题，但 critique 依赖 gold answer 这一特权信息，其判断本身是 LLM-as-judge，可能引入评判偏差。CW-GRPO[CW-GRPO](https://arxiv.org/abs/2604.14267) 把 LLM judge 的评判分解为检索效用与推理正确性两个正交维度的合取门控 $p = u \cdot v$，并用一个有洞察力的非对称设计处理成功与失败轨迹：成功轨迹用温度 softmax 强调关键轮，失败轨迹则用均匀权重——因为失败常因语料或检索器限制而非智能体决策错误，差异化归因会引入虚假监督[12]。这一"失败归因模糊性"论点与主张"失败轨迹中有用步骤仍应获正奖励"的 ABSeeker[ABSeeker](https://arxiv.org/abs/2608.05102) 形成直接对立，哪种更优目前缺乏直接对比。

VPR[VPR](https://arxiv.org/abs/2605.10325) 把"外部评估器"推到一个更强的形式：用符号或算法 oracle 客观检验中间动作，把稀疏终端奖励替换为密集回合级 verifier 奖励 $r_t^{VPR} = \mathcal{V}(s_t, a_t)$[13]。它的理论贡献形式化了长周期信用分配的根本论点——在乘性成功机制下，outcome 奖励的梯度信号随 horizon 指数衰减 $\Theta(T \cdot p^T) \to 0$，而 verifier 奖励线性增长 $\Theta(T)$。但 oracle 的客观可验证性是硬约束：弱 oracle 不仅无益反而有害（其 MCTS $N=100$ 的实验比基线更差），且开放搜索任务中多数动作不可客观验证，适用范围受限。

**势函数奖励塑形**是另一类来源，它把信用定义为某种"进展势"的差分，并借助势函数的理论性质保证不改变最优策略。PiCA[PiCA](https://arxiv.org/abs/2605.09287) 用成功概率的对数作势函数 $\Phi(s_t) = \log f(t)$，步骤奖励即势函数差分 $r_t = \log(1 + g(t))$，其中 $g(t)$ 是相对成功增益[14]。TIPS[TIPS](https://arxiv.org/abs/2603.22293) 与之同源，但 teacher 换成策略自身的冻结滞后快照，定义答案势 $\Phi(S) = \log \sum_m p_\text{teacher}(A^{(m)} \mid S)$，回合级奖励为该轮检索使 teacher 答案置信度的对数增量，并证明它是 segment-level PBRS 项、在原始 outcome 奖励下不改变最优策略[15]。SIOP[SIOP](https://arxiv.org/abs/2605.04984) 把这一思路推广到无 verifier 设定：用 NLI 双向蕴含把自采答案聚类为语义 outcome 模式，以证据支持可靠性做温度校正，使信息势 shaping 在无标准答案的开放任务上可用[16]。这一系列方法的共同代价是：势函数由学习的奖励模型或策略自身概率估计，估计误差会直接污染步骤奖励，且 PBRS 的策略不变性保证依赖势函数定义在状态上，而估计的势未必满足。

**前缀增益与边际贡献**是一类更轻量的步骤信用构造。PRAISE[PRAISE](https://arxiv.org/abs/2604.03675) 在一次线性 rollout 中对每个前缀生成前缀答案并评分，以相邻前缀增益 $r_t^{proc} = \alpha(v_t - v_{t-1})$ 作为步骤信用，一次 rollout 生成 $T+1$ 个样本而无额外推理成本[17]。它提供的是"若在此步停止并回答，结果如何"的前向反事实信号。BiCAA[BiCAA](https://arxiv.org/abs/2608.01321) 则把前向与后向两个信号融合：前向可解性增益 $g_{i,t} = f_{i,t} - f_{i,t-1}$ 度量该轮检索对答案似然的边际提升，后向 hindsight criticality $\omega_{i,t}$ 以 ground-truth 答案为条件事后度量步骤重要性，用非对称加权融合——正增益放大关键步、负增益对关键步减罚而对冗余步重罚，显式抑制冗余搜索[18]。其步级分析显示 $g>0$ 且 $\omega>1$ 的步骤有 78.4% 确属有用，而 $g<0$ 且 $\omega<1$ 的步骤仅 24.3% 有用，实证了双向信号的判别力。

**反事实与溯源**把信用的来源推向更明确的因果归因。ABSeeker 从 ground-truth 答案出发，用一个主动 ReAct 循环回溯恢复连接 query 到 answer 的证据线索集，再对每步用 rubric 评分——发现/验证正确线索加分、错误驳回正确线索扣分——作为步骤奖励[19]。它的奖励分布分析直接量化了 outcome-only 的两大错配：约 10% 的失败轨迹步骤仍发现了有用线索却被零奖励惩罚，约 4% 的成功轨迹步骤含错误却被一奖励强化。STAMP[STAMP](https://arxiv.org/abs/2607.11172) 用引文溯源做信用：把每个被引证的支持文档归因到其最早暴露的步骤，以符号保持的乘性优势调制 $\lambda_{i,m} = 1 + \text{sign}(A_i) \cdot \text{credit}_t$ 注入 GRPO 轨迹级优势，保证每 token 梯度被重缩放但永不符号翻转[20]。它的总信用上界只依赖证据图大小而非轨迹长度，且自称正交于奖励设计——在 outcome、entity、rubric 三种基线上均加性增益。ICA[ICA](https://arxiv.org/abs/2602.10863) 则用反事实证据贡献 $\Delta_e = \hat{P}(R=1 \mid I_e=1) - \hat{P}(R=1 \mid I_e=0)$ 衡量每条证据对结果的影响，聚合到轮次[21]。

反事实路线有一个共同的理论锚点。Counterfactual Shapley Credit Assignment[Counterfactual Shapley](https://arxiv.org/abs/2607.16999) 用模拟器重放保持外生噪声、以 $\phi$-values $= Y - Y^z$ 度量动作因果贡献，并提出五条公理化属性（容许性、功率、常态性、效应缩放、效率），在 Fork MDP 上系统比较四类方法后显示仅 $\phi$-values 满足全部五条[22]。其"技能—运气"分离直接回应搜索智能体里"检索到好文档是运气还是技能"的归属问题。但 $\phi$-values 需要模拟器可逆重放，而搜索的检索环境（web/语料）不可逆重放，方法本身难以直接应用——它提供的是评估现有方法的公理框架，而非可直接部署的算法。这也点出反事实路线在搜索场景的根本瓶颈：真正的反事实估计需要环境可重放，而这正是搜索环境所不具备的。

## 动作级与结构比较：树、图与子组

把粒度再下探到动作，或干脆跳出单条轨迹用结构做比较，是另两条路线。

CAPO[CAPO](https://arxiv.org/abs/2604.18401) 的论点是环境状态只在完整动作完成后才转移，故信用应按动作而非 token 分配：critic 在动作边界估计状态价值，沿动作步时间线用 GAE 计算优势并广播到整个动作单元，配合一个动作感知的策略比 $w_t^{Act} = \exp(\hat{\mu} + (1/\sqrt{L_t}) \sum (z_i - \hat{\mu}))$ 校准不同动作长度[23]。它保留了 token 级梯度计算的兼容性，代价是引入了 critic 的训练与内存开销。

结构比较路线的核心洞察是：如果多条 rollout 共享前缀，分叉处的回报差异就能提供比整条轨迹更细的信用信号，且这种信号几乎免费。GiGPO[GiGPO](https://arxiv.org/abs/2505.10978) 利用这一点，通过锚状态分组跨轨迹识别重复状态，把从同一状态出发的（动作，折扣回报）对聚类为步骤级组做微观相对优势，与 episode 级宏观优势加性组合 $A(a_t) = A^E(\tau_i) + \omega \cdot A^S(a_t)$[24]。锚状态分组用 hashmap 离线查找完成，开销不到迭代时间的 0.002%，无需额外 rollout 或 critic。Tree-GRPO[Tree-GRPO](https://arxiv.org/abs/2509.21240) 把 rollout 显式组织为分支树，证明 intra-tree 组相对优化在二元奖励下等价于步骤级 DPO，且树结构即使仅用 outcome 奖励也能天然构造步骤级过程监督[25]。TreePS-RAG[TreePS-RAG](https://arxiv.org/abs/2601.06922) 把 agentic 步骤建模为 rollout 树的节点，用 Monte Carlo 在后代叶 outcome 上估计步骤价值 $V(n_i) = (1/|L(n_i)|) \sum R_j$，过程优势同时含全局锚与局部锚，并用 Jaccard 剪枝保持探索多样性，成本与 Search-R1 相当[26]。

图方法把"结构"从树推广到更一般的有向图。GDCR[GDCR](https://arxiv.org/abs/2605.29697) 为每个 query 构建训练时实体-关系图，以实体到答案节点的最短路径距离定义图距离贡献分 $c_q(v) = k^{-d_q(v, v^*)}$，据此对每步的新引用实体与新检索实体打分[27]。GraphGPO[GraphGPO](https://arxiv.org/abs/2605.26684) 则把一组 rollout 的所有轨迹聚合为统一的状态转移有向图，用最小代价到目标距离定义步骤奖励，以 per-state 步骤组做组归一化——它是 GiGPO group-in-group 思想的图上推广[28]。图方法的关键价值在于信用可跨轨迹传播：失败轨迹中通向目标的好动作仍获正信用，成功轨迹中通向死胡同的坏动作不被奖励。但状态合并依赖状态等价性判定，LLM 的自然语言状态等价性本质困难，可能合并不足或过度。

结构比较路线有一个共同的脆弱点：局部基线估计的可靠性依赖足够的分支或状态重复。Tree-GRPO 的消融显示 intra-tree 单独在少分支（$N=2$）时训练崩溃，必须与 inter-tree 组合才稳定[25]。GiGPO 的步骤级组在稀疏访问状态上无组可建，信用信号缺失。这是结构路线在"可计算性"维度上的固有代价——它省去了额外 rollout，却把代价转移到了对采样结构丰富度的依赖上。

## 跨路线的实证判断

单篇方法的机制比较终究受限于各自的基座模型、训练数据与超参。真正能重塑方法排名与可比性的，是少数在统一控制下做的交叉验证。

前述受控研究在统一条件下比较 outcome-only（Search-R1）、子组优势（GiGPO）、信息增益（IGPO）与树比较（Tree-GRPO）四条路线，揭示了几个单篇证据难以显现的判断[6]。其一，语料完整性比奖励设计更决定性能：其 Wiki-18 语料缺失约 29.5 万篇支撑文档，导致 3321 个训练实例无法检索金证据，模型靠参数记忆"猜对"产生噪声梯度；补全语料后方法间差异才显现，Search-R1 的排名甚至从第一降到第三。这意味着信用分配方法的对比必须在干净语料上进行，否则差异被语料噪声掩盖。其二，outcome 奖励仍是强基线，GiGPO 的子组优势是可靠的过程信用方法，Tree-GRPO 稳定但天花板低（从不超 45），IGPO 方差最大。其三，过程评估揭示了搜索行为的分化：IGPO 过度搜索（3 轮、冗余高），GiGPO 少搜索高召回，Search-R1 多样探索，Tree-GRPO 居中；且四个方法中有三个训练后召回反而下降，这对"搜索智能体是否真正学到了更好的搜索"构成根本性质疑。

过度搜索是跨多条路线共同关注的副作用。过程奖励为搜索动作提供正信号，却也可能鼓励模型为获取信号而多做不必要的检索。SAAS[SAAS](https://arxiv.org/abs/2605.29796) 通过搜索边界建模把问题分为 NoSearch（参数知识足够）、NeedSearch（必须检索）与 Undetermined，对 NoSearch 零容忍惩罚、对 NeedSearch 仅惩罚超过最小充分搜索数的冗余搜索[29]。R1-Searcher++[R1-Searcher++](https://arxiv.org/abs/2505.17005) 用组统计（检索调用次数的标准差与最小调用数）做组级效率正则化[30]。TRCA[TRCA](https://arxiv.org/abs/2608.16156) 的 Breakthrough 奖励只奖励首次覆盖增量，显式抑制冗余进展[31]。这些方法在粒度上仍多停留在轨迹级调节搜索量，而非步骤级分配信用，但它们处理的冗余搜索问题与信用分配的冗余步骤识别互补。值得注意的是，这些效率正则化方法普遍存在冷启动问题：它们依赖正确轨迹的存在来估计"最小充分搜索数"或"搜索边界"，而早期 RL 成功轨迹稀少时这些估计不可靠——TRCA 直接指出其设置中 85.6% 的训练组无成功轨迹[31]。

跨模型迁移性是另一个被单篇证据低估的维度。多条路线的效果与基座模型容量强相关。"GRPO is Secretly a PRM" 的 $\lambda$-GRPO 在 1.5B 上改进明显、在 1B 上部分 benchmark 退化[5]。受控研究里 IGPO 的方差部分源于基座模型差异：弱基座的 in-context 能力弱致其 logprob 启发式失效[6]。这意味着方法的"有效性"不是一个标量，而是依赖基座容量与任务复杂度的函数。

## 证据边界与开放问题

把上述路线放回粒度—来源—可计算性三角，几条边界变得清晰。

**显式步骤信用的净增益尚未被证明。** outcome-only 基线因 GRPO 前缀共享树隐式提供步骤信用而仍是强锚点，受控研究中 outcome 在多数设定仍最高[6][5]。多数显式步骤方法报告的增益是相对各自基线的，且基座模型、训练数据、检索语料的差异使严格排序困难。这一结论目前主要由一篇受控研究支撑，是多篇一致证据与单篇证据的交界处。

**过程奖励与过度搜索存在根本张力。** 为搜索动作提供密集正信号的方法（IGPO、CriticSearch、各类过程奖励）与抑制冗余搜索的方法（SAAS、R1-Searcher++、TRCA、BiCAA）在动机上指向相反方向：前者要奖励搜索，后者要惩罚多余搜索。BiCAA 的非对称加权与 TRCA 的首次覆盖增量是试图在同一框架内调和两者的尝试，但最优平衡点（如 BiCAA 的 $\alpha=0.25$、TRCA 的 $\lambda=0.8$）仍靠经验调参，缺乏原则化选择。

**长周期场景缺乏合适量尺。** 多数方法只评估 4–10 轮，TRACE 的 60 轮已是较长者。但真正的深度搜索可达数百轮，而 outcome 奖励的梯度信号随 horizon 指数衰减（VPR 的 $\Theta(T \cdot p^T)$）[13]。现有方法在长周期下的信用信号质量大多未经检验。法律搜索场景的 outcome-shaped 分段奖励（含部分信用、效率鼓励、"我不知道"安全档）是介于纯 outcome 与步骤级之间的工程化方案，但仍只在轨迹级塑造，不分解到单步[32](https://arxiv.org/abs/2510.24126)。

**反事实估计的可靠性是瓶颈。** 真正的反事实信用需要环境可逆重放，而搜索环境不可逆[22]。现有反事实方法都在用某种近似绕开这一限制：PRAISE 用"从此步停止回答"的前向截断替代"移除此步"的真反事实[17]，ICA 用二元证据开关的简化反事实[21]，ABSeeker 与 STAMP 用 gold answer 或证据图作训练时特权信息[19][20]。这些近似的可靠性边界尚未被系统刻画。

**信用信号来源的依赖各有代价。** 依赖 gold answer 或特权信息的方法（CriticSearch、TRACE、TIPS、PiCA、ABSeeker、STAMP、EviSD[33](https://arxiv.org/abs/2608.01359)、BiCAA）在训练时可用、推理时不可用，本质是训练辅助而非前向价值估计。依赖 LLM-as-judge 的方法（CriticSearch、CW-GRPO、ICA、ABSeeker）引入评判偏差，CW-GRPO 报告其 judge 达 95% 人类一致率，但剩余 5% 偏差会直接污染信用[12]。依赖独立训练模型的方法（PiCA 的奖励模型、CAPO 的 critic）带来额外训练与内存开销。PAIR[PAIR](https://arxiv.org/abs/2605.17877) 从探针机制层面诊断了一个更深的问题：用 LLM 内部状态做步骤级正确性探针时，hidden-state 探针编码的是"与前缀的信念一致性"而非"接地正确性"，在前序步骤含错误时会奖励错误延续、惩罚修复步骤，恰好反向；它用 attention 特征的结构鲁棒性做修正[34]。这一"信念一致性 vs 接地正确性"区分解释了为何 naive 内部探针在 RL 探索期（前缀常含错误）会失效。

最后，领域的 benchmark 现状本身构成一种证据边界。一篇系统综述指出，智能体信用分配的 benchmark 高度碎片化——web 导航、工具使用、交互式编码、具身、多智能体各用不同 benchmark，"几乎没有两篇智能体信用分配论文用同一个 benchmark，系统比较几乎不可能"[35](https://arxiv.org/abs/2604.09459)。本调研引用的方法中，多跳 QA（HotpotQA、NQ 等）是较共通的设定，但深度搜索 benchmark（BrowseComp、GAIA）与具身/网页任务（ALFWorld、WebShop）之间的横向对比仍受限。GraphGPO、TACO[TACO](https://arxiv.org/abs/2606.30251) 评测在具身或视觉工具场景而非搜索 QA，其向搜索场景的迁移性需验证[28][36]。在解读任何单篇方法的数字时，这一可比性局限都应作为背景保留。

## References

1. Mingyang Chen, Linzhuang Sun, Tianpeng Li, Haoze Sun, Yijie Zhou, Chenzheng Zhu, Haofen Wang, Jeff Z. Pan, Wen Zhang, Huajun Chen, Fan Yang, Zenan Zhou, Weipeng Chen “ReSearch: Learning to Reason with Search for LLMs via Reinforcement Learning.” 2025 arXiv 2503.19470; https://arxiv.org/abs/2503.19470
2. Bowen Jin, Hansi Zeng, Zhenrui Yue, Jinsung Yoon, Sercan Ö. Arık, Dong Wang, Hamed Zamani, Jiawei Han “Search-R1: Training LLMs to Reason and Leverage Search Engines with Reinforcement Learning.” 2025 arXiv 2503.09516; https://arxiv.org/abs/2503.09516
3. Qingfei Zhao, Ruobing Wang, Dingling Xu, Daren Zha, Limin Liu “R-Search: Empowering LLM Reasoning with Search via Multi-Reward Reinforcement Learning.” 2025 arXiv 2506.04185; https://arxiv.org/abs/2506.04185
4. Huatong Song, Jinhao Jiang, Yingqian Min, Jie Chen, Zhipeng Chen, Wayne Xin Zhao, Lei Fang, Ji-Rong Wen “R1-Searcher: Incentivizing the Search Capability in LLMs via Reinforcement Learning.” 2025 arXiv 2503.05592; https://arxiv.org/abs/2503.05592
5. Michael Sullivan “GRPO is Secretly a Process Reward Model.” 2025 arXiv 2509.21154; https://arxiv.org/abs/2509.21154
6. Yibo Zhao, Zichen Ding, Jiayi Wu, Zun Wang, Xiang Li “Retrieval, Reward, and Training Protocols: What Matters in Training Search Agents?.” 2026 arXiv 2605.27881; https://arxiv.org/abs/2605.27881
7. “Negative Advantages Is a Double-Edged Sword: Calibrating advantages in GRPO for Search Agents.” 2026 https://arxiv.org/abs/2604.18235
8. Siliang Zeng, Quan Wei, William Brown, Oana Frunza, Yuriy Nevmyvaka, Mingyi Hong “Reinforcing Multi-Turn Reasoning in LLM Agents via Turn-Level Reward Design.” 2025 arXiv 2505.11821; https://arxiv.org/abs/2505.11821
9. Guoqing Wang, Sunhao Dai, Guangze Ye, Zeyu Gan, Wei Yao, Yong Deng, Xiaofeng Wu, Zhenzhe Ying “Information Gain-based Policy Optimization: A Simple and Effective Approach for Multi-Turn LLM Agents.” 2025 arXiv 2510.14967; https://arxiv.org/abs/2510.14967
10. Leitian Tao, Baolin Peng, Wenlin Yao, Tao Ge, Hao Cheng, Mike Hang Wang, Jianfeng Gao, Sharon Li “TRACE: Turn-level Reward Assignment via Credit Estimation for Long-Horizon Agents.” 2026 arXiv 2607.13988; https://arxiv.org/abs/2607.13988
11. Yaocheng Zhang, Haohuan Huang, Zijun Song, Yuanheng Zhu, Qichao Zhang, Zijie Zhao, Dongbin Zhao “CriticSearch: Fine-Grained Credit Assignment for Search Agents via a Retrospective Critic.” 2025 arXiv 2511.12159; https://arxiv.org/abs/2511.12159
12. Junzhe Wang, Zhiheng Xi, Yajie Yang, Hao Luo, Shihan Dou, Tao Gui, Qi Zhang “Enhancing LLM-based Search Agents via Contribution Weighted Group Relative Policy Optimization.” 2026 arXiv 2604.14267; https://arxiv.org/abs/2604.14267
13. “Verifiable Process Rewards for Agentic Reasoning.” 2026 https://arxiv.org/abs/2605.10325
14. Dongyi Liu, Yifan Niu, Qinwen Wang, Han Xiao, Jia Li “PiCA: Pivot-Based Credit Assignment for Search Agentic Reinforcement Learning.” 2026 arXiv 2605.09287; https://arxiv.org/abs/2605.09287
15. Yutao Xie, Nathaniel Thomas, Nicklas Hansen, Yang Fu, Li Erran Li, Xiaolong Wang “TIPS: Turn-Level Information-Potential Reward Shaping for Search-Augmented LLMs.” 2026 arXiv 2603.22293; https://arxiv.org/abs/2603.22293
16. “Self-Induced Outcome Potential: Turn-Level Credit Assignment for Agents without Verifiers.” 2026 https://arxiv.org/abs/2605.04984
17. Erhan Zhang, Yiqun Chen, Zechun Niu, Wei Yang, Xiaochi Wei, Yan Gao, Yi Wu, Yao Hu, Jiaxin Mao “PRAISE: Prefix-Based Rollout Reuse in Agentic Search Training.” 2026 arXiv 2604.03675; https://arxiv.org/abs/2604.03675
18. Yibin Huang, Bin Xu, Hailong Cao, Conghui Zhu “BiCAA: Bidirectional Credit Assignment for Search-Augmented Agent.” 2026 arXiv 2608.01321; https://arxiv.org/abs/2608.01321
19. Yijun Lu, Rui Ye, Jiajun Wang, Yuwen Du, Tian Jin, Songhua Liu, Siheng Chen “ABSeeker: Training Long-Horizon Search Agents via Answer-Backtracked Credit Assignment.” 2026 arXiv 2608.05102; https://arxiv.org/abs/2608.05102
20. Ke Xu, Han Xu, Xinran Chen, Yuqian Wang, Zhixuan Li, Xiaojian Liu, Changwo Wu, Jianqiang Xia, Yuchen Li “STAMP: Provenance-Guided Credit Assignment for Deep Search Agents.” 2026 arXiv 2607.11172; https://arxiv.org/abs/2607.11172
21. Cong Pang, Xuyu Feng, Yujie Yi, Zixuan Chen, Jiawei Hong, Tiankuo Yao, Nang Yuan, Jiapeng Luo, Lewei Lu, Xin Lou “ICA: Information-Aware Credit Assignment for Visually Grounded Long-Horizon Information-Seeking Agents.” 2026 arXiv 2602.10863; https://arxiv.org/abs/2602.10863
22. Mingxuan Li, Kai-Zhan Lee, Elias Bareinboim “Counterfactual Shapley Credit Assignment.” 2026 arXiv 2607.16999; https://arxiv.org/abs/2607.16999
23. “CAPO: Critic-Guided Action-Aligned Policy Optimization for Advancing LLM Agent Capabilities.” 2026 https://arxiv.org/abs/2604.18401
24. “Group-in-Group Policy Optimization for LLM Agent Training.” 2025 https://arxiv.org/abs/2505.10978
25. “Tree Search for LLM Agent Reinforcement Learning.” 2025 https://arxiv.org/abs/2509.21240
26. “TreePS-RAG: Tree-based Process Supervision for Reinforcement Learning in Agentic RAG.” 2026 https://arxiv.org/abs/2601.06922
27. Yuchen Liu, Yingjie Feng, Lixiong Qin, Jiasi Chen, Jianing Yu, Sheng Gao, Sheng Yang, Weiran Xu “Beyond Trajectory Rewards: Step-level Credit Assignment for Agentic Search via Graph Modeling.” 2026 arXiv 2605.29697; https://arxiv.org/abs/2605.29697
28. Xin Cheng, Shuo He, Lang Feng, HaiYang Xu, Ming Yan, Lei Feng, Bo An “Beyond Trajectory-Level Attribution: Graph-Based Credit Assignment for Agentic Reinforcement Learning.” 2026 arXiv 2605.26684; https://arxiv.org/abs/2605.26684
29. Yunbo Tang, Chengyi Yang, Shiyu Liu, Zhishang Xiang, Zerui Chen, Qinggang Zhang, Jinsong Su “SAAS: Self-Aware Reinforcement Learning for Over-Search Mitigation in Agentic Search.” 2026 arXiv 2605.29796; https://arxiv.org/abs/2605.29796
30. Huatong Song, Jinhao Jiang, Wenqing Tian, Zhipeng Chen, Yuhuan Wu, Jiahao Zhao, Yingqian Min, Wayne Xin Zhao, Lei Fang, Ji-Rong Wen “R1-Searcher++: Incentivizing the Dynamic Knowledge Acquisition of LLMs via Reinforcement Learning.” 2025 arXiv 2505.17005; https://arxiv.org/abs/2505.17005
31. “TRCA: Transition-wise Rubric Credit Assignment for Long-horizon LLM Agents.” 2026 https://arxiv.org/abs/2608.16156
32. Vivek Kalyan, Martin Andrews “Reinforcement Learning for Long-Horizon Multi-Turn Search Agents.” 2025 arXiv 2510.24126; https://arxiv.org/abs/2510.24126
33. “EviSD: Evidence-Conditioned Self-Distillation for Search-Augmented Agents.” 2026 https://arxiv.org/abs/2608.01359
34. Wonjoong Kim, Yeonjun In, Sangwu Park, Dongha Lee, Chanyoung Park “PAIR: Prefix-Aware Internal Reward Model for Multi-Turn Agent Optimization.” 2026 arXiv 2605.17877; https://arxiv.org/abs/2605.17877
35. Chenchen Zhang “From Reasoning to Agentic: Credit Assignment in Reinforcement Learning for Large Language Models.” 2026 arXiv 2604.09459; https://arxiv.org/abs/2604.09459
36. Mingkuan Feng, Jinyang Wu, Hao Gu, Fangrui Lv, Ruihan Jin, Chuyuan Zhang, Zhengqi Wen, Jianhua Tao “TACO: Tool-Augmented Credit Optimization for Agentic Tool Use.” 2026 arXiv 2606.30251; https://arxiv.org/abs/2606.30251
