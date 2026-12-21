# 产品需求工作流技能包

本目录为当前维护版本。按 S1 → S2 → S3 → S4 顺序完成需求、功能与资源映射、PRD 和原型；各阶段规则以对应 SKILL.md 为准。

| 阶段 | 入口 | 交付 |
| --- | --- | --- |
| S1 | [需求与方案](s1-requirement-solution/SKILL.md) | brd.md：背景、用户与场景、目标与验收、方案、MVP、边界、风险与待确认 |
| S2 | [功能与资源映射](s2-feature-resource-map/SKILL.md) | feature-map.md、data-spec.md；有已核平台内容时提供 mbu-api-map.md |
| S3 | [PRD 编写与审查](s3-prd-writer/SKILL.md) | prd.md：产品定位、产品方案、流程、功能与页面详设、规则状态、数据权限、异常、依赖发布、验收与待确认；review.md |
| S4 | [原型与页面设计](s4-prototype-design/SKILL.md) | page-spec.md、sample-data.md、逐页 HTML、handoff.md、界面数据映射；按需生成预览 |

## 精简约定

- 模板优先采用 `pm-skill-packages/` 的决策级表达；正文写结论、关键差异和下游必须知道的内容，操作说明留在 SKILL/references。
- 业务编号只保留 R、FR、BR、AC、P、DF、Q/D 及确有平台内容时的 CAP 等必要标识；角色、场景、指标、内部设计选择不强制编号。
- S1 不重复展开 PRD 级功能规格；S2 集中维护数据定义；S3 不复制接口清单；S4 用一张覆盖表加 HTML `functions` 核对双向关系。
- 质量自检、确认和正式接受分别记录，不在每份正文末尾复制整套检查表。空表可删除，但下游依赖的标题和字段不能省略。

## 使用方式

各技能包可以单独复制，代码不依赖其他技能包；业务输入仍按阶段承接。S2 需要 S1，S3 需要 S1/S2，S4 需要 S1/S2/S3，包括局部探索原型。缺少上游业务产物时返回对应阶段补齐。

分发时只复制 `s1-*`～`s4-*` 四个技能目录；`tools/`、`tests/`、`evals/`、`examples/` 是维护、测试与样例资料，不随技能包分发。

注入工作台上下文时，按包内约定读取上下文并写入本轮阶段目录。未注入时采用用户指定的产物根目录；未指定时按各技能包内的约定新建本轮目录（S1–S3 可默认 deliverables/round-001/ 并说明采用值），各阶段写入 s1～s4。历史轮次保留，修改事实源后同步引用和导出件。

S2 统一执行完整流程：先复用当期资源清单或运行包内获取脚本，再做需求与资源映射；每个功能给出承载方式，已有资源、节点或接口能覆盖的优先复用、不重复建设。获取失败或资料不全时完成业务口径并记录平台待补，不阻塞 S3 业务 PRD 和 S4 模拟原型。资源清单与对象关系背景均不等于接口实测证据。

获取脚本使用包内默认连接与登录配置，不必设置环境变量；参数/环境变量可覆盖。阶段执行时用 --out 指定本轮 s2/materials，凭证不写入交付物或日志。

SKILL.md 中的 `{{#context}}`、`{{^context}}`、`{{#previous_round}}` 等是 mustache 条件块，工作台注入上下文时渲染；未注入时按包内“独立运行”分支执行，不要把未替换的花括号变量当作真实路径。

S4 的高保真资源来自设计规范资源包。本仓库在 `s4-prototype-design/assets/design-pack/` 内置了一份版本固定的完整快照（manifest 版本 2.19.8，来源与许可信息见包内 manifest 与许可文件，已排除 `.git`）。资源定位、脚本调用、完整性核对与升级方式见 `s4-prototype-design/references/design-resources.md`。

## 目录

| 路径 | 用途 |
| --- | --- |
| s1-* ～ s4-* | 技能入口、参考资料、模板与包内功能脚本；可单独复制分发 |
| tools/ | 维护与评审用检查脚本（check_brd.py、check_trace.py） |
| tests/ | 检查脚本、包内导出与资源定位脚本、S2/S3 样例口径的回归测试 |
| evals/ | 触发评测用例 triggers.json（S1）、triggers-s2.json（S2）、triggers-s3.json（S3）、triggers-s4.json（S4） |
| examples/round-001/ | 四阶段交付样例 |

## 检查与维护

项目交付前按阶段检查：

```powershell
python -B -X utf8 tools/check_brd.py examples/round-001/s1/brd.md
python -B -X utf8 tools/check_trace.py --round examples/round-001 --stage s2
uv run s3-prd-writer/scripts/check_prd.py --round examples/round-001
uv run s4-prototype-design/scripts/check_coverage.py --round examples/round-001 --check-only
python -B -m unittest discover -s tests
```

S1 的 check_brd.py 只检查 BRD 结构与编号一致性；S2 用 tools/check_trace.py --stage s2；S3 用包内 s3-prd-writer/scripts/check_prd.py 检查结构、追溯与 review 结论（`--mode inventory` 输出上游清单与轮次差异）；S4 用包内 s4-prototype-design/scripts/check_coverage.py。工作流说明在各技能包内维护。静态检查使用标准库；平台获取需要 requests，Excel 读写需要 openpyxl。模拟和静态检查不替代真实接口联调或原型视觉走查。

S3/S4 的章节与平台状态衔接见 [承接矩阵](s3-prd-writer/references/upstream-handoff.md)。本仓库的精简模板样例见 `examples/round-001/`。
