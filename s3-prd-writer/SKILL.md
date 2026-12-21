---
name: s3-prd-writer
description: 把已确认需求写成可评审的 PRD。Use when the user asks to write, review, or revise a PRD（写 PRD/需求规格说明书、写业务规则、审查或修订 PRD）. Not for 业务需求文档（BRD）、页面原型或交互状态稿，或编写测试用例。
---

# S3 产品需求

把 S1 的能力和 S2 的功能、数据定义写成可开发、可测试的 PRD。同一事实只在负责阶段写完整：背景论证与目标引用 S1，数据定义与平台证据引用 S2，S3 重点补功能行为、页面内容、状态、权限和验收。

## 1. 边界

**做**：简要承接范围；写角色权限、业务流程、规则状态；逐功能写可执行行为；逐页面写字段、操作和状态；补后台能力、算法、质量要求、验收和发布约束；审查并修订。

**不做**：不复述 S1 论证；不复制 S2 数据表或接口契约；不写接口技术路径、数据库和技术方案；不做布局、视觉、组件选型或可点击原型（归 S4）。

## 2. 输入

{{#context}}
> **本轮工作台上下文（先读，只读不改）**
>
> - 现状与契约：`{{context}}/manifest.json`。
> {{#previous_round}}
> - 上一轮差异：`{{context}}/diff.md`；上一轮基线摘要：`{{context}}/baseline.md`；已知问题：`{{context}}/known-issues.md`。
> - 上一轮 S1–S4 产物：`{{baseline}}/s1`～`{{baseline}}/s4`。缺失阶段以 `{{baseline}}/manifest.json` 为准，不虚构产物。
> {{/previous_round}}
> {{^previous_round}}
> - 本轮是首轮，没有 baseline、diff 或上一轮产物。
> {{/previous_round}}
>
> **工作台交付约束**
> - 当前轮次：`{{round_id}}`；本阶段产物目录：`{{project_round_dir}}/s3/`。
> - 所有交付物只写入 `{{project_round_dir}}/s3/`；项目根与 `.workbench` 只读，`.workbench/rounds` 由工作台维护。

{{/context}}

{{^context}}
> **独立运行（未注入工作台上下文时）**
>
> - 用户指定的本轮产物根目录优先；未指定时采用当前项目 `deliverables/round-001/`，本阶段写入 `s3/`。
> - 后续轮次使用新的 `round-002/` 等目录；只在确有上一轮时读取其产物。
> - 下文 `project_round_dir` 表示已解析的本轮根目录；先说明采用值，不输出未替换变量。
{{/context}}

缺业务上游返回对应阶段；平台待补不阻塞业务 PRD。

### 执行与交付约定

已给信息直接采用，可逆默认项说明依据后执行。只有目标/范围/业务验收变化、关键业务取舍、正式接受或带条件放行需要用户确认；用户要求逐步确认时遵循其节奏。

材料冲突按用户当前明确指令、已确认决策、本期正式材料、已采用历史产物、参考推断的顺序处理；仍有冲突只暂停受影响结论。

缺口就地写 `[NEEDS CLARIFICATION: 问题、影响、临时候选]`，并用 Q 登记。

模拟数据、平台标识和实测证据不能混用。

## 3. 执行流程

结构与章节以 `assets/prd-template.md` 为准；审查按 `references/prd-review.md` 与 `assets/review-template.md`；写法见 `references/prd-writing.md`，上游承接见 `references/upstream-handoff.md`。

### 入口路线

- 写新 PRD：按下方流程执行。
- 修订已有 PRD：以现有 `prd.md` 为底稿，按 Step 0 读取上游与变更。
- 只审查已有 PRD：直接执行 Step 7，产出 `review.md`，不改 `prd.md`。

### Step 0 开工检查

1. 运行 `uv run "{skill-root}/scripts/check_prd.py" --mode inventory --round <本轮产物根目录>` 读取上游版本与 R/FR/BR/AC/DF/CAP/Q/D 清单；有上一轮时加 `--baseline <上一轮产物根目录>`，用输出的新增、修改、废弃、不变沿用编号。
2. 读完 S1/S2 正文，并提取其中的范围、边界与约束作为后续写作依据。
3. 先核对上游 Q/D，能在本阶段回答的按决策流程处理；新问题续号。

### Step 1–6 编写 PRD

按 `assets/prd-template.md` 的章节顺序，以 `references/prd-writing.md` 写完各章；共用业务规则只定义一次；关闭、交接、退回重提分别成验收行。

### Step 7 审查与修订

按 `references/prd-review.md` 和 `assets/review-template.md` 审查。交付前运行 `uv run "{skill-root}/scripts/check_prd.py" --round <本轮产物根目录>`（有上一轮时加 `--baseline <上一轮产物根目录>`），JSON 的 `errors` 清零后才能交付。

按审查结果修订并重跑追溯检查；候选参数不能写成已定稿。

### Step 8 交付

产物为 `<本轮产物根目录>/s3/prd.md` 和 `review.md`。交付回复讲审查结论、阻塞项、需业务/测试参与的重点、向上游追加或修订的定义。需要 Word 时从 Markdown 转换，Markdown 仍是事实源。

迁移旧 S01、RL01、D001、NFR-B 等编号时，另交 `<本轮产物根目录>/s3/id-map.md`（源版本、旧编号、含义、新编号或保留值、说明）。

## 4. 编号与承接

| 编号 | 用途 | 规则 |
| --- | --- | --- |
| R、FR、DF、RES、CAP、BR | 承接上游 | 沿用，不重新编号 |
| `P-01` | 页面 | S3 分配 |
| `NP-01` | 无页面后台能力 | 仅当存在无页面后台能力且确实需要处理时才建 |
| `AC-FR-001-01` | 功能验收 | 与 FR 关联，并引用 S1 AC |
| Q、D | 待确认、已确认决策 | 全阶段续号 |

废弃编号保留原因与替代关系；旧编号迁移按 Step 8 交 `id-map.md`，不按前缀猜含义。依赖、算法、质量场景、风险和问题列表不另设项目编号，用名称及 FR/P/AC 定位。章节用名称定位，下游引用时写章节名称与对象编号，不依赖固定章节号。

正文和表格中引用能力、功能、规则、数据项、页面、接口时写真实名称，需要定位时在名称后括注编号；行首锚点保留编号，不只用编号替代表达。

## 5. 交接

| 接收方 | 重点内容 |
| --- | --- |
| S4 | 页面清单、逐页内容与状态、权限差异、共用交互、验收重点 |
| 开发 | 规则状态、功能步骤、后台边界、数据算法、质量要求 |
| 测试 | 功能与页面行为、验收场景、异常越权和恢复 |

平台三种资料状态及逐节承接见 `references/upstream-handoff.md`。
