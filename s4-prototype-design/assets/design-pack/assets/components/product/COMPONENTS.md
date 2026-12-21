
> **尺寸口径（2026-11-30 用户确认）**：契约里的 `size` 只是画板实测的**参考值**，不是实现约束。
> 所有组件必须随栅格 / 容器自适应：宽度用 flex 或 `width: 100%`，高度由内容 padding 决定；
> 只有「控件档位」（如 Trigger 40/32、Switch 44×22、Checkbox 16）才写死，因为它们本身就是定值档。
> 新增组件时写 `size: "auto"` + `sizeHint` 说明自适应规则。
# JuraWorkSpace 组件契约（两层）

抽出时间：2026-11-27 · 来源：MasterGo《JuraWorkSpace - V4.2》`193434043737060`（产品快照 298 条）+《Jura Design System V2.0》`6acd9df2cc2903e7c2304916`（公共快照 441 条）

## 一、两层 + Jura 内分基础/业务（2026-11-30 修订）

**判定标准**：不是「任何智能体都会用」，而是「**任何产品 / 项目**都会用」。Jura 公共规范要服务 JuraWorkSpace、后续协同类产品、钻井工作台等多个产品。

| 层 | tie | 判据 | 位置 | 允许做什么 |
| --- | --- | --- | --- | --- |
| **Jura 基础组件** `base` | 公共 | 不带业务语义，任何产品都会用 | `assets/components/`（`base` 与产品区块同目录） | 只用 `jura-*` 类名；外观只由 Jura 变量决定；不出现 `rp-/ws-/dg-/oc-` |
| **Jura 业务组件** `business` | 公共 | 带业务属性，但会在多个产品里重复出现 | 同上 | **必须由基础组件拼装**（按钮/输入/标签/头像用基础件），不得自带底层控件样式；不带产品前缀 |
| **产品组件** | 产品 | 只属于 JuraWorkSpace | `assets/components/product/` | 组合 Jura 组件 + 产品结构；颜色/字号走 `--tone-*` 或 Jura 变量 |

### 「业务组件」在两层的分工（R26 · 2026-12-01）

| | UI 层业务组件（本仓库） | 开发层业务组件（前端工程） |
|---|---|---|
| 交付物 | **样式 + 布局 + 状态外观** | **功能 + 接口 + 数据流** |
| 逻辑/接口 | 没有 | 有（props / events / slots / 服务调用） |
| 外观 | 以此为准 | 可能不同，需按 UI 调整 |
| 契约字段 | `props` / `states` / `anatomy`（可改） | `devApi`（**只读**，UI 不得删改） |

装配时的铁律：**外观按 Jura 执行，开发给的 `props` / `events` / `slots` / `data-*` / `id` / `aria-*` 一个都不能删**；视觉与接口冲突时保留接口、用 Jura 样式包住它。门禁 `check_components.py` 的 3.8 节会检查 `devApi.hooks` 里的钩子是否仍在片段里，删了直接失败。

`tier` 取值：`base` / `business` / `product`。基础组件另标 `neutral`（markup 是否已全部 `jura-*`）；业务组件另标 `tierReady`（是否已由基础组件拼装）。门禁 `check_components.py` 会校验。

**演进路径**：产品层组件被第二个产品复用时 → 上移 Jura `business`，先中性化 markup，再改用基础组件拼装。

### 当前状态

| 分类 | 数量 | 说明 |
| --- | --- | --- |
| Jura 基础组件 | 23 | **23 个全部中性化**（`neutral: true`）：`JURA-01/02/03/05~10`（V2.0 快照）+ `JURA-11~18`、`JURA-21~26`（2026-11-30 从产品层迁入并改名 `jura-*`） |
| Jura 业务组件 | 6 | **全部已由基础组件拼装**（`tierReady: true`）：`JURA-19` 行内提示条、`JURA-20` 工作空间详情、`JURA-27` 结论卡、`JURA-28` 资源面板分组、`JURA-29` 证据链面板、`JURA-30` 今日清单面板 |
| 产品组件 | 15 | `WS-01~14`、`WS-22` |

> 旧说法「5 个产品壳归公共层」已作废：`WS-01 产品侧栏` 判为产品专属，已移回产品层。

