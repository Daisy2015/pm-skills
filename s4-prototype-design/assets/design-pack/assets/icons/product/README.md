# 产品图标清单（svg 已迁出）

本目录只剩 MasterGo 图标清单，**svg 图标已统一迁到公共库** `assets/icons/`（114 个，命名 `jura-<语义>.svg` / `jura-<语义>-fill.svg`）。

- `manifest.json`：历史 37 条图标命名表（回查旧文件名用）
- `inventory.json`：MasterGo 产品库图标组件清单（153 条，快照无 cover，待导出）

## 规则

1. 图标只有一个来源：`assets/icons/`
2. 运行时 `preview/assets/icons/` 全为软链，不存实体
3. 组件按 `.ws-ico--mask.ws-ico--<语义>` 引用，不写文件路径
4. 新产品需要新图标：先补进公共库，再补 `jura.icons.css` 的类
