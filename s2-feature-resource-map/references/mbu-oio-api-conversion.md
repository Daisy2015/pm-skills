# MBU 与 OIO API 映射规范

用于业务节点、资源与接口核实，S3/S4 沿用 S2 的事实与状态。

- 功能需求编号使用 FR，接口能力使用 CAP-01 等项目引用编号；真实平台 ID 单列。
- C/IPOMSQ 表示条件与上下文、输入、处理、输出、边界与判定、标准与案例、质量与异常，不直接等同于接口字段。
- 资料不足记未核；E0 文档、E1 目录定位最高 PARTIAL，E2 真实响应且契约完整才可 READY。
- NO_API/AMBIGUOUS 关联 Q 或已有 D，仅限制受影响用途；已确认决定直接引用，未决关键取舍再确认。
- 按服务与关键字读取匹配接口片段；接口参考需按本轮环境和版本核实，不依赖包外网关文件。

| 属性 | 值 |
|---|---|
| 类型 | backend |
| 适用阶段 | S2 MBU 与资源清单、S3 PRD、下游接口设计 技术设计 |
| 输入 | S1 需求清单、PRD、OIO OpenAPI、OIO MBU/资源数据 |
| S2 产物 | `s2/mbu-api-map.md`（项目内 MBU→API 事实源） |
| 下游接口设计 产物 | `s5/design.md` 中的“OIO 接口契约”章节 |
| 平台接口 | OIO OpenAPI；**不等于** `infrastructure/oio_gateway/` 已封装的接口 |

## 模块目标与边界

本层把“业务要做什么”转换为“平台有哪个 MBU、哪个接口、哪些字段”，供 PRD 判断范围、下游接口设计 写契约、下游开发 实现。

| 做 | 不做 |
|---|---|
| 建立需求清单、MBU 清单、API 契约的对应关系 | 创建/修改 MBU |
| 记录五维、C/IPOMSQ、资源、接口、状态 | 替 PRD 做业务决策 |
| 暴露 `NO_API`/`PARTIAL`/`AMBIGUOUS` | 把业务上应有的能力写成接口已支持 |
| 提供 S2/S3/下游接口设计 的检查表 | 保证接口在目标环境可调通 |

**原则：先在 MBU 清单定位，再到 API 契约取证；找不到就标缺口，不猜 ID、不猜字段、不猜接口。**

### 阶段落位

| 阶段 | 产物 | 职责 |
|---|---|---|
| S2 | `s2/mbu-api-map.md` | **主文档**：MBU、五维、C/IPOMSQ、候选接口、状态 |
| S3 | PRD“MBU 与接口可行性”摘要 | 引用 S2，写业务范围、验收、缺口影响；不复制接口明细 |
| 下游接口设计 | `s5/design.md` 接口契约 | 展开 method/path、字段、粒度、权限、失败语义；变化回写 S2 |
| 下游开发 | 适配器、契约测试 | 只实现 `READY`/已确认的 `PARTIAL`；`NO_API` 显式阻断 |

S2 的 `mbu-api-map.md` 是 MBU/API 状态的单一事实源。S3 新增 MBU、下游接口设计 发现接口/字段变化，都回 S2 更新，不在 PRD 或代码里另起一套。

## 三张清单

### 需求清单（FR）

| 字段 | 必填 | 要求 |
|---|---|---|
| `FR-ID` | 是 | 全项目唯一 |
| 需求名称 | 是 | 动词 + 对象 + 结果 |
| 业务对象 | 是 | 对象类型 + 实例范围 |
| 业务目标 | 是 | 解决什么业务问题 |
| 用户/角色 | 是 | 岗位/角色 |
| 业务动作 | 是 | 查询/诊断/编制/审批等 |
| 输入/输出 | 是 | 数据/资料 → 成果/结论/图件 |
| 验收标准 | 是 | 可观察、可测试 |
| 关联 MBU | 是 | `MBU-ID` 列表，可多个 |
| API 状态 | 是 | `READY`/`PARTIAL`/`NO_API`/`AMBIGUOUS`；资料不足填“未核” |
| 缺口 | 是 | 具体问题 + 责任人 |