## 二、本轮抽出的 14 个组件

| ID | 组件 | 层 | 尺寸 | 关键状态 | 设计稿证据（节点 / 盒子） |
| --- | --- | --- | --- | --- | --- |
| WS-01 | ProductSidebar 产品侧栏 | 公共(DS 同名) | 264×1080（收起 72） | 展开 / 收起 / 选中 / tooltip | `1329:024829` 0,0,264,880 |
| WS-02 | Composer 输入主操作区 | 产品 | 1158×150 / 1156×108 | home / chat 两种变体；空态、有字、已选智能体 | `1329:024829` 513,285；`1329:048887` 515,851 |
| WS-03 | ContextChip 上下文胶囊 | 产品 | 28 高 | 默认 / 已选（底色外扩 13px）/ 填充 | `1329:024829` 549,395 起，间距 35 |
| WS-04 | AgentChip 输入框智能体胶囊 | 产品 | 108×28 | 显示 / 隐藏 | `1329:024830` 576,347 |
| WS-05 | CapabilityCard 能力卡 | 产品 | 271×261 | 默认 / hover / 选中（2px `#3482ff`） | `1329:024829` 512,507 |
| WS-06 | ChatBar 会话顶栏 | 产品 | 1656×64 | 默认 / 菜单展开 | `1329:048887` 264,0 |
| WS-07 | MessageBubble 用户气泡 | 产品 | 200×44 | 单行 / 多行 | `1329:048887` 1472,104 |
| WS-08 | AnswerCard 分析与推理过程卡 | 产品 | 1158×506 | 默认 / 操作行 hover | `1329:048887` 513,189 |
| WS-09 | StatusBar 证据链状态栏 | 产品 | 1656×56 | 正常 / 告警 | `1329:048887` 264,960 |
| WS-10 | ContextMenu 会话菜单 | 产品 | 178×176 | 关闭 / 展开 / item hover | `1329:048888` 1685,64 |
| WS-11 | Toast 轻提示 | 产品 | 自适应 | info / warn | 页面内联实现 |
| WS-12 | HeroBlock 首页主视觉 | 产品 | 1158×210 | default | `1329:024829` 513,39 |
| WS-14 | WorkspaceCard | 产品 | 544×164（组件）/ 517×157（我的工作画板）| default / hover / focus-visible / starred | MG Card 组件集 178:23285 → 332:08130；画板 1043:220120 |
| WS-13 | CapabilitySection 能力区 | 产品 | 1160×279 | default | `1329:024829` 512,489 |
| WS-22 | AgentRunPage 智能体运行页 | 产品 | 1920×1080（五区外壳）| default / res-closed / list-closed / evi-open / gap | 自绘（PRD V1.3 §6.1），`#/diagnose`、`#/judge` 两页落地 |
| JURA-01 | Button 按钮 | 公共 | 40/32/24 三档 | 6 类 × 5 态 | `1329:048887` 1626,913（发送键） |
| JURA-02 | Tag 标签 | 公共 | 42×24 基准（页面 68×24） | 5 种 status | `1329:024829` 696,527 |
| JURA-03 | Icon 图标 | 公共 | 16/20/32 | — | 410 个，见 `assets/tokens/icons/` |

## 三、产品组件契约要点

### 本轮按 MG 组件校正的三条（用户 m05851 指令）

1. **「历史会话」是标题，不是条目**：`<h2 class="ws-history__head">`，无 hover 底、无指针、不可聚焦、不参与 tab 序。
2. **历史项图标常驻空槽、只做淡入**：图标 `width:16px` 常驻（`opacity:0`，hover/`:focus-within` 时 `opacity:1`，120ms linear），文字位置恒定在 x=56，**不会因 hover 抖动**。代价：静止态文字比设计稿（x=32）右移，属用户明确选择的稳定性优先。
3. **收起/展开键方向随状态变化，不固定**：展开态 `snwe/panel-left` 指左（暗示“会向左收”），折叠态 `transform: scaleX(-1)` 指右（暗示“会向右展”），过渡 220ms；折叠态 hover 时 logo 淡出、该按钮浮出（24×24 白色圆钮），避免图标压在 logo 上。

**WS-01 ProductSidebar**
#### 选中态（按 MG `357:14902` / 折叠 `817:072679` 逐项对齐）

