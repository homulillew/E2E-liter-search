"""Build a reading-guide example without creating or certifying a research Run.

Descriptions are limited to the linked primary abstracts. This fixture tests
reader-facing organization and browser behavior, not research coverage.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".claude/skills/literature-research/runtime/src"))

from my_search_harness.domain.model import CompletionPassBasis, LifecycleMode, PaperResearchStatus, SourceLocator
from my_search_harness.runtime.context import ContractContext, DeliveryView, PaperIndexEntry
from my_search_harness.runtime.reporting import CitationReference, ReportManuscript
from my_search_harness.runtime.reading_guide import ReadingGuide, GuideMilestone, GuideChange, GuidePath, GuidePaperCard, GuideReadingStep
from my_search_harness.runtime.citations import DeterministicCitationRenderer
from my_search_harness.runtime.html_report import DeterministicHtmlRenderer


def example_input() -> tuple[DeliveryView, ReportManuscript]:
    records = [
        ("instruct", "Training language models to follow instructions with human feedback", "Long Ouyang et al.", "2203.02155", 2022),
        ("dpo", "Direct Preference Optimization: Your Language Model is Secretly a Reward Model", "Rafael Rafailov et al.", "2305.18290", 2023),
        ("math", "DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models", "Zhihong Shao et al.", "2402.03300", 2024),
        ("r1", "DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via Reinforcement Learning", "DeepSeek-AI", "2501.12948", 2025),
        ("lima", "LIMA: Less Is More for Alignment", "Chunting Zhou et al.", "2305.11206", 2023),
        ("compute", "Scaling LLM Test-Time Compute Optimally can be More Effective than Scaling Model Parameters", "Charlie Snell et al.", "2408.03314", 2024),
        ("s1", "s1: Simple test-time scaling", "Niklas Muennighoff et al.", "2501.19393", 2025),
        ("genrm", "Generative Verifiers: Reward Modeling as Next-Token Prediction", "Lunjun Zhang et al.", "2408.15240", 2024),
        ("survey", "A Survey of Large Language Models", "Wayne Xin Zhao et al.", "2303.18223", 2023),
    ]
    papers = tuple(PaperIndexEntry(
        ref=f"paper_{index:08d}-0000-4000-8000-000000000000", title=title,
        authors=(author,), publication_year=year, publication_date=None,
        doi=None, arxiv_id=arxiv, canonical_url=f"https://arxiv.org/abs/{arxiv}",
        research_status=PaperResearchStatus.ACTIVE, retirement_reason=None, has_analysis=True,
    ) for index, (_, title, author, arxiv, year) in enumerate(records, 1))
    view = DeliveryView(
        state_revision=1, lifecycle=LifecycleMode.DELIVERY,
        contract=ContractContext(contract_revision=1, mission="大模型后训练：发展路径与必读论文",
            requirements=(), scope="界面与内容组织示例", deliverable_description="展示读者指南", required_artifacts=("REPORT",)),
        delivery_basis=CompletionPassBasis(completion_check_ref="check_00000001-0000-4000-8000-000000000000"),
        approach_families=(), findings=(), open_problems=(), open_gaps=(), papers=papers,
    )
    guide = ReadingGuide(
        title="大模型后训练：发展路径与必读论文",
        intro="围绕偏好学习、推理训练、验证与计算分配，梳理 2022—2025 年的代表工作。先用演进脉络建立全貌，再按问题选择路径；刚接触这个领域，可以从基础论文和阅读顺序开始。",
        evolution=(
            GuideMilestone(period="2022", title="用人类反馈改善指令遵循", summary="InstructGPT 将示范微调、回答排序和人类反馈强化学习连成训练流程，让偏好成为模型更新的依据。", citation_ids=("instruct",)),
            GuideMilestone(period="2023", title="重新考察偏好目标与示范数据", summary="DPO 改写偏好优化目标；LIMA 用少量精选示范研究微调的作用。两项工作分别回答怎样利用偏好、需要怎样的数据。", citation_ids=("dpo", "lima")),
            GuideMilestone(period="2024", title="数学训练、验证与推理预算并行发展", summary="DeepSeekMath 探索数学训练；GenRM 改善候选解验证；测试时计算研究则分析如何按题目难度分配预算。", citation_ids=("math", "genrm", "compute")),
            GuideMilestone(period="2025", title="推理训练与思考长度成为直接优化对象", summary="DeepSeek-R1 研究大规模强化学习中的推理能力，s1 通过少量推理示范和预算控制改善数学题表现。", citation_ids=("r1", "s1")),
        ),
        changes=(
            GuideChange(title="训练目标", summary="人类偏好既可通过奖励模型使用，也可进入直接偏好优化的损失函数。", citation_ids=("instruct", "dpo")),
            GuideChange(title="数据选择", summary="LIMA 和 s1 都使用少量精选数据，但任务、基础模型和训练内容不同，效果应放回各自设置理解。", citation_ids=("lima", "s1")),
            GuideChange(title="推理预算", summary="增加推理计算的收益与题目难度、候选生成和验证方式有关；预算分配本身也是研究问题。", citation_ids=("compute", "genrm")),
        ),
        paths=(
            GuidePath(path_id="preference", title="偏好学习：让回答符合人的判断",
                logic="回答是否合适，常由人的偏好决定。这条路径从示范与排序出发，比较偏好信号如何进入训练流程，以及目标函数如何影响训练方式。",
                papers=(
                    GuidePaperCard(citation_id="instruct", label="InstructGPT", focus="示范与回答排序各自如何发挥作用",
                        note="先用标注者示范微调模型，再利用回答排序开展人类反馈强化学习（Reinforcement Learning from Human Feedback，RLHF）。人类评估中回答更受偏好，结果对应论文采集的提示分布。"),
                    GuidePaperCard(citation_id="dpo", label="DPO", focus="直接利用偏好对优化模型",
                        note="直接偏好优化（Direct Preference Optimization，DPO）通过奖励模型的重新参数化，将标准 RLHF 目标转为分类损失。论文在情感控制、摘要和单轮对话任务中验证了效果；结论适用于这些实验设置。"),
                )),
            GuidePath(path_id="reasoning", title="推理训练：用强化学习改善解题能力",
                logic="数学推理把训练目标落实到具体解题表现。先看数学模型如何训练，再看强化学习如何促进推理行为，并区分纯强化学习实验与包含冷启动数据的完整流程。",
                papers=(
                    GuidePaperCard(citation_id="math", label="DeepSeekMath", focus="数学能力与训练效率",
                        note="结合数学预训练、监督微调与强化学习，并提出组相对策略优化（Group Relative Policy Optimization，GRPO）。这篇论文是理解后续推理强化学习算法设置的重要起点。"),
                    GuidePaperCard(citation_id="r1", label="DeepSeek-R1", focus="大规模强化学习能带来哪些推理行为",
                        note="R1-Zero 探索直接强化学习中的推理能力，R1 再结合冷启动数据与多阶段训练改善表现。阅读时应区分两者的数据和训练流程，避免把完整 R1 的结果全部归于纯强化学习。",
                        code_url="https://github.com/deepseek-ai/DeepSeek-R1"),
                )),
            GuidePath(path_id="verification", title="生成式验证：从多个候选中选出可靠答案",
                logic="模型生成多个解之后，还需要判断哪个更可靠。生成式验证利用模型的文本生成能力解释和判断答案，再把判断用于候选选择。",
                papers=(
                    GuidePaperCard(citation_id="genrm", label="GenRM", focus="把验证任务转为词元预测",
                        note="使用下一词元预测目标联合训练解答生成与验证，使验证器能够生成推理过程，并通过多数投票利用更多推理计算。论文的主要收益来自从多个候选中选答案（best-of-N），属于候选选择结果。",
                        details="生成多个候选与验证候选是两个可区分的环节。验证器变强可以改善最终选中的答案，但不能据此推断生成器单次作答的能力同比提升。"),
                )),
            GuidePath(path_id="compute", title="测试时计算：把额外预算用在合适的位置",
                logic="推理阶段可以增加搜索、验证或思考长度。不同题目从额外计算中获得的收益不同，因此需要同时考虑用多少计算、把计算分配给哪个环节。",
                papers=(
                    GuidePaperCard(citation_id="compute", label="Test-Time Compute", focus="根据题目难度分配计算",
                        note="分析基于验证器的搜索和回答分布调整两类方法，发现效果随题目难度变化。按题目分配预算的策略，相比论文中的 best-of-N 基线提高了计算效率。"),
                    GuidePaperCard(citation_id="s1", label="s1", focus="控制思考过程的长度",
                        note="用 1,000 条精选推理样本微调 Qwen2.5-32B-Instruct，并通过强制结束或追加“Wait”控制思考预算。论文在数学竞赛题上展示了增加推理计算的收益。",
                        code_url="https://github.com/simplescaling/s1"),
                )),
            GuidePath(path_id="data", title="精选示范：理解少量高质量数据的作用",
                logic="这条路径关注示范的选择与作用。LIMA 研究一般指令遵循，s1 研究数学推理；两者有助于理解少量示范如何引导已有模型能力，但不能合并成所有任务都只需少量数据的结论。",
                papers=(
                    GuidePaperCard(citation_id="lima", label="LIMA", focus="少量精选示范能教会什么",
                        note="在 65B LLaMA 上用 1,000 条精选问答进行监督微调，研究对齐行为对示范数据的需求。论文展示了回答格式学习与未见任务上的泛化；这一结果依赖其预训练模型和评估设置。"),
                    GuidePaperCard(citation_id="s1", label="s1", focus="难度、多样性与质量共同参与筛选",
                        note="s1K 根据难度、多样性和质量选择推理样本，并用消融研究这些标准。与预算路径合起来读，可以分别理解训练数据和测试时控制的作用。",
                        code_url="https://github.com/simplescaling/s1"),
                )),
        ),
        basics=(
            GuidePaperCard(citation_id="instruct", label="InstructGPT", note="建立示范微调、偏好排序与 RLHF 的基本关系，为偏好学习路径打底。"),
            GuidePaperCard(citation_id="dpo", label="DPO", note="理解偏好对、参考策略与直接优化目标，为比较训练方法补齐概念。"),
            GuidePaperCard(citation_id="math", label="DeepSeekMath", note="了解数学训练流程和 GRPO，再进入 DeepSeek-R1 与后续推理训练工作。"),
        ),
        reviews=(GuidePaperCard(citation_id="survey", label="LLM Survey", note="从预训练、适配、使用与能力评估四方面梳理大模型研究。适合查概念和补充领域全貌；具体方法的实验结论仍以对应原论文为准。"),),
        reading_steps=(
            GuideReadingStep(title="打底：理解示范、偏好和优化目标", purpose="先弄清训练数据与反馈各自承担什么作用，再比较两种利用偏好的方式。", citation_ids=("instruct", "dpo")),
            GuideReadingStep(title="主线：进入数学与推理训练", purpose="从数学模型的训练流程走向大规模推理强化学习，理解数据与训练阶段的区别。", citation_ids=("math", "r1")),
            GuideReadingStep(title="扩展：把验证与推理预算连起来", purpose="先理解候选选择，再看怎样分配额外计算，最后读思考长度控制的具体实现。", citation_ids=("genrm", "compute", "s1")),
            GuideReadingStep(title="回看数据：分清示范选择与预算控制", purpose="比较一般指令示范与推理示范的用途，用综述补齐本页之外的研究背景。", citation_ids=("lima", "s1", "survey")),
        ),
    )
    manuscript = ReportManuscript(reading_guide=guide, citations=tuple(
        CitationReference(citation_id=record[0], paper_ref=paper.ref, locator=SourceLocator(kind="section", value="Abstract"))
        for record, paper in zip(records, papers)
    ))
    return view, manuscript


if __name__ == "__main__":
    view, manuscript = example_input()
    markdown = DeterministicCitationRenderer().render(view, manuscript)
    output = Path(__file__).with_name("interactive-report.html")
    output.write_text(DeterministicHtmlRenderer().render(view, manuscript, markdown), encoding="utf-8", newline="\n")
    print(output)