### MBU 清单

五维分列，禁止合并。

| 字段 | 说明 |
|---|---|
| `MBU-ID` | 平台 `mbuId`；未查到写“未查到”并标 `AMBIGUOUS`，同时登记缺口 |
| MBU 名称 | 标准名 + 业务别名 |
| 业务域 / 对象 / 工作域 / 专业 / 业务过程 | 分别记录名称 + ID |
| C | 对象实例、角色、项目、时间 |
| I / P / O | 输入、处理能力、输出 |
| M | 边界、前置、触发、最低判定 |
| S | 标准、规范、案例 |
| Q | 异常、质量规则、处置 |
| 版本 / 来源 / 状态 | 统一版本、PRD 章节、确认状态 |

### API 契约清单

| 字段 | 说明 |
|---|---|
| `CAP-01` | 能力 ID |
| 关联 FR/MBU | 至少一个 |
| 服务 | `bd-model`/`master`/`resources`/`component`/`admin` |
| 方法 + 路径 | 完整路径，不含 HOST |
| 请求/响应字段 | query、body、实际使用的响应字段 |
| 粒度/主键 | 如“井 × 日”，`wellId + date` |
| 权限 | 当前用户 / DAC / 资源权限 |
| 空/错语义 | 空结果、无权限、超时、字段缺失 |
| 状态/证据 | 状态定义见下；证据含文档章节和实测记录 |

| 状态 | 含义 | 下游开发 处理 |
|---|---|---|
| 未核 | 缺少判断本能力的材料或版本依据 | 继续业务设计，不声称能联调 |
| `READY` | 接口、字段、粒度、权限、失败语义明确且可复现 | 可实现 |
| `PARTIAL` | 接口存在，但有字段/粒度/权限/输出未确认 | 只实现已确认部分 |
| `NO_API` | 业务需要，接口目录无承载接口 | 阻断，改 PRD 或人工方案 |
| `AMBIGUOUS` | MBU 或五维定位不唯一 | 阻断，先确认业务 |

## 转换流程

按相应材料逐项执行；资料不足记待补，缺资料不证明能力不存在。下面 API 字段仍须核对实际 schema。原资料的 inputFRuirements/outputFRuirements 为待核字段拼写，作为参考字样保留，不认定为真实字段，不自行猜改拼写。

| 步骤 | 输入 | 动作 | 输出 | 失败时 |
|---|---|---|---|---|
| 1 拆 FR | S1 能力清单 | 按“可独立验收”拆成 FR；写清对象、角色、输入、输出、验收 | FR 表 | 拆不出独立验收：退回业务补充，不硬拆 |
| 2 抽 MBU | FR、业务名词、对象 | 每个 FR 抽一个或多个 MBU 候选；先记业务名，不写 ID | MBU 候选表 | 无候选：标 `GAP-MBU`，不新建 MBU |
| 3 定五维 | MBU 候选名、版本 | 五维逐个名称→ID；精确匹配；同名多义停下来确认 | 五维坐标 | 未命中/歧义：`AMBIGUOUS`，不写近似 ID |
| 4 读语义 | `mbuId` + 版本 | 读 `context`、`objectDataList`、`resources`、`metricsList` 等 | C/IPOMSQ 语义包 | 字段缺失：记 `GAP-FIELD`，有承载资料时降为 PARTIAL；整体资料缺失记未核 |
| 5 找承载 | 语义包、OpenAPI 目录 | 对 C/I/P/O 逐个找接口；查证 P 无接口标 `P-MANUAL`；只有业务确需写回且查证无写接口时才标 `NO_API`，只读/导出需求按所需能力判断 | 能力候选表 | 查证无接口：`GAP-I/P/O`，引用已有 D 或登记关键取舍 Q；无材料记未核 |
| 6 写契约 | 能力候选、接口 schema | 核对字段、粒度、主键、权限、空/错语义；写 method/path | API 契约 | 字段/粒度不符：`PARTIAL` 或 `NO_API`，不写“预计字段” |
| 7 判状态 | 契约、证据 | 有依据时按四态判定；资料不足记未核；证据含文档章节、环境、时间、响应 | 状态 + 缺口清单 | 已有文档/目录但未实测最多 PARTIAL；完全无材料记未核，不能记 NO_API |
| 8 回写 | S2 映射表 | S3 摘要、下游接口设计 契约、下游开发 范围都引用 S2；变化先改 S2 | 下游产物 | 下游先改：视为漂移，记录漂移并回写 S2；不自动删除下游修改 |

