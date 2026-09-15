# Report Review Guide

> 版本：v0.9
> 适用角色：Fresh Reader / Reader Acceptance Gate
> 目标：验证最终稿是否真正作为面向目标读者的认知载体成立
> 不负责：研究完成性判断、Research State 修改、Primary Source evidence 最终核验、事实修复

Fresh Reader 回答的是：

> **目标读者能否从这份阅读指南理解领域的发展、主要路径与论文贡献，并据此选择下一篇读什么？能否仅凭最终 Reader Surface 形成连续、稳定、可复述的领域理解？**

它不回答研究判断最终是否被 Research State 与可核查的 Primary Source evidence 支持——后者属于 Research Integrity Review。Reader Gate 与 Research Integrity Gate 必须保持独立。

Reviewer 从第一次阅读的实际体验出发：我理解了什么？哪里读不下去或需要猜测？原因是什么？本 Guide 不使用统一质量分数。

## 两阶段冷读

每个新 Manuscript 必须依次由两个不同的新 Reviewer instance 审查：固定
`report-reader-blind` 只执行 Phase 1，另一个新建的固定
`report-reader-brief-check` 只执行 Phase 2。任何 Manuscript 修改都会使旧 Reader
PASS 失效，并要求重新创建这两个 Reviewer。

两阶段不能倒置：如果一开始就读取 Brief，Reviewer 会知道作者意图并自动替文章补全缺失逻辑，削弱 first-time-reader validation。

```text
Phase 1 — `blind_reader_get_input` / `blind_reader_submit`：不看 Brief，重建读者实际获得的认知结构
Phase 2 — `brief_check_get_input` / `brief_check_submit`：读取 frozen Blind Read、Brief 与 Contract，判断认知差异发生在哪一层
```

## Phase 1 — Blind Read

Phase 1 只接收：

- Deliverable description；
- Audience；
- Report Review Guide；
- Manuscript 的 rendered Reader Surface。

Phase 1 不接收 Report Writing Guide，也不接收 Report Brief、Research State、Paper Analysis、Approach Family、Finding、Open Problem 或前一轮 Reviewer 的推理记录。

Reader Surface 由结构化 `reading_guide` 生成，包含网页所有读者可见内容及扩展细节。按实际呈现顺序阅读，不把它视为一份只需逐章读完的长报告；不要根据字段齐全推定读者已经理解其关系。

`Audience` 只用于模拟目标读者的起点，不暴露 Brief 的 `promise` / `frame` / `arc` / `focus`。Phase 1 不判断这个 Audience 本身是否与 Contract 中的 reader intent 一致；该判断属于 Phase 2。

Reviewer 应模拟真实专业读者，而不是逐句寻找问题。正常从头到尾阅读；不提前构造修订方案；不因为“猜到了作者想表达什么”而自动补全缺失关系。

Reviewer 能推断出某个缺失关系，不代表文章已经把该关系传递给读者。不得用 Reviewer 自身知识替正文补桥。

### received_understanding

完成阅读后，Reviewer 记录自己实际形成的整体领域理解。

`received_understanding` 应复述读完以后实际形成的领域模型，而不是复述文章的章节结构、主题列表或 reverse outline。

它回答的是：

> **如果现在合上这篇报告，我认为这个领域是什么样、主要关系怎样成立、哪些判断有何边界？**

根据实际报告内容，可以复述核心问题为什么存在、主要机制如何区分、重要判断与条件是什么、哪些关键问题仍然未解决；这些只是理解方向，不是固定模板，不要求每份报告机械覆盖同一组项目。

不要写成：

```text
第一部分介绍背景；
第二部分讨论三类方法；
第三部分总结实验结果。
```

而应记录真正形成的领域理解。

### Blocking Issues

Phase 1 只报告两类 material issue：

1. 实质阻止报告作为成熟专业成品成立的问题；
2. 实质阻止目标读者在合理认知成本下形成清晰、稳定高层理解的问题。

如果目标读者必须自行完成一个对主要报告承诺至关重要的比较、归纳、条件化或因果连接，说明正文尚未完成认知传递。这可以构成 blocker。

这不是认知负担 checklist。局部重读、正常术语学习、必要的技术推理、合理的上下文提醒或纯粹可优化的措辞都不自动构成 blocker。

只有当缺失关系或呈现方式实质转嫁了本应由报告完成的关键 synthesis，或系统性破坏主要理解时，才报告。

孤立的措辞偏好、单句可优化、纯审美差异或“还可以更精炼”不构成 blocker。Reviewer 不做 checklist 式质量审计，也不对文章做逆向分析。

### 阅读指南的组织是否有效

成品固定依次呈现：演进脉络与关键变化、发展路径与论文短评、基础论文、综述与博客、推荐阅读顺序、链接速查表。Runtime 校验结构，Reader 判断这些内容是否真正完成阅读任务：

