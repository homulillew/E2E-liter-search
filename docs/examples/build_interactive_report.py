"""Build a presentation example without creating or certifying a research Run.

Run with the skill virtualenv Python. The example's factual descriptions are
limited to the linked papers' abstracts; this is not a completed literature review.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".claude/skills/literature-research/runtime/src"))

from my_search_harness.domain.model import CompletionPassBasis, LifecycleMode, PaperResearchStatus, SourceLocator
from my_search_harness.runtime.context import ContractContext, DeliveryView, PaperIndexEntry
from my_search_harness.runtime.reporting import CitationReference, ReportManuscript
from my_search_harness.runtime.citations import DeterministicCitationRenderer
from my_search_harness.runtime.html_report import DeterministicHtmlRenderer


def example_input() -> tuple[DeliveryView, ReportManuscript]:
    records = [
        ("instruct", "Training language models to follow instructions with human feedback", "Long Ouyang et al.", "2203.02155", 2022),
        ("dpo", "Direct Preference Optimization: Your Language Model is Secretly a Reward Model", "Rafael Rafailov et al.", "2305.18290", 2023),
        ("math", "DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models", "Zhihong Shao et al.", "2402.03300", 2024),
        ("r1", "DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via Reinforcement Learning", "DeepSeek-AI", "2501.12948", 2025),
    ]
    papers = tuple(PaperIndexEntry(
        ref=f"paper_{index:08d}-0000-4000-8000-000000000000", title=title,
        authors=(author,), publication_year=year, publication_date=None,
        doi=None, arxiv_id=arxiv, canonical_url=f"https://arxiv.org/abs/{arxiv}",
        research_status=PaperResearchStatus.ACTIVE, retirement_reason=None, has_analysis=True,
    ) for index, (_, title, author, arxiv, year) in enumerate(records, 1))
    view = DeliveryView(
        state_revision=1, lifecycle=LifecycleMode.DELIVERY,
        contract=ContractContext(contract_revision=1, mission="大模型后训练：方法、证据与阅读顺序",
            requirements=(), scope="界面示例", deliverable_description="展示报告阅读方式", required_artifacts=("REPORT",)),
        delivery_basis=CompletionPassBasis(completion_check_ref="check_00000001-0000-4000-8000-000000000000"),
        approach_families=(), findings=(), open_problems=(), open_gaps=(), papers=papers,
    )
    manuscript = ReportManuscript(markdown=r"""# 大模型后训练：方法、证据与阅读顺序

从人类偏好到推理训练，先弄清训练信号从哪里来，再看模型如何利用这些信号。本页用四篇论文展示一种阅读方式：按问题展开，在关键判断旁保留原文入口。

> **界面示例**：用于展示排版、搜索和阅读进度。论文简介依据原文摘要整理，不代表一次完成的系统调研。

## 先建立一张方法地图

读后训练论文时，可以先记下三件事：**谁提供反馈、训练时更新什么、用什么结果检验效果**。这三个问题能帮助读者把方法放在合适的位置，也便于之后核对实验条件。

| 阅读入口 | 先看什么 | 接着追问什么 |
| --- | --- | --- |
| 人类反馈 | 示范数据与回答排序如何采集 | 标注者偏好覆盖了哪些使用场景？ |
| 直接偏好优化 | 偏好对如何进入训练目标 | 数据中的偏好是否适合目标任务？ |
| 推理训练 | 奖励与训练任务如何设置 | 提升出现在哪些基准和模型规模上？ |

InstructGPT 展示了示范数据与人类反馈的使用方式；直接偏好优化调整了利用偏好数据的训练方法。DeepSeekMath 和 DeepSeek-R1 则提供了阅读数学与推理训练的入口。{{cite:instruct}}{{cite:dpo}}{{cite:math}}{{cite:r1}}

## 路径一 · 从人类反馈理解训练流程

### 把数据采集与模型训练放在一起读

{{paper:instruct|InstructGPT}} 先用标注者提供的示范微调模型，再收集回答排序，使用人类反馈强化学习继续训练。这里的 RLHF 是 Reinforcement Learning from Human Feedback，即利用人类反馈训练模型。{{cite:instruct}}

阅读时先看示范和排序各自承担什么作用，再回到评估：论文中的偏好结果来自怎样的提示分布，标注者按什么标准判断回答。这样更容易理解结果适用的范围。

> **阅读重点**：把“回答更受偏好”对应到具体的评价方式，保留评价人群和任务条件。

## 路径二 · 看偏好如何直接进入目标函数

{{paper:dpo|直接偏好优化}}（Direct Preference Optimization，DPO）通过对奖励模型重新参数化，将标准 RLHF 问题转为分类损失。论文在情感控制、摘要和单轮对话上报告了实验结果。{{cite:dpo}}

### 从目标函数回到数据

理解推导之后，继续检查偏好对的构造方式、参考模型和训练设置。这些条件决定了实验比较的含义。要把方法迁移到新任务，还需要核对新任务中的偏好数据与原实验有哪些差别。

## 路径三 · 进入数学与推理训练

{{paper:math|DeepSeekMath}} 研究数学预训练与强化学习，并提出组相对策略优化（Group Relative Policy Optimization，GRPO）。论文介绍了这一方法的训练效率考虑。{{cite:math}}

{{paper:r1|DeepSeek-R1}} 报告了通过强化学习促进推理能力的研究，并介绍了结合冷启动数据与多阶段训练的流程。阅读时可以分别记录各训练阶段的目的，再核对评估设置。{{cite:r1}}

### 写清奖励的含义

在强化学习报告中，若 $R$ 表示一次完整动作序列结束后用于训练的数值信号，可称为**最终奖励**。例如，$\mathbb{E}_{\tau\sim\pi_\theta}[R(\tau)]$ 表示策略产生的动作序列所获得的期望最终奖励。符号第一次出现时说明对象，有助于读者区分奖励、状态价值和动作价值。

## 建议怎样读，以及哪些问题仍需核对

1. **先读 InstructGPT**，理解示范、排序和人类反馈各自的位置。{{cite:instruct}}
2. **接着读 DPO**，比较偏好数据进入训练目标的方式。{{cite:dpo}}
3. **再读 DeepSeekMath 与 DeepSeek-R1**，记录数学和推理训练的阶段与评价设置。{{cite:math}}{{cite:r1}}

这条顺序便于建立概念联系。具体调研仍需要补充反例、后续工作和原文实验细节；四篇论文不足以覆盖后训练领域。

### 比较结果前，保留这些问题

- 基础模型、训练数据与推理预算是否接近？
- 奖励所鼓励的行为与实际任务目标是否一致？
- 报告的是单次回答质量、候选选择效果，还是额外计算带来的提升？

这些问题应在调研中逐项回答。缺少证据时，在相应结论旁写明尚未核实的条件。
""", citations=tuple(CitationReference(citation_id=record[0], paper_ref=paper.ref,
             locator=SourceLocator(kind="section", value="Abstract")) for record, paper in zip(records, papers)))
    return view, manuscript


if __name__ == "__main__":
    view, manuscript = example_input()
    markdown = DeterministicCitationRenderer().render(view, manuscript)
    result = DeterministicHtmlRenderer().render(view, manuscript, markdown)
    output = Path(__file__).with_name("interactive-report.html")
    output.write_text(result, encoding="utf-8", newline="\n")
    print(output)