| 属性 | 组件值 | 实现 |
|---|---|---|
| 尺寸 | 232×48（折叠 48×48） | 一致；右边线改用 inset 阴影，避免 border 吃掉 1px 导致内容列 231 |
| 底色 | `#EAF3FF` | `--color-surface-selected` |
| 描边 | `1px #8DBAFF` | `--color-border-selected`（基态 1px 透明，选中不跳动） |
| 文字 | `#1769FF` 16/500 | `--color-action-primary` |
| 图标 | 20 图标位 + **填充变体（两色）** | 用用户提供的 `*,填充.svg`：品牌蓝→`currentColor`、**白色细节保留 `#FFFFFF`**，以 **inline SVG** 渲染（CSS mask 只能单色，会把白色镂空吃掉变实心块）；填充与描边的 viewBox 取同一包围盒，切换不缩放 |
| 指示条 | 3×32 `#1769FF` r3，left 0 / top 10 | 实现 `left:-1; top:9`，补偿 1px 透明边框所带来的 1px 偏移 |

首页与对话页按设计稿**不点亮任何导航项**；只有 `我的工作 / 我的智能体 / 我的成果` 命中路由时进入选中态。

槽位：`navItems`（4 项）、`historyGroups`（置顶/今天/近一周）、`user`；两种状态：`expanded` 264 / `collapsed` 72。

尺寸与内距（**以 MasterGo 组件为准**，2026-11-27 重读 `990:80783` / `990:81807` / `357:14870` / `357:14902` / `1329:80328` / `1329:80641`）：

| 部位 | 展开 | 折叠 |
|---|---|---|
| 外壳 | 264×1080，`padding:16`，`border-right:1px --color-border-default`，渐变 176deg 三档 | 72×1080，`padding:16 0`，渐变 180deg 两档 |
| 内容列 | 232 | 48 |
| 品牌行 | logo 48 + 字标 18/Inter-700 + 收起键 32×32(r8)，`padding-bottom:16`，gap 8 | 仅 logo，居中 |
| 导航项 | 232×48，`padding-x:16`，gap 12，r12，图标 20（墨迹 16） | 48×48，居中，图标居中 |
| 导航间距 | 8 | 8 |
| 历史项 | 232×38，`padding:8 16`，r8，字号 14 | 隐藏 |
| 账户区 | `padding-top:16` + 上边框，头像 40，姓名 15/700，职务 12/400 | 仅头像，居中 |

选中态：底 `--color-surface-selected`、1px `--color-border-selected`、文字/图标转 `--brand`，左侧 3×32 品牌色指示条（`Active Indicator`，`left:0; top:50%; margin-top:-16px`）；图标切 fill 变体。
历史项：静止无图标、文本贴左（设计稿 x=32）；hover 才出现会话图标 + 置顶 + 更多，底色 `--hover-tint`。

交互规格（无特别说明处按 Ant Design / Element Plus 惯例，见 `assets/design-system/INTERACTIONS.md`）：
- 折叠切换 220ms `cubic-bezier(.4,0,.2,1)`，宽度/内距/渐变一起过渡；状态写 `localStorage['jw.sidebarCollapsed']`；`aria-expanded` 与 `aria-label` 同步（收起侧栏 / 展开侧栏）。
- 折叠态：hover 或聚焦时在 logo 上浮出 24×24 展开键；点 logo 亦可展开；导航项 hover 200ms 后出 tooltip（右侧 12px，`role="tooltip"`），移出 / 滚动 / Esc 收起。
- 键盘：导航项为 `<a>`，历史项 `tabindex=0`，`:focus-visible` 用 `--color-border-focus` 2px 环；折叠按钮是原生 `<button>`。
- 主题：所有颜色/圆角/间距走主题层变量，切换 `data-theme` 只换值不改结构（R9）。

**WS-02 Composer**
两种变体共用外壳：`variant="home"` 底部是上下文胶囊行，`variant="chat"` 底部是 资源/附件/技能 三个 pill。
home：1158×150，输入区上沿 285、底部条 395..435；chat：1156×108，上沿 851。
右内边距 5、下内边距 6（发送键 1626..1666 / 913..953）；mic 在发送键左侧 27。
内部 textarea 目前是自绘，**未实例化 DS Textarea** —— 列为缺口。

