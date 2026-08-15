# literature-research Skill — 运行时归档

本目录归档了最近一次调研运行时从 Skill 目录中分离出来的运行时文件，让
`.claude/skills/literature-research/` 保持纯源码 + 文档状态。

## 来源

- **Skill**: `.claude/skills/literature-research/`
- **调研运行**: `workspace/runs/run_51dcb047-a4f4-4321-9651-b21f88cdf657/`（Agent Search RL × Memory 调研）
- **归档日期**: 2026-08-16
- **Python**: 3.12.7（anaconda3），`deepxiv_sdk 0.3.1`

## 内容

| 路径 | 说明 |
| --- | --- |
| `venv/skill-venv/` | Skill 本地 `.venv` 虚拟环境，由 `scripts/setup.py` 在调研开始前创建（18M）。`harness.py` 检测到 Skill 本地 `.venv` 时会自动切换到该解释器。 |
| `bytecode/` | `runtime/` 与 `scripts/` 下各模块的 `__pycache__` 字节码（.pyc），保留相对路径。运行期由源码编译生成，此处为运行期编译产物存档。 |

## 为什么分离

`SKILL.md` 的文件系统纪律要求 Skill 目录保持干净：Skill 目录只应包含源码与文档，
运行时产物（venv、字节码缓存）不属于 Skill 本体。本次归档即执行这一分离。

## 如何恢复 / 重新初始化运行时

Skill 目录不再自带 `.venv` 后，`harness.py` 会自动回退到宿主系统 Python
（当前系统 Python 已安装 `deepxiv_sdk`，可直接运行）。如需重新建立 Skill 本地
`.venv`，在 Skill 目录执行：

```text
python scripts/setup.py
```

该命令按 `runtime/requirements.txt` 重新创建 `.venv`。恢复后即可将本归档中
`venv/skill-venv/` 视为冗余副本。

## 归档说明

- `venv/` 与 `bytecode/` 体积大且可由源码复现，已在 `.gitignore` 中排除，
  不入库；本 README 入库。
- 如需把归档整体打包带走，可对当前目录执行：
  `tar czf literature-research-runtime.tar.gz venv bytecode README.md`

## 后续更新

- **2026-08-16**：Skill 已升级（`literature-research-skill-ea43cbd.zip`）并在
  `.claude/skills/literature-research/` 重新执行 `scripts/setup.py` 建立了全新
  `.venv`。本归档中的 `venv/skill-venv/` 为旧版本 Skill 运行时的历史快照，
  已不再是当前生效环境。