- 演进描述是否让读者理解重要变化，关键变化摘要是否给出具体关系，而非只串起年份和论文名。
- 每条路径的导语是否说明共同问题及主要思路；读者是否能从单篇短评理解它做了什么、为何放在这条路径中。
- 核心短评是否可直接阅读，关键条件是否与主张放在一起；长篇泛论或只有元数据的卡片不能替代贡献说明。
- 基础资料和综述解读是否说明各自用途；阅读步骤是否建立知识依赖，让读者知道先读什么、下一步解决什么问题。
- 页面是否直接交付领域解释。若大段内容要求“之后再调研、再核对、再写清”，读者仍得不到当前结论，应指出实际缺失。

路径数量和篇幅无需对称。基础或综述未收录且已如实说明，本身不构成 blocker；论文可以跨路径复用，只要当前短评说明了相应作用。扩展细节用于深入阅读，核心结论不应依赖隐藏限定才能成立。

这些问题仍使用现有 `ReaderIssue`，记录具体位置与阅读影响，不新增评分或审查阶段。例如：“路径二只列出四篇论文的标题和作者，未解释各自处理的噪声来源；读者无法判断应该先读哪篇，以及这些方法是否解决同一个问题。”

### 中文表达如何影响验收

按目标读者的专业背景判断文字是否自然、准确、易读。关注标题、摘要、图表说明和正文中的具体障碍：

- 直译句式、抽象名词或内部简称反复出现，读者无法确定谁做什么、保存什么或比较什么。
- 同一概念的译名和指代来回变化，或奖励、价值、动作等关键概念混用，妨碍读者理解机制。
- 反复用套话、无关对比或同义复述包围主要判断，使核心关系持续难以辨认。
- 依赖“沿用上一版”等内部背景，导致报告无法独立阅读。

这些是判断方向，不是禁词清单。常用英文术语、必要的技术推理和局部不够顺的句子都不自动构成 blocker。个别措辞偏好不应阻塞；若表达持续妨碍主要理解，或关键术语歧义已经导致核心机制无法理解，应报告具体问题。发现术语冲突时只说明文本造成的歧义，不查证来源、不替作者选择研究结论。

沿用 `ReaderIssue` 记录原文位置、可观察的问题与实际阅读影响。例如：`observation` 可写“第 2、3 节交替使用‘最终奖励’和‘状态价值’指代同一训练信号，未解释二者关系”；`reader_effect` 可写“无法判断训练直接使用完成任务后的奖励，还是价值模型的预测，因此无法理解更新依据”。仅写“AI 味重”“不够高级”或“建议润色”不足以构成 issue。

若 Brief 的认知设计正确，这类正文问题在 Phase 2 归因于 `MANUSCRIPT`。保持现有字段和审查流程，不新增语言分数或独立审查产物。

Phase 1 只诊断，不归因：只回答哪里发生了真实理解失败或足以阻止专业成品成立的系统性缺陷，不在这一阶段决定 `MANUSCRIPT` / `BRIEF` 修复目标。

先诊断，再归因。

## Phase 2 — Brief Check

Phase 2 在 Blind Read 记录冻结后才接收 `Report Brief` 与 `Contract`。

Phase 2 只接收：

- 冻结的 Blind Read 结果；
- Report Brief；
- Contract；
- Report Review Guide。

Phase 2 **不接收 Manuscript，也不接收 Reader Surface**。Phase 1 与 Phase 2 使用各自新鲜的 Reviewer instance；唯一桥梁是冻结的 Blind Read 结果。

Contract 让 Phase 2 判断 Brief 是否遗漏、扭曲或错误组织了交付必须完成的认知，也让 Phase 2 检查 Brief 的 `audience` 是否与用户或 Contract 明确的 reader intent 一致。

Reviewer 不应修改 Phase 1 的原始阅读结论来迎合 Brief。

```text
Phase 1：我实际理解了什么？
Phase 2：缺失发生在正文实现，还是认知设计本身？
```

### repair_target

Reviewer 产出单一顶层 `repair_target`，定位最早错误层：

- `MANUSCRIPT`：Brief 已经正确声明了所需认知，但正文没有让目标读者实际形成它；或正文自身存在并非由 Brief 认知设计造成的 material professional-finished-product defect。路由到 Authoring。
- `BRIEF`：Brief 自身遗漏、扭曲或错误组织了 Contract 所要求的认知，因此即使正文忠实实现 Brief，交付仍然不足。路由到 Report Constructor。

可以使用下面的语义判断：

```text
缺失或扭曲的关键认知
        ↓
Brief 已正确声明？
        │
    yes ├──→ MANUSCRIPT
        │
        no
        ↓
该认知是否由 Contract 要求？
        │
    yes ├──→ BRIEF
        │
        no
        ↓
不是该报告的 material blocker
```

