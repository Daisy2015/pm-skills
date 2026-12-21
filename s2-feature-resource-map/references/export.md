# 导出

正式事实源是 feature-map.md 与 data-spec.md，平台能力仍引用 mbu-api-map.md。不要用导出件覆盖主文档。

使用本技能包的 `scripts/export_feature_map_xlsx.py`（本文件中的 `scripts/…` 与 `assets/…` 均相对本技能包根目录），从 feature-map.md 的“功能详情”小节与“资源清单”生成主表和资源清单两张 CSV（UTF-8 BOM），或一个两页 Excel：

```bash
python -X utf8 scripts/export_feature_map_xlsx.py <本轮产物根目录>/s2/feature-map.md --out <导出目录>/feature-resource-map.csv
python -X utf8 scripts/export_feature_map_xlsx.py <本轮产物根目录>/s2/feature-map.md --prd <本轮产物根目录>/s3/prd.md --out <导出目录>/feature-resource-map.csv --xlsx
```

- 主表列：功能点编号、功能名称、功能描述、管理业务节点名称、关联资源名称、关键字段、调用取数逻辑、期望资源名称；资源清单列：资源编号、业务节点名称、PT名称、状态、期望资源名称。
- `--prd` 从 PRD 对应 FR 的“用户目标”补功能描述；`--meta` 提供平台版本信息，格式见 `assets/feature-resource-map-meta-template.json`。
- 表头合同见 `assets/feature-resource-map-template.csv` 与 `assets/feature-resource-map-resource-list-template.csv`；已有导出件表头不一致时报错，`--force` 才覆盖。
- `--xlsx` 需要 openpyxl；`--selfcheck` 做导出器自检。导出器不核实平台能力。