**WS-05 CapabilityCard**
结构：图标（52 高，左 7）→ 标签胶囊（右上，68×24）→ 标题 20/500（margin 19）→ 说明 14/22 两行（固定 49 高，否则下面会被带上移）→ 分隔线（`#e5e9ef`，margin 7）→ 标签 13（margin 16）→ 实例行（margin 23，字号 14）。
选中态：2px `--palette-blue-500` 边框、底色 `#f7f9fd`、padding 收 1px（22 22 0 19）、实例文字变 `--brand` + 右侧 14px 对勾。

**WS-08 AnswerCard**
卡头（sparkle + 15px 标题）→ 内框（padding 14 17 37）→ 框外说明 → 操作行（33 高，`--color-surface-table-header` 底，圆角 6）→ 卡脚 4 个 14px 图标。
内框里列表宽度被设计稿收在 **286px**（`--answer-list-w`），段落却是整栏——按「结构 1:1」保留，改回整栏把变量设成 `100%`。
`--font-metric-fix`（默认 17px）用于补偿普惠体 2.0/3.0 的换行差异。

**WS-09 StatusBar**
徽标 64×24、底 `#f5f4ff`、描边 `#e0dbfe`、字 `#8170f7`、字号 10（比正文小一档，实测如此）。
标题与"最近事件"之间有 1px 竖分隔线；右内边距 15。

**WS-10 ContextMenu**
178×176 = 4 × 44；左内边距 20、图标 16、间距 12、字号 14；第四项 Delete 用 `--color-status-warning-foreground`。
定位：`top:64; right:58`，锚在三点按钮（中心 1835）下方。

## 四、校验

```bash
uv run assets/tools/check_components.py
```

它会做三件事：① 每个 `index.json` 里登记的 html 片段必须仍存在于 `preview/preview.html`（防片段与页面漂移）；② 片段里用到的类名必须在 `styles/` 里有定义；③ 每个组件必须在 `index.json` 里有证据（route + node + box）或显式标注缺口。

## 五、装配（页面怎么由组件拼出来）

页面不再手写，而是声明式装配：

```
assets/pages/
   _shell.html     外壳：head + 侧栏 + #view
   01-home.html    <!-- @include HeroBlock.html --> / Composer.html variant=home / CapabilitySection.html
   02-chat.html    <!-- @include ChatBar.html --> / MessageBubble / AnswerCard / Composer.chat / StatusBar / ContextMenu
   03-stub.html    未实现路由占位
```

```bash
uv run assets/tools/build_pages.py           # 生成 preview/preview.html
uv run assets/tools/build_pages.py --check   # 只比对，不写盘
```

- 输出仍是**单文件**：`@include` 在构建时展开，`file://` 双击可直接开，不需要 fetch 或运行时。
- 片段缩进按 `@include` 所在位置自动对齐；片段标签不配平会直接构建失败。
- 重建验证：与重写前逐字节相比只少 2 个空行；路由 home、home/agent-selected、chat/menu 三条渲染**逐像素差 0**，`/chat` 与设计稿 5.37 与重建前一致。

## 六、缺口

1. **图标无矢量**：DS 未导出 SVG，只有 32×32 PNG；页面 11 个内联 SVG 是手写近似（temp）。
2. **Button 只落地 3 类**：主按钮 / 图标按钮 / Ghost；虚框、线框、文字、Link 四类未实现。
3. **Toast 未拆片段**：仍在 `app.js` 里内联。
4. **能力卡不在 DS**：DS 没有 250–290 宽的卡片组件，这张卡是本产品独有的，别的产品不能直接当公共件用。


## 七、变量分层（硬规则）

组件只绑 `Jura Theme` 语义层，禁止直接绑 `Jura Foundation`。
门禁：`uv run assets/tools/check_binding_layer.py`。
规则全文与验证限制见 `assets/components/LAYERING-RULE.md`（旧 `design-system/S4-RULES.md` 未随本版本保留）。

## WS-14 WorkspaceCard（工作空间卡片，544×164）

