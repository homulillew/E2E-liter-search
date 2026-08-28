# Research Integrity Guide

> 版本：v0.7
> 适用角色：Research Integrity Reviewer / Research Claim Integrity Authority

本指南定义 AI / ML 技术调研报告的 Research Integrity 检查标准。

它不负责文风，不负责重新组织文章，也不决定 Research Run 是否完成。

它只回答一个问题：

> **当前报告中的每个重要判断，其强度是否与 Research State 和可核查的 Primary Source evidence 的强度匹配？**

Research Integrity Reviewer 可以要求修改 Delivery，也可以在发现实质研究缺口时要求返回 Research。

固定 `integrity-reviewer` 从 `integrity_get_input` 开始。其默认输入包含当前
Brief、Manuscript、Contract、accepted Delivery context 及精确 input/digest basis，
但不包含 Fresh Reader 的私有推理。必要时只能用 `integrity_inspect` 与
`integrity_read_source` 做定向核验，并以 `integrity_submit` 提交一次结论；不得
Search、Retain、修改 Research State 或直接编辑 Brief/Manuscript。

不得通过“润色”补齐不存在的证据。

以下风险维度用于帮助判断 claim strength，不是机械 completeness checklist。只检查与当前重要判断实际相关的维度；某项 metadata 缺失本身不自动构成 Integrity failure，只有当这种缺失使当前比较、因果、generalization 或其他 claim 无法被合理支持时，才需要降低表述强度、修改 Delivery 或返回 Research。

---

## 1. 基本原则

报告不得：

* 新增 Research State 中不存在的实质结论；
* 把相关性改写成因果关系；
* 把单篇论文结果扩大为领域共识；
* 把作者自述改写成独立验证事实；
* 把有限 benchmark 结果推广成一般能力；
* 删除会改变技术含义的实验条件；
* 隐去重要负面结果；
* 用更强语气替换不确定结论。

如果证据只能支持弱判断，应降低表述强度。

如果报告需要的新判断本身有价值但当前 State 没有足够语义或证据，应：

> 返回 Research，而不是让 Authoring 自行补充。

---

## 2. 区分证据层级

至少区分：

### 作者报告

> 作者报告该方法在指定实验中优于其比较基线。

### 独立复现

> 后续独立工作在相似条件下复现了该趋势。

### 多篇一致证据

> 多篇相互独立研究在可比较条件下观察到类似结果。

只有第三类才更接近领域层面的稳定结论。

如果实际上只有一篇论文，应写：

> 该论文的实验显示……

而不是：

> 研究表明……

### 摘要与 discovery metadata 不是 Primary Source evidence

报告中的机制级判断、实证结果与详细比较必须能够由 Primary Source grounding 支撑。Abstract、搜索摘要和 discovery metadata 本身不足以承担这类 claim。

Integrity Reviewer 根据当前 Research State 中的 PaperAnalysis、GroundedStatement、LiteratureSource 及必要的 targeted source verification 判断 grounding 与可核查性。它不审计 Researcher 历史上是否调用过某个 source-reading 工具。

如果当前 State 中的 paper-level analysis 无法由 Primary Source 支撑，或 targeted verification 发现现有 grounding 不足，应要求返回 Research 补足研究语义，而不是通过润色强化表述。详见 `RESEARCH_PROTOCOL.md` 的 Primary Evidence Gate。

---

## 3. SOTA 是高风险表述

“SOTA”必须有明确范围。

至少检查与当前 claim 实际相关的：

* benchmark；
* split；
* metric；
* model / method category；
* comparison set；
* 时间范围。

避免：

> 该方法达到 SOTA。

优先：

> 在作者报告的 X benchmark、Y split 和 Z metric 上，该方法高于论文列出的同期基线。

如果不同工作使用不同：

* backbone；
* input configuration；
* resource budget；
* context length；
* retrieval corpus；
* 重复评测次数；

则不能仅根据最高分判断方法机制更优。

---

## 4. 数值提升不等于统计显著

如果论文没有统计显著性检验，不使用：

> 显著提升

来表示 numerically higher。

优先：

> 指标由 71.4 提高至 73.7。

或：

> 提高 2.3 个百分点。

只有明确报告 statistical significance 时，才使用：

> 统计显著

---

## 5. 经验结果通常不构成“证明”