### 五维解析

```http
GET /bd-model/api/v2/scale/scales/ids?dimensionAbbreviation=BOT&scaleName=井&version=<版本>
```

- `dimensionAbbreviation`：`BD` 业务域、`BOT` 对象、`BW` 工作域、`DS` 专业、`BP` 业务过程；
- 未命中返回空字符串，不是合法 ID；
- 同名多义列候选给人确认；
- `BP` 是一个业务过程刻度，不是 L1–L6 流程树。

### 读取 MBU 语义包

MBU 详情只有名称/五维，I/O/P 在资源接口：

```http
POST /bd-model/api/v2/instance/resource-data/mbu-resources/search
{"resourceIds": ["<mbuId>"], "resourceType": "mibn"}
```

读取字段：

| 字段 | 用途 |
|---|---|
| `context.businessObjective` | 业务目标 |
| `context.inputFRuirements/outputRequirements` | I/O 文本要求 |
| `context.minimumCriterion` | M 最低判定 |
| `context.businessBoundaryInclude/Exclude` | M 边界 |
| `context.triggerConditions/preConditions` | M 触发/前置 |
| `context.participantRoles` | C 角色 |
| `objectDataList` | C 对象数据 |
| `metricsList` | 指标、规则、有效范围（Q/M） |
| `resources` | 数据资源、条件、样例（I/P/S） |
| `instanceResourceList` | KG1 实例资源（P/S） |
| `predecessorMbuList/successorMbuList` | 任务链 |

### I/O/P 承载

| 槽位 | 承载接口 | 需核实的内容（不单独构成 READY） |
|---|---|---|
| C | 主数据 `bo` 接口 + 权限接口 | 对象/角色/权限可定位 |
| I | `structured/table/search`、`unstructured/search` | 数据集、字段、粒度明确 |
| P | 组件查询/参数；工具无接口标 `P-MANUAL` | 组件 ID/参数可查 |
| O | 成果表/文件/报告模板查询 | 输出字段/格式/位置明确 |
| M/S/Q | 下游接口设计 规则、资源、指标 | 判据可验收/可测试 |

以上各槽位仍须满足统一的 E2、字段、粒度、权限与失败语义要求才可 READY；目录定位或组件 ID 本身不足以放行。

### 缺口处理规则

| 缺口 | 典型场景 | 处理 | 不能做 |
|---|---|---|---|
| `GAP-MBU` | 需求找不到对应 MBU | 记录业务项；建议平台补建；只登记影响与候选，是否改范围由业务决定 | 自建 MBU、套用相似 MBU |
| `GAP-SCALE` | 五维名称无 ID 或多义 | 返回业务确认；保留候选名称 | 用近似名、拼音、简称当 ID |
| `GAP-I` | 无数据集/字段/粒度 | 标 `NO_API` 或 `PARTIAL`；评估文件/人工替代 | 用样例、截图、口头描述当数据源 |
| `GAP-P` | 工具无执行接口 | 标 `P-MANUAL`，PRD 写人工步骤 | 把组件定义当可调用服务 |
| `GAP-O` | 无输出/写回接口 | 只读展示、导出、人工归档 | 用 GET 冒充写接口 |
| `GAP-FIELD` | 响应缺字段/字段含义不明 | 标 `PARTIAL`，列出可用/缺失字段 | 写“预计字段”、自行补字段 |
| `GAP-GRAIN` | 粒度/主键/时间口径不符 | 重新找数据集；无法满足标 `NO_API` | 用 SQL 临时聚合掩盖口径 |
| `GAP-PERM` | 权限/租户/DAC 未确认 | 契约写 401/403 行为，状态不升 `READY` | 假设“登录后都有权限” |
| `GAP-WRITE` | 写接口未授权/未评审 | 有接口依据但缺授权时记 PARTIAL，否则未核；不执行写操作，由业务决定候选方案 | 静默写平台数据 |
| `GAP-EVIDENCE` | 未实测/无响应证据 | 最多 `PARTIAL` | 用 fixture、mock、文档想象当证据 |