> **两套真值，别混用**：组件集 `332:08130` 是 **544×164 / footer 52**；「我的工作」画板 `1043:220120` 里这一排卡是 **517×157 / footer 48**（列宽 517 由 3 列网格推导，页头更紧凑）。当前实现按**画板**落地（`#/work`），组件契约保留给 2 列/独立卡位的场景。

MG 权威件：Card 组件集 `178:23285` 的「Workspace Card / 我的工作」变体 `332:08130`。

| 区域 | 规格 |
|---|---|
| 容器 | 544×164、`background:#FFFFFF`、`border:1px #DCE6F2`、`radius:12`、`overflow:hidden` |
| Card Body | `padding:16px 16px 8px 16px`、`gap:12` |
| 图标盒 | 64×64、`background:#EAF3FF`、`radius:12`，内嵌 WorkspaceTypeIcon 64 |
| 标题 | `18px/700/26px`、`#1D2129`；右侧 16px 图标 `#86909C` |
| 描述 | `14px/22px`、`#86909C` |
| 标签行 | `padding:4px 0`、`gap:12`；Tag(Status=Default) + 3×3 圆点 + Tag + Tag(+N) |
| Card Footer | `height:52`、`padding:0 16px`、`border-top:1px #EBEEF2`；头像 24 圆 `#1769FF` 白字 11/600 + 姓名 14 + 3×3 点 + 日期 14 `#86909C` + 三点 15×3 |

**状态**：组件集只画了 default；hover 按 R12 用 Ant/Element 惯例补（描边转 `Border/Selected` #8DBAFF + `Shadow/Card`），focus-visible 同 hover。

**缺口**：① 首标签的 `Icon=true` 内嵌小图标未实现；② 组件只在类型标签与对象标签之间放一个分隔点，当前实现两两之间都放。

**数据**：`assets/data/work-cards.js`（`window.WS_WORK_CARDS`），渲染在 `assets/scripts/app.js` 的 `renderWorkCards()`，宿主页 `assets/pages/04-work.html`（`#/work`）。


## WS-22 AgentRunPage（智能体运行页，五区外壳，1920×1080）

> 这是**整页契约**，不是一个卡片。新增智能体页面时按它装配，不要再从零画壳子；`#/diagnose`（单井产量波动诊断）与 `#/judge`（单井产量异常研判·测试 B 版）都是它的实例，两者只差内容，样式与脚本零改动。

**模板**：`assets/components/product/../layouts/templates/agent-run-page.html`（带 `{slot}` 占位，直接复制改文案）

### 一、六区位与几何（不可改）

| # | 区位 | `data-zone` | 尺寸 | 变量 | 说明 |
|---|---|---|---|---|---|
| ① | 图标轨 | `rail` | 72 × 全高 | `--zone-rail` | logo 48 + 导航项 48×48 + 头像 40 |
| ② | 顶栏 | `head` | 64 高 | `--zone-head` | 返回 + 智能体图标 40 + 名称/范围提示 + 上下文条 40（内控件 32）+ 右侧三动作 |
| ③ | 对象范围 | `res` | 276 宽 | `--zone-panel` | 四组手风琴：scope / data / local / output |
| ④ | 内容区 | `content` | 限宽 960 居中 | `--zone-content` | 缺数警告带 + 结论卡 + 凭什么表 + 动作行 |
| ⑤ | 今日清单 | `list` | 400 宽 | `--zone-list` | 头 52 + 搜索 + 筛选 + 批量 + 卡片 + 底栏；可收起 |
| ⑥ | 证据链 | `evi` | 36 高（展开自适应，上限 300/42vh） | `--zone-evi` / `--zone-evi-open` | 底条常驻，面板向上展开 |

### 二、硬约定（门禁会查）

1. 根节点：`<section class="ws-page ws-page--dg" data-page="{route}" data-prefix="{prefix}" hidden>`；变体可再加自己的类（如 `ws-page--judge`）。
2. **所有 id 必须是 `{prefix}-xxx`**：`res`、`data-toggle`、`list`、`list-restore`、`evi`、`evi-toggle`、`evi-panel`、`search`、`filter-type`、`filter-sort`、`picked`、`batch-confirm`、`batch-ignore`、`items`。`interactions.js` 的 `bindWorkspacePage(page)` 按 `data-prefix` 取节点，页面**不需要写任何 JS**。
3. 区位顺序固定，`data-zone` 值不变；`assets/tools/check_zones.py` 会校验两页以上的区位与 tokens 一致。
4. 宽度/高度一律走 `--zone-*` 变量，禁止在页面里写死 px。
5. 手风琴必须四组齐全（`data-group=scope|data|local|output`），默认只展开 `data`。
6. 缺数一律显式：顶部 `.dg-warn` 写「不具备（缺 R-DATA-xx …）」，证据链「缺口」组同步。