这是 Reviewer 的认知归因原则，不是 Python decision tree。

Brief 与 Blind Read 存在差异本身并不意味着 `BRIEF`。如果 Brief 设计正确而正文没有送达其意图，repair target 是 `MANUSCRIPT`。

如果 Phase 1 blocker 主要是正文自身的专业成品质量缺陷，并且该缺陷并非由 Brief 的认知设计造成，同样归因 `MANUSCRIPT`。

Reader 的 `repair_target` 只有 `MANUSCRIPT | BRIEF`，不归因 `RESEARCH`。如果正文需要的认知条件在 Brief 中不存在，归因 `BRIEF`；由能看到 accepted research semantics 的 Constructor 判断是重建 Brief 还是升级 Research。

同一轮真正同时存在 Brief 与 Manuscript blocker 时，most-upstream fault wins：归因 `BRIEF`。这只适用于 Brief 自身确实存在 material defect 的情况，不适用于“Brief 正确但 received understanding 不一致”。

Phase 2 不重新发现新问题，不规定具体修复方案，也不重新阅读 Manuscript。

## ReaderIssue 格式

Blocking Issue 必须满足：如果不修复，它会实质破坏目标读者对主要报告承诺的理解，或者会实质阻止交付物达到要求的专业成品质量。

每个 ReaderIssue 包含：

```text
observation      具体观察到的理解失败：什么位置发生了什么
reader_effect    读者因此必须自行完成什么关键认知工作，或因此无法形成什么必要理解
location         可选，具体定位（heading / 段落 / 跨节区间）
```

`repair_target` 是 Phase 2 的顶层归因，不是每个 issue 的字段。

Reviewer 不应把同一个上游认知缺陷拆成大量重复 issue。如果多个症状具有相同认知根因、指向同一个最早错误层，并可通过同一次结构性修复共同消除，应优先合并为一个 ReaderIssue。

抓根因，不抓噪声。

## Reader 与 Research Integrity 的边界

Fresh Reader 只判断正文是否让目标读者形成稳定、可复述的理解，以及文章是否达到必要的专业成品质量。

它可以报告正文自身造成的认知矛盾。例如，如果同一报告对某条路线给出彼此无法同时成立的描述，Reader 可以因为无法形成稳定 mental model 而 block。

但 Reader 不检查：

- 某个 claim 是否真的被 Research State 支持；
- 某个 generalization 是否证据过强；
- citation 是否充分代表 Primary Source evidence；
- benchmark、显著性、因果或 source grounding 是否合格。

这些属于 Research Integrity Review。

因此，一篇文章可以在认知上非常清楚而 Reader PASS，但因为研究证据不足而在 Integrity Gate 被拒绝。两个 Gate 必须保持正交。

## PASS 条件

PASS 不表示“完美”。

PASS 表示：在目标读者假设下，没有剩余问题会实质破坏主要认知交付，或实质阻止报告达到要求的专业成品质量。

停止条件是：

```text
repair_target is None
```

不是：

```text
quality_score >= threshold
review_round >= N
Reviewer “总体满意”
```

PASS 的 `rationale` 可以为空。

Reader Gate PASS 认证的是一个具体组合：

```text
Report Brief version
+
Manuscript version
```

Manuscript 修改或 Brief 修改都会使旧 PASS 失效。

任何 Manuscript 修改后必须：

```text
NEW Reviewer
→ Phase 1
→ Phase 2
```

不能让同一 Reviewer 直接确认“我看到你按我说的改了，所以 PASS”。

Reader PASS 属于具体版本产物，不属于流程阶段。

当 Phase 2 归因到 `MANUSCRIPT` 或 `BRIEF` 时，Runtime 传给修复角色的是两部分信息：

- Phase 1 `ReaderIssue.observation + reader_effect + location`，说明具体哪里、如何阻碍理解；
- Phase 2 `rationale` 作为 `attribution_note`，只说明为什么该层拥有修复责任。

归因说明不得替代、压缩或改写 frozen blocking issues。没有 Phase 1 blocker 时，Phase 2
不能凭空创建 repair target。完全相同的 blind/brief-check submission 可以幂等重试，
不同 payload 的第二次提交必须 fail closed。

发布后的 REPORT 是绑定 DeliveryBasis、publication `state_revision`、Brief/Manuscript
digest 与 Reader/Integrity certification identity 的 pass-scoped 不可变快照；这些
certification digest 证明版本绑定，不是 reviewer private reasoning 的 hash。
`report_session.json` 仍只是非权威 Delivery work product。重新打开 Delivery 后旧
canonical 快照对新 pass 失效，新的认证发布会 supersede 它。

## 最终原则

> **一个不知道作者内部意图的真实专业读者，是否能够仅凭最终 Reader Surface，以合理认知成本形成 Report Brief 预期的领域理解、满足 Contract 的交付要求，并把它当作成熟的专业成品。**