处理规则：

1. 一个缺口一条记录，写 `缺口编号、影响 FR/MBU、责任方、阻塞阶段、状态`。
2. 缺口状态只用 `open / blocked / resolved / accepted`；`accepted` 必须由业务负责人确认范围，不能自行关闭。
3. 契约中任何 `TBD` 都不得标 `READY`；状态与字段必须一致。
4. `NO_API` 只能通过四种方式落地：缩范围、换数据源、人工步骤、平台补接口；已有明确决定直接引用 D；未决关键取舍交用户确认，S3 继承限制，草稿可继续。
5. `PARTIAL` 必须列“已确认字段”和“阻塞字段”；下游开发 只能实现已确认部分，并在 README/启动日志标未覆盖。
6. S2 先改，S3/下游接口设计/下游开发 后改；同一轮变更内完成回写，禁止下游先改再补 S2。
7. `READY` 的证据至少包含：接口文档章节、调用环境、调用时间、真实响应；fixture、mock、示例 JSON 不算证据。
8. 写接口、批量导入、删除、审批类接口默认不纳入自动流程，除非有明确授权和幂等/回滚设计。

## 概念对齐

### 五维

| 业务本体 | OIO 字段 |
|---|---|
| 对象 | `BOT` / `botScaleId` |
| 业务 | `BD` / `bdScaleId` |
| 工作 | `BW` / `bwScaleId` |
| 专业 | `DS` / `dsScaleId` |
| 业务流程 | `BP` / `bpScaleId` |

### 平台对象类型背景

抽取对象类型或核对资源所属对象时，按需读取 [平台对象类型与基础直接关系](platform-object-type-relations.md)。用 BL 分析基础层级范围、BB 分析基础业务关联，保留方向与基数。路径使用和关系依据写在 feature-map.md 的功能数据口径及相关 DF 的“口径与来源”中，不在本文件重复维护，也不另建关系编号清单。关系分类码不是平台唯一标识；背景未覆盖不等于平台缺失，同类型不等于资源满足需求、路径可达不等于实例可关联或数据可取。只维护基础直接关系，跨多跳由基础边推导；该背景不替代真实对象类型 ID、实例关联、资源清单或接口证据。

### MBU / PT / BO / BOT

| 概念 | 说明 |
|---|---|
| MBU | 业务节点；接口中也称 `datasetConcept` |
| PT | 业务数据集；资源类型常见 `dataset_pt` |
| BO | 对象实例（某口井、某个圈闭） |
| BOT | 对象类型（井、圈闭） |
| KG0 / KG1 | 通用定义 / 企业实例 |
| `instanceSourceCode` | `REC`、`DATA`、`MASTER` |

### C/IPOMSQ 与接口字段

接口没有平铺的 C/IPOMSQ 字段，按以下结构映射：

| 槽位 | OIO 承载 |
|---|---|
| C | `context`、`objectDataList`、权限 |
| I | `context.inputFRuirements`、`resources` |
| P | `instanceResourceList`、组件接口 |
| O | `context.outputFRuirements`、`outputDatasetNames` |
| M | `context` 边界/前置/触发/最低判定 |
| S | `resources` 标准/案例、`sample` |
| Q | `metricsList.rules/validRanges`、`resources.condition` |

> 业务资料可能写成 I/O/P/Q/S 或 IPOMSQ；统一按 C+IPOMSQ 理解，但不要把这些字母当接口字段名。

## OIO 接口目录

> 以下为接口参考，非当前平台已验证事实；使用前核对本次环境、版本和官方接口文档。无需依赖未随包提供的网关文件。

### 鉴权与五维