### 三、槽位

`{route}` `{prefix}` `{agentName}`（顶栏与上下文条**同值**）`{agentIcon}`（优先用 `assets/images/product/agents/` 里的智能体图标）`{scopeHint}` `{scopeLabel}` `{paramLabel}` `{gapBanner}` `{cardHead}` `{conclusionFields}` `{whyTable}` `{actions}` `{listHead}` `{listSearch}` `{listFilters}` `{listBatch}` `{listItems}` `{listFoot}` `{eviBar}` `{eviGroups}`。

### 四、已实现的交互（页面白拿）

对象范围手风琴 · 资源面板收起/恢复（把手贴边） · 清单收起/恢复 · 清单搜索实时过滤 · 类型/排序下拉 · 勾选计数联动批量按钮 · 批量确认/忽略（带确认框） · 证据链开合 · 顶部三动作（人员/工作空间/面板） · AI 悬浮球拖拽与位置记忆。

### 五、新增一个智能体页面的步骤

1. 复制模板到 `assets/pages/0N-<agent>.html`，改 `@page` 路由与 `data-page`；
2. 换 `prefix`（如 `jd`），全文替换 id 前缀；
3. 换 `agentName` / `agentIcon` / `scopeHint` / 上下文条两段；
4. 填五区内容（资源清单、结论卡、凭什么、清单卡片、证据链四组）；
5. `app.js` 里加 `PAGE_OF` 与 `PAGE_TITLE` 两条映射；
6. 跑 `build_pages.py` + 十一门禁。

### 六、缺口

- 业务动作（确认/改判/挂起/结案/留痕）仍是静态按钮；
- 「已处理 N」与清单统计是静态数字；
- 结论卡九字段的「缺什么」被提到顶部警告带（用户要求），与 PRD 字段顺序不同但信息不丢。

## 通用控件（JURA-11 ~ JURA-15，2026-11-30 补齐）

整理页面时把「反复出现、且各页长得一样」的控件抽出来，避免每个页面各写一套。

| 组件 | 名称 | 片段 | 用在哪 | 关键规格 |
|---|---|---|---|---|
| `JURA-11` | 下拉选择器 Select | `Select.html variant=trigger` | 报告页上下文条（对象/模板）、弹窗字段、诊断页筛选 | 触发器两种尺寸：上下文条 **32**、表单 **40**；菜单交给 `WS.ui.menu` |
| `JURA-12` | 徽标、计数与 chip | `Tag.html` | 我的工作卡片徽标、资源组计数、大纲确认 chip、清单状态角标 | 四形态：实心徽标 / 计数 / 描边 chip / 状态角标（标签已归 JURA-02） |
| `JURA-13` | 表单控件组 Field | `Field.html` | 新建报告弹窗（三模式）、大纲确认写作指令 | 输入 40、文本域自适应、单选卡两列、上传区 96 |
| `JURA-14` | 折叠卡 CollapseCard | `CollapseCard.html` | 大纲确认 MBU 卡、运行页资源组 | 头 44/48，箭头旋转 180°；组体可为键值表或树 |
| `JURA-15` | 清单项卡 ListItem | `ListItem.html` | 诊断页 / 研判页「今日清单」 | 头徽标行 + 标题 + 依据 + 元信息，96 高 |

### 页面 → 组件矩阵