对于经验论文：

避免：

> 实验证明组件 P 提升任务能力。

优先：

> 在作者测试的系统和任务上，引入组件 P 后指标 M 提高。

“证明”主要适用于：

* formal theorem；
* mathematical proof；
* 明确的形式化正确性结论。

---

## 6. 泛化必须说明泛化到哪里

不要因为多个 benchmark 都提高，就写：

> 具有良好泛化能力。

应区分：

* in-domain；
* cross-dataset；
* cross-task；
* cross-model；
* OOD；
* temporal；
* environment transfer。

报告必须明确实际验证的是哪一种。

---

## 7. 鲁棒性必须说明扰动维度

“鲁棒”没有独立含义。

需要明确对什么变化鲁棒，例如：

* prompt variation；
* retrieval noise；
* adversarial perturbation；
* model variation；
* external dependency failure；
* long-context noise；
* incomplete observation；
* distribution shift。

优先：

> 在加入一定比例干扰输入后，该方法性能下降幅度小于 baseline。

而不是：

> 方法具有较强鲁棒性。

---

## 8. 效率必须说明是哪一种成本

“更高效”可能指：

* latency；
* throughput；
* FLOPs；
* operation count；
* external calls；
* memory；
* GPU hours；
* dollar cost。

报告只能对论文实际测量的维度作判断。

例如：

> 该方法减少平均操作次数，但论文未报告端到端 latency，因此不能判断实际运行时间是否更短。

不要用一个“效率”概括多个未测量维度。

---

## 9. 计算与外部资源预算必须显式考虑

资源敏感型方法尤其需要检查与当前比较实际相关的：

* input volume；
* output volume；
* 重复运行次数；
* external data calls；
* service calls；
* wall-clock latency；
* parallelism。

如果性能提升伴随明显更高 inference budget，报告必须说明。

不能自动把收益归因于方法机制。

---

## 10. 可扩展性必须说明尺度变量

不要因为“更大模型上也有效”就写：

> scalable

可扩展性可能针对：

* model size；
* dataset size；
* context length；
* component count；
* external service count；
* workload horizon；
* corpus size；
* concurrency；
* training cost。

必须写清论文实际验证了哪个尺度。

---

## 11. Benchmark 表现不等于一般能力

Benchmark 是特定任务分布和评测协议。

例如：

> 在 benchmark X 上提高 10%

只能直接说明：

> 方法在 benchmark X 所定义的任务和评测协议下得到更高分数。

不能直接推出：

> 一般能力 Q 提高 10%。

检查 benchmark 是否真实覆盖报告声称的能力。

---

## 12. 不同 benchmark 分数不能横向排序

即使两个 benchmark 都是百分制，也不能写：

> A 在 X 得 70，B 在 Y 得 75，所以 B 更强。

不同任务、metric 和评测协议之间没有天然可比性。

---

## 13. LLM-as-a-Judge 需要单独限定

如果结果依赖 LLM judge，检查与当前 claim 实际相关的：

* judge model；
* rubric；
* pointwise / pairwise；
* 是否 blind；
* 是否有人类一致性验证；
* judge 是否可能偏向某类输出。

不要把 judge score 写成无条件客观指标。

---

## 14. 方法比较必须考虑公平性

跨论文比较时，应检查会实质影响当前结论的条件，例如：

* backbone；
* model size；
* training data；
* retrieval corpus；
* context window；
* sample count；
* inference budget；
* external resource access；
* data access interface；
* maximum steps；
* prompt；
* proprietary model；
* baseline 来源；
* extra supervision；
* extra adaptation procedure；
* hardware。

不要求每个比较机械补齐所有字段。只有当某个条件足以改变比较解释时，它才是 material comparison boundary。

如果关键条件不同，应明确：

> 这些结果只能说明各方法在各自实验设置下的表现，不能构成严格的横向排序。

---

## 15. Ablation 不自动证明机制

例如：

> 去掉组件 P 后性能下降。

可以支持：

> 组件 P 对完整系统性能有贡献。

不能自动支持：

> 组件 P 通过过程 Z 提升性能。

应区分：

* component necessity；
* component contribution；
* causal mechanism；
* explanatory hypothesis。

作者对机制的解释如果没有独立证据，应保持为解释或假设。

---