| 用途 | 方法/路径 |
|---|---|
| 取令牌 | `POST /auth/oauth/token` |
| 当前用户权限 | `GET /admin/v3/me/permissions` |
| DAC 对象属性 | `GET /admin/api/v2/dac/business-objects/attributes` |
| 五维全部映射 | `GET /bd-model/api/v2/scale/scales/by-name` |
| 单维精确取 ID | `GET /bd-model/api/v2/scale/scales/ids` |
| 刻度搜索/树 | `POST /scale/scales/search`、`GET /scale/scales/tree` |
| 对象类型 | `POST /bd-model/api/v2/scale/bots/search` |

### MBU

| 用途 | 方法/路径 | 限制 |
|---|---|---|
| MBU 搜索 | `POST /bd-model/api/v2/business/mbus/search` | 五维 ID + keyword；最大版本、启用中 |
| MBU 详情 | `GET /bd-model/api/v2/business/mbus/{mbuId}` | 名称 + 五维 |
| MBU 信息卡 | `GET /bd-model/api/v2/business/mbus/{mbuId}/panorama` | 角色、部门、描述、资源统计 |
| MBU 资源关系 | `GET /bd-model/api/v2/business/mbus/{mbuId}/resources` | L2 资源模型 |
| MBU 语义包 | `POST /bd-model/api/v2/instance/resource-data/mbu-resources/search` | `context` 等 |
| 输出 PT 名称 | `POST /bd-model/v2/business/mbus/output-datasets` | 只有 PT 名称，无字段 |
| MBU 选项 | `GET /bd-model/api/v2/business/mbus/options` | 不替代详情 |

### 对象、模型、组件

| 用途 | 方法/路径 |
|---|---|
| 按 BOT+对象查属性 | `POST /master/api/v4/bo/bos/parameters/search` |
| 按 boId 批量查属性 | `POST /master/api/v4/bo/bos/attribute-maps/search` |
| 对象关系/图谱 | `GET /master/api/v4/bo/bo-relations`、`GET /master/api/v4/bo/bo-relations/graph/{boId}/{depth}` |
| 资源模型 | `POST /bd-model/api/v2/model/resource-models/by-concept/search` |
| 模型字段/存储 | `GET /bd-model/api/v2/model/resource-models/{id}/fields`、`.../storage-structure` |
| KG1 实例 | `GET /bd-model/api/v2/instance/resource-data/instances?resourceModelId=` |
| 组件搜索/详情/参数 | `POST /component/v3/store/components/search-by-category`、`GET /component/v3/store/components/{id}`、`.../parameters` |
| 业务组件模型 | `GET /bd-model/api/v2/model/business-components` |

### 数据资产与成果

| 用途 | 方法/路径 | 关键点 |
|---|---|---|
| 结构化成果表 | `POST /resources/api/v3/assets/structured/table/search` | query `dataset`/`bo` 必填；body `boType`/`resultFields`；返回 `headList`/`dataList` |
| 结构化数据分页 | `POST /resources/api/v3/assets/structured/data/search` | 按数据集分页 |
| 非结构化文件 | `POST /resources/api/v3/assets/unstructured/search` | `datasetName`、`fileExtList` 必填 |
| 智能问数 | `POST /resources/api/assets/v3/ask/answers` | 只读、写日志；只用于已验证 PT/字段 |
| 报告模板 | `POST /bd-model/api/v2/instance/report-templates/search` | 模板/章节查询 |
| 保存资源数据 | `POST /bd-model/api/v2/instance/resource-data` | 写接口；需权限/幂等评审 |

### 本次环境与接口目录

资源清单获取沿用包内 fetch_resource_model_list.py 的默认配置，可直接运行；它不等于各服务 OpenAPI 均已定位。接口核实优先采用用户提供或项目已采用的当期服务地址与文档；未提供时记录待补，不要求为默认清单下载额外配置环境变量，也不据历史接口示例猜测当前服务地址。按服务和业务关键字读取匹配接口片段，不把查到文档当 E2。没有网关或调用工具时按 E0/E1 记录，不要求安装未随包提供的基础设施。

## 字段映射

