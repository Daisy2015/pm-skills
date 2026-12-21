# 压裂参数优选原型开发交接

> 文件名：`handoff.md`。只记录运行、资源和验证事实，不复制 PRD、页面规格或样例数据。

## 1. 启动与预览

| 项 | 内容 |
| --- | --- |
| 工作源 | `prototype/` 逐页 HTML（P-01-home.html、P-02-neighbor-compare.html、P-03-recommendation.html、P-04-plan.html）、`prototype/index.html`、`page-spec.md`、`sample-data.md`；数据定义对应 `s2/data-spec.md` v0.1、`s2/feature-map.md` v0.1、`s3/prd.md` v0.1 |
| 主预览 | `prototype/index.html` |
| 构建命令与结果 | 无需构建：纯静态 HTML/CSS/JS，无打包、无依赖安装。静态检查命令 `uv run s4-prototype-design/scripts/check_coverage.py --round examples/round-001 --check-only`，工作目录 `D:\MySpace\Local_pm_skill\merged-pm-skills`，退出码 0，输出「合计：错误 0，提醒 1（静态覆盖不代替实际渲染）」 |
| 启动方式 | 直接用浏览器打开 `examples/round-001/s4/prototype/index.html`（file:// 即可，无需服务器）；如需本地服务可在 `examples/round-001/s4/` 下运行 `python -m http.server 8000` 后访问 `http://localhost:8000/prototype/index.html`；入口路由为 /home、/neighbor-compare、/recommendation、/plan（页面根 data-page 逻辑标记） |
| 资源版本 | 设计资源来自 jura-app-ui-ux 设计资源包：`assets/variables/theme/tokens.css`（复制为 `assets/theme/tokens.css`）、`assets/fonts/` 字体文件；自写组件与布局样式 `assets/theme/app.css`、公共脚本 `assets/app.js`、模拟数据与计算 `assets/data.js`。当前工作区非 git 仓库，未记录 commit，版本以本次复制为准 |
| 模拟与未实现范围 | 全部业务数据为模拟（新井永页1-12HF 与 16 口邻井）；平台取数、方案持久化服务、权限与审批未接入（Q06、Q09），当前用 localStorage 模拟保存；导出为本机 CSV（UTF-8 BOM），格式与权限待业务确认；负责人：产品负责人 / 平台团队（待确认） |
| 新增依赖候选 | 无 |

### 预览来源（仅派生主预览填写）

不适用：主预览 `prototype/index.html` 为手工入口页，非派生构建产物。

## 2. 实际资源

| 类别 | 实际引用路径 | 用途 | 资源版本 | 加载 / 核验结果 |
| --- | --- | --- | --- | --- |
| 样式 | `assets/theme/tokens.css` | 设计系统色彩、字号、间距、圆角等 CSS 变量 | jura-app-ui-ux 当前副本 | 静态引用存在，路径核验通过 |
| 样式 | `assets/fonts/fonts.css` | 声明普惠体、Inter、IBM Plex Mono 字体族 | jura-app-ui-ux 当前副本 | 静态引用存在，路径核验通过 |
| 样式 | `assets/theme/app.css` | 业务页面布局、卡片、表格、表单、标签等组件样式 | 本次编写 v0.1 | 静态引用存在，路径核验通过 |
| 脚本 | `assets/data.js` | 模拟数据、筛选、评分与推荐计算、格式化 | 本次编写 v0.1 | 静态引用存在，路径核验通过 |
| 脚本 | `assets/app.js` | 状态存储（localStorage）、toast、CSV 下载、导航高亮 | 本次编写 v0.1 | 静态引用存在，路径核验通过 |
| 字体 | `assets/fonts/puHuiTi3/AlibabaPuHuiTi-3-55-Regular.woff2` | 中文常规字重 | jura-app-ui-ux 当前副本 | 由 fonts.css 引用，路径核验通过 |
| 字体 | `assets/fonts/puHuiTi3/AlibabaPuHuiTi-3-65-Medium.woff2` | 中文中等字重 | jura-app-ui-ux 当前副本 | 由 fonts.css 引用，路径核验通过 |
| 字体 | `assets/fonts/puHuiTi3/AlibabaPuHuiTi-3-75-SemiBold.woff2` | 中文半粗字重 | jura-app-ui-ux 当前副本 | 由 fonts.css 引用，路径核验通过 |
| 字体 | `assets/fonts/puHuiTi3/AlibabaPuHuiTi-3-85-Bold.woff2` | 中文粗字重 | jura-app-ui-ux 当前副本 | 由 fonts.css 引用，路径核验通过 |
| 字体 | `assets/fonts/inter/inter-var.woff2` | 拉丁字母与数字字体 | jura-app-ui-ux 当前副本 | 由 fonts.css 引用，路径核验通过 |
| 字体 | `assets/fonts/plexMono/plexMono-400.woff2` | 等宽字体常规字重 | jura-app-ui-ux 当前副本 | 由 fonts.css 引用，路径核验通过 |
| 字体 | `assets/fonts/plexMono/plexMono-500.woff2` | 等宽字体中等字重 | jura-app-ui-ux 当前副本 | 由 fonts.css 引用，路径核验通过 |