## 16. 冲突必须确认双方真的可比较

不要因为 A 与 B 的结果不同就写：

> 领域存在争议。

先检查会实质影响解释的条件，例如：

* base model；
* task；
* budget；
* metric；
* prompt；
* training regime；
* data contamination；
* evaluation protocol。

如果这些不同，更准确的是：

> 现有结果并不一致，但尚不能判断差异来自方法还是实验条件。

---

## 17. Open Problem 与领域空白必须由已有证据支持

高质量 field-level unresolvedness 应满足：

1. 已说明已有方法或已有证据；
2. 已说明这些方法或证据解决了什么；
3. 已说明仍然没有解决什么；
4. unresolvedness 与前文 accepted evidence 有直接关系。

`OpenProblem` 表示 accepted field-level unresolvedness，可以进入报告中的领域 frontier。

`InvestigationGap` 表示当前 run 尚未解决的研究需要，主要用于限制当前报告能做出的判断或标记研究边界。不要仅因为一个 InvestigationGap 尚未解决，就把它改写成领域空白、Open Problem 或未来研究方向。

避免：

> 未来可以探索更智能、更动态、更高效的方法。

如果没有当前 accepted corpus 与 Research State 支撑，不应把想象中的新方向写成“领域空白”。

---

## 18. 区分不同的不确定性

报告应区分：

### 已有冲突

存在方向相反且可比较的证据。

### 单边证据

目前只有一侧结果，缺少独立复现或反例。

### 不可比较

论文很多，但 benchmark、模型或 budget 差异导致无法排序。

### 证据不足

论文进行了相关实验，但不足以支持它自己或报告中的强结论。

### Corpus-bounded absence

本次 run 已纳入并验证的文献范围中没有找到直接证据。

最后一种不能写成：

> 没有任何工作研究……

应限定：

> 截至本次检索截止日，在当前 Contract scope 与已纳入的公开文献中，尚未发现……

---

## 19. 时间敏感和绝对表述必须特别审查

高风险词包括：

* 首次；
* 唯一；
* 全部；
* 所有；
* 没有任何；
* 从未；
* 当前 SOTA；
* 主流；
* 普遍；
* 一致认为；
* 已形成共识；
* 完全解决；
* 根本原因；
* 必然。

这些表述必须有足够 evidence 和 scope。

优先增加边界：

> 在作者比较的 baseline 范围内……

> 在本次纳入的文献中……

> 在该 benchmark 和模型设置下……

> 截至本次检索截止日……

不要把 Corpus Search History 本身当 proof；它只能帮助限定 absence claim 的范围。

---

## 20. 数字必须对应实际证据

报告中的关键数字应能追溯到：

* retained Paper；
* 具体 locator；
* 具体 experiment / table / figure；
* 对应模型和任务设置。

不能：

* 从 abstract 推导更详细数字；
* 合并不同实验 setting；
* 对不同论文结果直接平均；
* 把相对提升和百分点混用；
* 忽略 baseline。

---

## 21. Citation 的支持范围必须清楚

Integrity Reviewer 应检查：

> 这个 citation 实际支持前面的哪些判断？

Citation 应靠近它实际支持的 claim。一个尾部 citation 不应模糊地承担一段中若干互不相同的事实。

但 citation 与 claim 不要求固定 1:1 cardinality：

* 同一来源可以支持多个彼此紧密相关、且原文确实支持的陈述；
* 一个 field-level judgment 也可以由多个来源共同支持。

关键是 support relation 清楚、可核查，而不是每句话机械绑定一个 citation。

特别检查：

* motivation ≠ evidence；
* introduction claim ≠ verified result；
* author interpretation ≠ causal proof；
* provider summary ≠ Primary Source evidence；
* search snippet ≠ Research State。

---

## 22. Delivery 只能重组已接受的研究语义

Delivery 可以重新组织、解释和表达已经 materialized in Research State 的综合判断，以适配不同读者和正文结构。

允许：

> 根据 State 中已有 Approach、Finding、OpenProblem 与 paper-level evidence，重新组织并解释一个已经存在的综合判断。

不允许：

> Authoring 在阅读 Delivery context 或重新读取论文后，自行形成 State 中从未 materialize 的新的 substantive cross-paper judgment。

如果新的 synthesis 实际构成重要研究判断：