| PRD/MBU | OIO |
|---|---|
| MBU 名称/ID | `mbuName`、`standardName`、`mbuId`/`conceptId` |
| 业务域/对象/工作/专业/过程 | `bdScale`、`botScale`、`bwScale`、`dsScale`、`bpScale` |
| 对象实例 | `objectDataList[].id/name`、BO 接口 |
| 业务目标 | `context.businessObjective` |
| 输入/输出要求 | `context.inputFRuirements`、`context.outputFRuirements` |
| 最低判定/边界 | `context.minimumCriterion`、`businessBoundaryInclude/Exclude` |
| 触发/前置/角色 | `context.triggerConditions`、`preConditions`、`participantRoles` |
| 输出 PT | `outputDatasetNames`（仅名称） |
| 指标 | `metricsList[].name/code/rules/validRanges` |
| 数据资源 | `resources[].resourceType/condition/sample` |
| 实例资源 | `instanceResourceList[].model/instanceData` |
| 资源模型/字段 | `resourceModelId`、`/resource-models/{id}/fields` |
| 权限 | `/admin/v3/me/permissions`、DAC |

## 样例：圈闭储层物性孔隙度分析

| 项 | 结果 | 承载 | 状态 |
|---|---|---|---|
| 五维 | 勘探/研究/圈闭/储层地质/圈闭储层物性分析 | `scales/ids` | 需实测 |
| MBU | 圈闭储层物性孔隙度分析 | `mbus/search` | 需实测 |
| C | 圈闭实例 + 地质研究员 | `mbu-resources/search` | 需实测 |
| I | 地震属性孔隙度解释数据、测井完井解释成果表 | `structured/table/search` | PARTIAL |
| P1 | 孔隙度等值线绘制组件 | 组件接口 | 需组件 ID |
| P2 | GeoMap V4.0 | 无软件执行接口 | NO_API / P-MANUAL |
| O | 圈闭孔隙度平面等值线图 | 只能读输出 PT/成果 | NO_WRITE_API |
| S | SY/T 6385-1999、SY/T 6312-1997 | `resources` 标准/案例 | PARTIAL |
| Q | 假异常、边界效应 | `metricsList.rules` + 下游接口设计 规则 | PARTIAL |

业务语义完整，但 P2/O 无接口承载；这类缺口必须在 PRD 阶段暴露，不能留到 下游开发。

## 常见反例

| 反例 | 错在哪 | 正确做法 |
|---|---|---|
| 把 MBU 名称、五维名称直接当 ID | 名称可重复、可改名，不能当外键 | 用 `scales/ids`、`mbus/search` 取 ID 并记版本 |
| 一个 FR 只对一个 MBU | 一个需求常跨多个 MBU；不能强制一对一 | FR 与 MBU 多对多，拆成多个能力 |
| 只看 MBU 详情就认为 I/O/P 齐全 | 详情只有名称/五维，语义在 `mbu-resources` | 读 `context`、`resources`、`metricsList` |
| 把 `outputDatasetNames` 当输出字段 | 它只有 PT 名称，没有字段、类型、粒度 | 再查资源模型/成果表/字段 |
| 把 `resources.sample` 当全量数据 | 样例只用于理解格式和口径 | 业务数据走 `structured/table/search` 或数据集接口 |
| 组件有 ID 就认为能自动执行 | 组件是定义，执行可能仍靠 GeoMap 等客户端 | 区分 `P-API`、`P-MANUAL`、`NO_API` |
| 用 `askSql` 兜底所有查询 | 只读、依赖权限/字段解释、有日志与性能约束 | 只在已验证 PT/字段上做补充，不替代正式接口 |
| 把 `bo-relations` 当 SQL JOIN | 它描述对象关系/图谱，不保证行级外键与基数 | 需要 JOIN 时回到资源模型、字段和粒度核对 |
| 搜索返回 200 就标 `READY` | 未验证字段、权限、空结果、超时、数据量 | `READY` 必须有真实响应证据和失败语义 |
| 空结果直接解释为“没有数据” | 可能是无权限、过滤条件、时间窗、数据延迟 | 契约定义空/无权限/超时三种语义并分别处理 |
| 缺接口先写“预计/应该支持” | 把未知变成承诺，下游开发 会做出假实现 | 资料不足记未核；查证无承载才标 `NO_API`，引用决策或登记候选处置 |
| 下游接口设计 改了接口但不回写 S2 | 下游以 下游接口设计 为准，S2 失效，PRD 和代码漂移 | 先改 `s2/mbu-api-map.md`，再改 S3/下游接口设计/下游开发 |
| fixture 测试通过就称“已联调” | fixture 只验证内部逻辑，不验证平台行为 | README/验证记录明确“未联调”，补契约测试或实测 |