| 页面 | 外壳 | 用到的产品组件 |
|---|---|---|
| `/home` | WS-01 侧栏 | WS-12 Hero、WS-02 Composer、WS-13 能力区、WS-05 能力卡、JURA-12 标签 |
| `/chat` | WS-01 侧栏 | WS-06 ChatBar、WS-07 气泡、WS-08 回答卡、WS-02 Composer、WS-09 状态条、WS-10 菜单 |
| `/work` | WS-01 侧栏 | WS-14 工作空间卡、JURA-12 标签、WS-22 入口 |
| `/report` | WS-22 五区外壳 | JURA-11 选择器、JURA-12 标签、JURA-13 表单、JURA-14 折叠卡、WS-03 弹窗 |
| `/report/outline` | WS-22 五区外壳 | JURA-14 折叠卡（MBU）、JURA-12 chip、JURA-13 文本域、JURA-11 选择器 |
| `/diagnose`、`/judge` | WS-22 五区外壳 | JURA-15 清单项卡、JURA-12 状态角标、JURA-11 筛选、JURA-13 搜索框 |

> 规则：**页面里不许再出现未登记的控件样式**。如果某页需要一个新控件，先在这里加一行 + 一个片段文件，再在页面里用。

### 新建组件前的四步判定（R14）

```
① 公共组件库（公共）有同类吗？
     有 → 直接实例化 DS（改 props/变体，不复制实现）
     形态不够 → 提需求给设计侧补变体
② DS 没有 → 是结构性差异吗？（布局 / 业务结构 / 交互组合）
     不是 → 回到 ①，用 DS 组合表达
③ 是 → 落点：≥2 个智能体复用 → assets/components（公共层）
                 只在 JuraWorkSpace → assets/components/product（产品层）
④ 登记：index.json 一条 + 片段文件一个 + 本文件矩阵一行
        + commonRef（uses/extends）或 commonReviewed=no-ds-match + commonNote
```

判定记录（本轮 5 个新控件）：

| 组件 | 判定 | 依据 |
|---|---|---|
| `JURA-11` Select | `no-ds-match` | DS 只有 Button/Tag/Icon，无下拉选择器 |
| `JURA-12` Badge | 独立于 Tag | 只保留实心徽标 / 计数 / chip / 状态角标；标签角色已移交 JURA-02（2026-12-08） |
| `JURA-13` Field | `no-ds-match` | DS 无表单控件（Input/Textarea/Radio/Upload） |
| `JURA-14` CollapseCard | `no-ds-match` | DS 无折叠卡 |
| `JURA-15` ListItem | `no-ds-match` | DS 无清单项卡（取自 MG 校核页问题清单） |

> 2026-12-08 已收敛：标签统一走 `JURA-02`（状态 + 业务变体），`JURA-12` 只保留徽标 / 计数 / chip / 状态角标。

## 智能报告流程组件（JURA-19 / JURA-20，本产品专用）

| ID | 名称 | 文件 | 尺寸 | 说明 |
|---|---|---|---|---|
| JURA-19 | DoneTip 行内提示条（完成 / 缺数警告） | 未入包（待补） | 1204×60 | 成功底卡片 + 关掉 + 主行动「退出编辑空间」；落产品库（用户 2026-11-30 确认） |
| JURA-20 | WsDetail 工作空间详情面板 | `assets/components/product/WsDetail.html` | 1848×199 | 头部按钮开合，8 字段 + 标签 + 描述；落产品库（用户 2026-11-30 确认） |

## 公共组件（新增于 2026-11-30，落点已确认：全放公共库）

| ID | 名称 | 文件 | 关键尺寸 | 来源参考（R20） |
|---|---|---|---|---|
| JURA-21 | Pagination 分页 | `assets/components/Pagination.html` | 按钮 40×40、r8 | Ant Design 5：保留三件套，去掉条数/跳页 |
| JURA-22 | Tabs 页签 | `assets/components/Tabs.html` | 行 56、指示器 3 | Ant Design 5 line 型：保留 tablist 语义 |
| JURA-23 | Avatar 头像 | `assets/components/Avatar.html` | 22 圆、组 gap 4 | Material 3：字母头像 + 叠加 +N |
| JURA-24 | EmptyState 空状态 | `assets/components/EmptyState.html` | 插画 430×540 + 信息区 | Ant Design 5 Empty：四段式语义 |

四个组件都是**先补库、再回填页面**的顺序产物：此前它们只以 `.ws-pager` / `.ws-tabs` / `.rp-ava` / `.rp-empty` 手写在页面里，没有契约、没有变体、改一处就得全站搜。

