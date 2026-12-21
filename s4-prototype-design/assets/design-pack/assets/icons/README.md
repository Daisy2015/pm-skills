# 公共图标调用

> 正式图标集：`assets/icons/public/`（538 个：525 来自 `公共图标.zip` + 14 个旧图标归一）。
> 116 个旧图标已全部映射到公共图标；`_legacy/` 已删除。
> 公共图标类已并入 `components/styles/jura.icons.css`，不再有独立 `icons.css`。

## 先查表，再调用

- 人看：`assets/icons/public/INDEX.md`，按分类/文件名/关键字搜。
- 机器读：`assets/icons/public/index.json`，含 `name / file / slug / style / category / sourcePath` 与语义别名。

## 页面写法

```html
<span class="jura-ico jura-ico--mask jura-ico--p-check-circle-solid" aria-hidden="true"></span>
```

- 尺寸默认 16×16；用 `--ico-size` 或样式覆盖。
- 颜色由 `currentColor` 决定，不在图标里写死。
- 纯图标按钮必须配 `aria-label` + `data-tip`。

## 语义别名（优先用）

| 含义 | 类名 | 文件 |
|---|---|---|
| 状态·成功 | `.jura-ico--status-success` | `check-circle_solid.svg` |
| 状态·警告 | `.jura-ico--status-warning` | `warning-circle_solid.svg` |
| 状态·错误 | `.jura-ico--status-error` | `close-circle_solid.svg` |
| 状态·信息 | `.jura-ico--status-info` | `info-circle_solid.svg` |
| 状态·中性 | `.jura-ico--status-neutral` | `minus-circle_solid.svg` |
| 趋势·上升 | `.jura-ico--trend-up` | `arrowup_outline.svg` |
| 趋势·下降 | `.jura-ico--trend-down` | `arrowdown_outline.svg` |
| 趋势·持平 | `.jura-ico--trend-flat` | `minus_outline.svg` |

## 规则

1. 先查 `INDEX.md` / `index.json`，不手绘、不内联 SVG。
2. 缺图标先报备；确认后才新增，并同步 `public/`、`index.json`、`INDEX.md`、`jura.icons.css`。
3. 旧 `jura-*` 只做兼容，迁移完成后归档。


## public 子目录

- `public/`：525 个 SVG，来源 `公共图标.zip`。
- `public/index.json`：机器可读索引 + 语义别名。
- `public/INDEX.md`：按分类的人读表。
- 旧类名已全部映射，映射记录归档在 `design-workbench/resources/icon-source/`，不随包分发。
- 类名已并入 `assets/components/styles/jura.icons.css`，无需额外加载。