> 只列实际加载的样式、脚本、字体、图标和图片，包括传递引用与已实测的动态资源；无外部文件时说明理由，不填假资源。

## 3. 验证与限制

| 检查 | 结果与证据 | 未验证项、影响与关闭条件 |
| --- | --- | --- |
| 逐页与主预览构建 / 加载 | 无需构建；静态引用检查通过（见第 1 节命令与结果）；`prototype/index.html` 与四个页面均存在且相对路径资源齐全 | 未在真实浏览器执行渲染加载与视觉走查（需本地浏览器打开 file:// 或本地服务验证）；关闭条件：桌面 1440×900 浏览器打开无资源 404、四页可互相导航 |
| 样例路径及鼠标、Tab/Enter/Esc、保存/取消/返回 | Node 脚本核对 `assets/data.js`：默认筛选命中 7 口、近 5 年 11 口（1 口缺数）、直井+近 1 年 0 口；默认 Top 3 排名 100.0/73.1/45.4，8 项推荐值与 SD-03 一致；Top 5 重算值与 SD-03 一致 | 按钮点击、键盘 Tab/Enter/Esc、保存/确认/导出/重新优选的浏览器交互未实测；关闭条件：按 `sample-data.md` SD-01 至 SD-04 逐项人工走查并记录 |
| 业务与组件状态、目标视口 | 已实现初始、空、错误、只读、处理中禁用、缺数与校验提示等 DOM 状态；响应式规则写在 app.css（≤860px 与 ≤560px 断点） | 未做真机/浏览器视口截图验证；关闭条件：1440×900、1280 宽与窄屏抽查 |
| 覆盖自检与 page-spec 界面映射 | 静态覆盖检查退出码 0，错误 0，提醒 1（静态检查不替代渲染）；页面标注、DF 追溯、覆盖表、样例场景与资源清单核验通过；界面映射由脚本生成到 `page-spec.md` 末尾（49 行）；`assets/data.js`、`assets/app.js` 与五个 HTML 内联脚本均通过 Node 语法检查 | 未执行运行时动态加载实测（本原型无远程请求）；关闭条件：若后续接入平台接口再补实测 |

## 4. 后续事项

引用 `page-spec.md` 的回写记录和 Q/D：方案编号格式与导出格式待 Q09 确认；平台取数、持久化与权限待 Q06、Q09 关闭。S2 数据修订：无。资源包修改交维护方；新增依赖候选：无；不自行进入后续开发或修改工作台阶段状态。静态检查、实际走查、业务确认和正式接受是不同结论，不相互替代。
