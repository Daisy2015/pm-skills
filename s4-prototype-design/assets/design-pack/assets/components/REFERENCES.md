# 组件参考源与对齐规则（R20）

> 目的：当 DS 与产品库里都没有某个常规组件时，**先对齐业界通用做法**，再决定是否收进我们的库。
> 原则：借语义与交互，不借样式值——所有视觉必须落回我们的 token。

## 一、参考源（按优先级）

| 序号 | 参考 | 适合看什么 | 注意 |
|---|---|---|---|
| 1 | **Ant Design 5** | 表单、表格、分页、抽屉、步骤条、空状态的中后台语义 | 尺寸档偏大（32/40），要按我们 24/32/40 三档收敛 |
| 2 | **Arco Design** | 交互细节（受控/非受控、键盘导航、无障碍属性） | 颜色体系独立，不可直接取值 |
| 3 | **TDesign** | 中文语境文案与状态命名 | — |
| 4 | **Material Design 3** | 状态层（hover/focus/pressed 的叠色）、无障碍对比度 | 圆角与阴影口径不同，按 R19 换算 |
| 5 | **Radix / shadcn** | 无样式行为原语（Dialog/Popover/Tooltip 的焦点管理） | 只借行为，不借视觉 |

## 二、对齐规则（必须）

1. **颜色**：一律 hex → 反查 `assets/variables/theme/` 下的 `tokens.css` 与 `product-tokens.css`，唯一命中才写 `var()`；无对应则记 `[product]` + 原因，禁止新增无语义色。
2. **间距**：内部 padding/gap 只用主题层 `--spacing-padding-*` / `--spacing-gap-*`（R16）。
3. **圆角**：按 R19 六层取值（tag 4 / control 6 / input 8 / card 10 / modal 16 / dot 999）。
4. **字号**：只用 `--fs-*` 档位，不新增（当前 13/14/15 三档 + 18/20/24/30/32 标题档）。
5. **尺寸**：控件高度只用 24 / 32 / 40 三档；容器宽度随栅格自适应（R-尺寸口径）。
6. **状态**：hover / focus-visible / disabled / selected / loading 五态齐全；focus 只对键盘可见（`--shadow-focus` 或 `outline`）。
7. **无障碍**：可交互元素必须是 `button`/`a`（禁止 `div` + click），带 `aria-*`；键盘 Enter/Space 可达。
8. **文案**：中文，动词优先；空态/错误态给出下一步动作。

## 三、入库判定

| 情况 | 处理 |
|---|---|
| 常规件 + 全站 ≥2 个智能体复用 | 入 `assets/components/`（JURA-xx / WS-xx，按层） |
| 常规件 + 只在本产品用 | 入 `assets/components/product/`（JURA-xx / WS-xx，按层） |
| 一次性布局（图表区、证据分组） | 不入库，写 `allowlist.json` 的 `layout` |
| 只是某个组件的变体 | 并入既有组件（`states` / `variants`），不新建 |

## 四、参考记录格式

新增组件时，契约里补一条：

```json
"reference": { "source": "Ant Design 5 Pagination", "kept": ["总数/页大小/跳页三件套"], "changed": ["尺寸 32→24", "圆角 6→4"], "notCopied": ["分页器 CSS"] }
```

没有 `reference` 字段的常规件，`check_components.py` 视为未完成。