## 门禁

### PRD

- [ ] 每条 FR 有对象、目标、角色、输入、输出、验收；
- [ ] 每条 FR 有 MBU 候选或明确“待建模”；
- [ ] 一个功能涉及多个 MBU 时已拆开；
- [ ] 查证无承载的能力标 `NO_API` 并关联 Q/D 与受影响用途；资料不足记未核，不阻断无关业务设计。

### 下游接口设计

- [ ] 每个 MBU 有 `mbuId` 和五维 ID；
- [ ] C/IPOMSQ 已读；
- [ ] 每个 I/O/P 有接口/字段或明确缺口；
- [ ] 权限、空结果、无权限、超时已写；
- [ ] 没有把工具当组件、读接口当写接口。

### 下游开发

- [ ] 一个能力一个适配器，不直接拼 URL；
- [ ] baseUrl/tokenUrl 环境化；
- [ ] 401/403/空/超时/字段缺失有行为；
- [ ] fixture 不冒充真实成功；
- [ ] `NO_API` 在 README/启动日志可见；
- [ ] 主路径已联调，或明确“未联调”。

## 已知缺口

| 缺口 | 影响 | 处理 |
|---|---|---|
| MBU 资料无真实 ID/PT/字段 | 不能直接生成契约 | 运行时查询 OIO；查不到标缺口 |
| OpenAPI 非统一 ER/字段字典 | 跨服务 JOIN 无法自动确认 | 下游接口设计 逐字段核对 |
| MBU 接口以读为主 | 不能承诺“平台维护 MBU” | 归平台数据治理 |
| C/IPOMSQ 非一一对应 | 机械映射丢 M/S/Q | 用 `context`/`resources`/`metrics` 组合 |
| 软件工具无执行接口 | GeoMap 等不能自动调用 | `P-MANUAL`/`NO_API` |
| 图件/报告无生成写接口 | O 不能自动生成 | 外部工具/人工；接口只读 |
| 标准号无专用检索 | S 不能按标准号直查 | 从资源/文件找，标 `S-MANUAL` |
| BP 不是 L1–L6 流程树 | 流程细分不能自动展开 | L3–L6 写在 PRD/下游接口设计 |
| 鉴权入口与业务 HOST 可能不同 | 混用 401/404 | baseUrl/tokenUrl 分开配置并实测 |

## 模板

### S2：`mbu-api-map.md`

采用 [MBU 与接口映射模板](../assets/mbu-api-map-template.md)，不另设简版表。项目 MBU 引用号与真实平台节点 ID 分列，状态及证据遵循该模板；业务数据定义以 data-spec.md 为事实源，取数口径与直接关系见 feature-map.md。

### 下游接口设计：接口契约

```yaml
capability: "<能力名>"
FR: ["FR-001"]
mbu:
  id: "<mbuId>"
  name: "<MBU 名称>"
  version: "<版本>"
scales:
  bd: {id: "<>", name: "<>"}
  bot: {id: "<>", name: "<>"}
  bw: {id: "<>", name: "<>"}
  bp: {id: "<>", name: "<>"}
  ds: {id: "<>", name: "<>"}
endpoint:
  method: "<GET|POST>"
  path: "<path>"
  query: {}
  body: {}
  response: {}
  grain: "<粒度>"
  key: ["<主键>"]
  permission: "<权限>"
  failure:
    empty: "<空结果>"
    unauthorized: "<无权限>"
    timeout: "<超时>"
evidence:
  doc: "<OpenAPI 章节>"
  tested_at: "<时间/环境>"
  status: "未核 | READY | PARTIAL | NO_API | AMBIGUOUS"
```