契约均带 `reference: {source, kept, changed, notCopied}`（R20 硬要求），缺失即视为未完成。

## 分层（两层制，2026-11-30 定）

| 层 | 含义 | 落地位置 | 数量 |
|---|---|---|---|
| **Jura 层** | 设计系统已发布组件（`origin: ds`）+ 跨产品复用的自建组件（`origin: jura`） | `assets/components/*.html` | 17（其中来自 DS 10） |
| **产品层** | 仅本产品使用的组件 | `assets/components/product/*.html` | **14** |

Jura 不是独立层：《Jura Design System V2.0》本身就是公共层。`origin` 只标注来源，判定只看 `layer`。

判定顺序（R14）：先查公共层有没有同类 → 有就实例化（不许复制实现）→ 没有再看复用范围，≥2 产品用进公共层，否则进产品层；落点由用户拍板（R15）。

> 分层趋势：**公共层应是多数、产品层应是少数**。2026-11-30 完成中性化（22→23 基础件全中性化）、5 个业务件全部改为基件拼装，并把结论卡 / 资源分组 / 证据链面板 / 今日清单抽成 Jura（29 / 15）。

### JURA-26 Tooltip · 悬停提示（2026-11-30 新建）

此前只有 `data-tip` 属性，`ui.js` 里没有任何实现——悬停无提示。现在补齐：

```html
<button class="jura-icon-btn" data-tip="全屏" aria-label="全屏">…</button>
```

- 行为在 `assets/scripts/ui.js`（hover 延迟 320ms、focus 即时、Esc/滚动/尺寸变化隐藏）
- 单例浮层 `#jura-tip` 挂 body，`position: fixed`，不受父容器 `overflow: hidden` 裁剪
- 默认在触发元素上方 8px；顶部空间不足自动翻到下方；左右夹取 8px，不出视口
- 无障碍：显示时给触发元素加 `aria-describedby="jura-tip"`
- 规则：**所有只有图标的按钮必须同时有 `aria-label` 与 `data-tip`**（内容一致）

### JURA-27/28/29 · 结论卡 / 资源面板分组 / 证据链面板（2026-11-30 抽取）

三者的共同点：**同一结构在多个页面各写一遍，差异只在数据**（R24）。抽取后页面只装配，改组件即全站生效。

| ID | 组件 | 片段 | 组成（全部来自基础件） | 页面 |
| --- | --- | --- | --- | --- |
| JURA-27 | ConclusionCard 单井结论卡 | `ConclusionCard.html` | `jura-type` 类型标 + `jura-lvlchip` 等级 + 八字段栅格 | `/diagnose`、`/judge`（「凭什么」表因列数不同留在页面） |
| JURA-28 | ResourceGroup 资源面板分组 | `ResGroup.html` | `jura-count` + `jura-ico`（`jura-ico`）+ `rp-mini` 动作组；4 变体 scope/data/local/output | `/report`、`/diagnose`、`/judge`、`/report/outline` |
| JURA-29 | EvidencePanel 证据链面板 | `EvidencePanel.html` | `jura-evi__tab` 三页签 + `jura-evi__table` 结果表 + 状态标 | `/report`（`interactions.js` 的 `renderEvidence()` 填表） |
| JURA-31 | 应用侧栏（含底部账号菜单，R32） | 公共 · 业务 | `assets/components/AppSidebar.html` |
| JURA-32 | 侧栏导航项 | 公共 · 基础 | `assets/components/NavItem.html` |
| JURA-30 | Worklist 今日清单面板 | `Worklist.html` | 头（标题+计数+已处理+全屏/收起）+ `jura-search` 检索 + 两个筛选 + 批量行 + 清单插槽（`JURA-15` × N）+ 脚注 | `/diagnose`（37 条）、`/judge`（29 条） |

装配能力补充：`build_pages.py` 支持**插槽**——`@include X.html … slot=1` 之后的 `<!-- @endslot -->` 之前的内容会填进片段里的 `<!-- @slot -->`，插槽内还能再写 `@include`（资源面板的树/搜索框就是这么嵌的）。
| WS-39 | 智能助手面板 | 产品 | 侧栏 420 / 全屏 1080 | AiAssistant.html | 对话、引用、快捷提问、输入区 |
