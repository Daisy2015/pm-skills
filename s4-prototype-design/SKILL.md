---
name: s4-prototype-design
description: 按 PRD、产品主题及实际设计资源制作可交互页面原型，支持交互状态补全与截图还原。Use when the user asks to make an interactive prototype page, restore a page from a screenshot, or prepare a frontend handoff（做原型页面、交互原型、补全交互状态或状态稿、按截图还原页面、原型走查、前端开发交接）.
---

# S4 页面与原型

工作原型按页维护，单文件为导出件；React 交付条件见 references/prototype-build.md。布局与组件取本轮已采用的设计资源。

## 1. 先判用途与输入

{{#context}}
> **本轮工作台上下文（先读，只读不改）**
>
> - 现状与契约：`{{context}}/manifest.json`。
> {{#previous_round}}
> - 上一轮差异：`{{context}}/diff.md`；上一轮基线摘要：`{{context}}/baseline.md`；已知问题：`{{context}}/known-issues.md`。
> - 上一轮 S1–S4 产物：`{{baseline}}/s1`～`{{baseline}}/s4`。缺失的阶段以 `{{baseline}}/manifest.json` 中 `missing` 记录为准，不要虚构未产出的内容。
> {{/previous_round}}
> {{^previous_round}}
> - 本轮是首轮，没有 baseline、diff 或上一轮产物；不要虚构基线结论。
> {{/previous_round}}
>
> **工作台交付约束**
> - 当前轮次：`{{round_id}}`；本阶段产物目录：`{{project_round_dir}}/s4/`。
> - 所有交付物写入该目录，不要写到项目根或 `.workbench`。
> - `.workbench/rounds` 由工作台维护，不要修改。

{{/context}}

{{^context}}
> **独立运行（未注入工作台上下文时）**
>
> - 用户指定的本轮产物根目录优先；未指定时采用当前项目约定的本轮目录（无既有约定时新建本轮目录并说明采用值），本阶段写入其中的 `s4/`。
> - 后续轮次使用新的轮次目录；只在确有上一轮时读取其产物，不虚构 baseline 或差异。
> - 下文 `project_round_dir` 表示已解析的本轮根目录；先说明采用值，不把未替换的花括号变量当作真实路径。
{{/context}}

技能代码可以单独复制运行，不依赖其他技能包的代码。

业务流程按 S1 → S2 → S3 → S4 顺序承接上游产物；缺上游产物时返回对应阶段补齐，不在本阶段生成替代上游的输入文件。

### 本阶段执行与交付约定

- 本阶段只决定布局与交互细节；改范围回 S1，改规则/验收回 S3，改数据定义回 S2。
- S1/S3 原文由对应阶段处理，S4 在 page-spec 登记回写。
- S2 data-spec 的新增定义与修订按 `references/frontend-handoff.md` 维护。
- 界面映射不写回 S2。
- 外部材料与冻结版本只读；资源缺失只暂停依赖它的视觉制作。
- 已给出的信息与已有授权直接采用；可逆默认项说明依据后执行。
- 需要用户确认的只有三类结论：A 需求基线（目标、范围、业务验收）、B 关键业务取舍、C 正式接受或带条件放行。
- 用户要求逐步确认时遵循该节奏；其余连续检查、修复和推进，不逐项重复请示。
- 质量检查在 handoff 的验证表中记录结果和证据。
- 业务确认记录确认人、时间、版本与范围；正式接受及用途限制单独确认。
- 不要把三类结论合并，也不在 page-spec 复制整套自检清单。
- 草稿或 reviewed 可直接交付；检查通过不自动等于已确认或 approved。
- 失败只限制依赖该问题的正式用途，独立部分和明确标假设的草稿可继续。
- 材料冲突按用户当前明确指令、已确认决策、本期正式材料、已采用历史产物、截图/参考推断的顺序判断；仍有冲突只暂停受影响结论。
- 缺口就地写 `[NEEDS CLARIFICATION: 问题、影响、临时候选]`，用同一 Q 编号登记待确认。
- 模拟数据、平台标识和实测证据不能混用；凭证不进入文档或日志。
- 本轮工作稿可连续修订。
- 已有编号沿用；新增续号，废弃保留原因及替代关系。
- 旧编号迁移沿用 S1/S3 的 `id-map.md`；本阶段如有旧编号迁移，写入 `<本轮产物根目录>/s4/id-map.md`，沿用同上游的列，不能只看前缀猜含义。
- Q01 表示待确认，D01 表示已确认决定。
- 正文和表格中引用功能、验收、场景、页面、后台能力或数据项时写真实名称，需要定位时在名称后括注编号；行首锚点保留编号，不只用编号替代表达。

| 用途 | 所需依据 | 交付限制 |
| --- | --- | --- |
| 探索 | 已有 S1、S2、S3 产物，在 S3 页面与交互要求内验证局部假设 | 不代替正式 PRD，不自动改基线 |
| 评审演示 / 页面还原 | 页面与交互要求，或可观察截图、角色、场景与状态 | 未知后台规则不补造；假设在规格中说明 |
| 开发交接 | S3 页面与交互要求、功能与验收、数据定义、权限和状态 | 未核部分明确限制，接口联调另核 |

读 S3 的“产品定位”“产品方案概述”“业务规则”“功能需求”“页面与交互要求”“验收标准”及待确认；S2 feature-map.md、data-spec.md；有材料时读 mbu-api-map.md。探索也需承接已有 S1/S2/S3 产物，只允许缩小本次原型验证范围。

## 2. 八步设计与交付

先按上下文解析本轮产物目录与资源路径；本文件及包内 references/assets/scripts 相对于本技能包，资源索引中的路径相对于实际资源根。两类根目录不混用。

开工说明本轮页面、业务完成标志、用途和已知限制。

### Step 1 解析输入与判级

登记上游版本、用途、范围及本轮目录。A：有设计稿，按稿还原可观察部分；B1：有任务、字段、操作，按资源设计；B2：结构待补，只推进可确定部分，涉及业务结果的取舍回 S3。用途为探索时读 references/exploration.md。

### Step 2 识别产品与主题

按 references/design-resources.md 定位资源并登记，识别产品与主题。平台映射与接口状态沿用 S2，不重新判定；资料待补不阻塞模拟原型。资源缺失的影响范围按 references/design-resources.md 的缺项与门禁处理。

### Step 3 梳理页面、路由与任务结果

页面以 S3“页面与交互要求”为准；新增、拆分或业务变化先登记回写并交对应阶段处理。按 `assets/page-spec-template.md` 建立或维护 page-spec.md；它只维护设计依据、导航、全局约定、页面清单和覆盖；逐页业务细节引用 S3，布局和交互事实留在页面 HTML。为每页定义逻辑路径、入口/直达/返回上下文，以及保存、取消、筛选保留和空态恢复；是否需要路由由切换与直达需求决定，与是否有侧栏无关。

### Step 4 选择区域与外壳

仅用户指定 Workspace，或本轮已采用资源明确要求时，读取 references/workspace-shell.md 并按其中规则选择区域与外壳；不在入口重复区域规则。普通产品页、无导航独立页与嵌入页不自动带 Workspace 外壳。

### Step 5 选择骨架与页面容器

按本轮资源索引与 references/design-resources.md 选择骨架、容器和页面模板；按 assets/page-template.html 写页面元信息，route 与 data-page 按 references/annotation-rules.md 写。

### Step 6 选择组件与素材

按本轮资源索引与 references/design-resources.md 选择组件、变体和素材，并遵守资源许可与依赖规则。

### Step 7 装配、接线与数据标注

逐页源写 prototype/P-01-<英文短名>.html，prototype/index.html 为默认入口；装配、导出与预览规则见 references/prototype-build.md。每页读 S3 的页面与交互要求（区域/字段/操作/状态），装配并填样例，接通反馈与恢复，再按 references/annotation-rules.md 标注元信息与数据项；缺 DF 时按 references/frontend-handoff.md 的“数据定义回写与修订”处理。capabilities 逐项沿用 S2 的 CAP 与状态，不虚构编码、接口或证据。

按 assets/sample-data-template.md 建 sample-data.md，每个 SD 写清数据、操作与可观察预期；FR/AC 到 P/NP 的覆盖写 page-spec“覆盖与演示”。

静态结构稿只展示默认角色和状态，按钮可用性必须与该状态一致；没有脚本或真实行为时，SD 只作为开发/测试夹具，不写“已演示”或“验收通过”。需要可交互演示时另按 references/walkthrough.md 实测并留证据。

### Step 8 自测、回填与交接

按 `references/annotation-rules.md` 运行覆盖核对：本次引入的静态错误为零，页面覆盖与 S3 本期范围一致（探索只限局部）；每页元信息、DF 定义、操作标注和样例场景可追溯。

自检不能证明实际视觉、交互、资源的运行时加载或 CAP 实测。按 references/walkthrough.md 与 references/interaction-design.md 核对渲染、交互、状态矩阵、响应式与可访问性；证据放本轮 walkthrough/，不能运行时标未验证，不宣称演示就绪。未验证部分明确限制，不把 mock 当接口联调，结构草稿不冒充高保真。

正式工作源保持 page-spec.md（含界面映射）、sample-data.md 和 prototype/ 逐页 HTML。交接必备 handoff.md，采用 assets/handoff-template.md 记录真实构建/启动、实际加载资源、版本与限制；预览、派生、哈希与依赖候选规则见 references/prototype-build.md。不改变工作台阶段状态，不自行进入后续阶段。

## 3. 按需参考

- exploration.md：仅用途为探索时读取；上游页面与交互要求内的局部探索与回写。
- design-resources.md：资源定位、版本、主题与资源工具路由。
- annotation-rules.md：页面元信息、数据标注与覆盖核对脚本。
- interaction-design.md：状态矩阵、操作可访问性、响应式与信息架构。
- walkthrough.md：逐页渲染、交互及演示检查。
- prototype-build.md：装配、单文件导出、截图还原、React 交付与派生预览。
- frontend-handoff.md：前端接手契约与 S2 数据定义回写/修订。
- workspace-shell.md：仅指定 Workspace 场景的可选外壳。