> 返回 Research，形成正式 Research semantics，再继续 Delivery。

---

## 23. Integrity Reviewer 的处理方式

Integrity 与 Fresh Reader 独立，只检查 research fidelity，不检查 prose quality。

它只裁决，不直接编辑 Brief、Manuscript 或 Research State。发现问题后按最早有资格修复的层归因。

### MANUSCRIPT

当 Brief 的认知设计与 accepted Research State 一致，但正文实现把 claim 写强、写错、漏掉 material condition，或错误绑定 evidence 时，返回：

> `REVISE_DELIVERY(target=MANUSCRIPT)`

例如：

* Brief 正确表达 conditional claim，但 Manuscript 写成 universal claim；
* 语气过强；
* citation 支持范围错误；
* 数字表述错误；
* material scope / condition 在正文中遗漏；
* 把 author claim 写成领域共识。

### BRIEF

当 accepted Research State 足够，但 Brief 本身已经要求或组织了一个不忠实于 State 的认知，因此即使 Authoring 忠实实现 Brief，报告仍会产生错误理解时，返回：

> `REVISE_DELIVERY(target=BRIEF)`

例如：

* Brief.promise 要求一个比 State 更强的 generalization；
* Brief.frame 把 accepted semantics 组织成 State 不支持的关系；
* Brief 本身把 conditional Finding 设计成无条件结论；
* Brief 把 InvestigationGap 当作领域 Open Problem。

具体代表论文、数字、公式、表格或局部 evidence selection 属于 Authoring realization；这些选择本身不构成 BRIEF fault，除非问题真正源自 Brief 的认知设计。

### RESEARCH

当 Contract-material 的报告判断连当前 accepted Research State 都无法支持时，必须：

> `REOPEN_RESEARCH`

例如：

* 缺少支撑关键 Contract-facing 结论的 Primary Source evidence；
* Contract 要求路线之间的实质比较，但 State 尚未形成足够可比的判断；
* 某项 material 冲突尚未验证；
* Contract 明确要求 recent / latest frontier，而 material development 尚未进入 State；
* 报告需要一个 field-level Open Problem，但当前 State 尚无足够证据支持它。

Integrity Reviewer 不自行 broad search，不自行补 PaperAnalysis，不直接修改 Landscape。

Integrity submission 绑定当前 DeliveryBasis、Brief 与 Manuscript 的 `input_digest`。完全相同
的重试返回原 receipt，不同 payload 冲突；任何版本变化都不能由 adapter 自动重绑。PASS
后这组 work products 冻结，只能 render、publish、validate、close。发布 metadata 将内容、
DeliveryBasis、Brief/Manuscript digest 与 Reader/Integrity certification identity 固化为
绑定 publication `state_revision` 的 pass-scoped immutable certified snapshot；验证与
关闭针对当前 Delivery pass 的 snapshot，而不是未发布的 current draft。重新打开
Delivery 会使旧 canonical snapshot 对新 pass 失效，必须重新认证并发布。

可以用下面的最早错误层判断：

```text
Brief 正确，正文失真
→ MANUSCRIPT

faithful realization of Brief 本身就会扭曲 accepted State
→ BRIEF

accepted State 本身不足以支持 Contract-material cognition
→ RESEARCH
```

这是语义归因原则，不是 Python decision tree。

---

## 24. 最终检查

以下是高风险 sweep，不要求每份报告机械逐项出现对应内容。只检查与当前重要判断实际相关的项目。

交付前重点确认：

* 单篇论文没有被写成领域共识；
* author claim 与独立证据有明确区别；
* correlation 没有升级为 causation；
* ablation 没有升级为机制证明；
* benchmark 结果没有升级为一般能力；
* SOTA、显著、泛化、鲁棒、效率、scalable 都有明确范围；
* 方法比较考虑了 material backbone、budget 和评测差异；
* 额外计算和外部调用预算在影响判断时被如实说明；
* absolute / time-sensitive claim 有 scope；
* 重要数字和 citation 可追溯；
* corpus-bounded absence 没有被写成 universal absence；
* InvestigationGap 没有被自动升级为 field-level Open Problem；
* 报告没有创造 Research State 之外的实质结论。

最终原则：

> **判断可以明确，但判断强度必须与 accepted Research State 和可核查的 Primary Source evidence 一致。**
