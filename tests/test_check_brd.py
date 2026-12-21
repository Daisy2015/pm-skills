"""check_brd.py 结构与编号检查回归测试（纯字符串 fixture，不写入包内文件）。"""
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / 'tools'))
import check_brd

VALID = """# 示例业务需求文档（BRD）

## 文档信息

| 字段 | 内容 |
| --- | --- |
| 项目或功能名 | 示例项目 |
| 版本 / 日期 | V0.1 / 2026-12-17 |
| 状态 | 待评审 |
| 负责人 | 示例负责人 |
| 确认 | 待确认 |
| 上游输入 | 用户口头需求 |
| 取材状态 | 条件可写 |
| 本版变更 | 首轮 |

## 1. 背景与问题

### 1.1 问题与现状

示例问题。

### 1.2 现状与证据

| 信息项 | 内容 | 来源 | 性质（已确认 / 现状 / 参考 / 推断） |
| --- | --- | --- | --- |
| 当前做法 | 手工汇总 | 口头 | 推断 |

## 2. 用户与关键场景

### 2.1 用户角色

| 角色 | 核心任务 | 主要痛点 | 权限或确认边界 |
| --- | --- | --- | --- |
| 示例角色 | 示例任务 | 示例痛点 | 待确认 |

### 2.2 关键场景

| 场景名称 | 触发事件与条件 | 参与角色与对象 | 主要过程 | 期望结果 | 本期判定 |
| --- | --- | --- | --- | --- | --- |
| 示例场景 | 示例触发 | 示例角色 | 示例过程 | 示例结果 | 本期 |

## 3. 目标与验收

### 3.1 业务与用户目标

示例目标。

### 3.2 成功指标与护栏

| 指标 | 类型（业务 / 用户 / 产品 / 护栏） | 口径 | 基线 | 目标值或不劣于 | 观察周期 | 数据来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 示例指标 | 用户 | 示例口径 | 待补基线 | 待确认 | 上线后首月 | 操作埋点 |

### 3.3 验收基线

| 编号 | 验收对象（能力或场景名称） | 可观察业务结果 | 验证方法及记录 | 确认主体 | 状态 |
| --- | --- | --- | --- | --- | --- |
| `AC01` | 示例能力 | 示例可观察结果 | 抽样核对 | 业务负责人 | 待评审 |

## 4. 方案概述

### 4.1 方案原则

示例原则。

### 4.2 能力清单

| 编号 | 能力 | 用户任务与包含行为 | 期望结果 | 对应场景 | 来源 | 本期判定 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `R01` | 示例能力 | 示例闭环 | 示例结果 | 示例场景 | 用户需求 | 本期 | 待评审 |

### 4.3 关键规则

| 编号 | 规则名称 | 触发条件 | 期望行为 | 例外与不适用 | 关联能力名称 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| `BR-001` | 示例规则 | 示例条件 | 示例行为 | 无 | 示例能力 | 待评审 |

### 4.4 业务对象与关键状态

| 业务对象 | 业务定义与边界 | 责任主体 | 关键状态 | 主要输入输出 |
| --- | --- | --- | --- | --- |
| 示例对象 | 示例定义 | 示例角色 | 无状态流转 | 示例输入输出 |

### 4.5 产品形态

- 产品类型与运行终端：Web 端工作台
- 使用者与产物的关系：示例关系
- 人与系统的分工：示例分工
- 必须沿用的平台、规范或系统：示例平台

### 4.6 术语表

| 术语 | 定义 | 同义词或旧称 |
| --- | --- | --- |
| 示例术语 | 示例定义 | 示例旧称 |

## 5. 范围与 MVP

### 5.1 MVP 与验证假设

示例验证假设。

### 5.2 可延后、假设与约束

| 事项 | 类型（可延后 / 待验证假设 / 约束） | 原因或依据 | 重新评估条件、验证方式或影响 |
| --- | --- | --- | --- |
| 示例事项 | 可延后 | 示例原因 | 示例条件 |

## 6. 排除项

| 排除内容 | 排除原因 | 替代方式或重新评估条件 |
| --- | --- | --- |
| 示例排除 | 示例原因 | 示例替代 |

## 7. 依赖与风险

| 类型（依赖 / 风险） | 内容 | 影响 | 应对与需要时点 | 责任方 | 关联能力或验收名称 |
| --- | --- | --- | --- | --- | --- |
| 风险 | 示例风险 | 示例影响 | 示例应对 | 示例责任方 | 示例能力 |

## 8. 待确认与决策

### 8.1 待确认

| 编号 | 问题 | 影响 | 是否阻塞 | 选项与推荐 | 负责人 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| `Q01` | 示例问题 | 示例能力 | 阻塞开发 | 选项 A / 推荐 A | 业务负责人 | open |

### 8.2 已确认决策

| 编号 | 决策点与选择 | 理由 | 确认人 | 时间 | 影响范围 |
| --- | --- | --- | --- | --- | --- |
| 无 | 本轮尚无确认决策 | — | — | — | — |
"""


class CheckBrdTest(unittest.TestCase):
    def check(self, text):
        return check_brd.check_text(text, Path('fixture.md'))

    def messages(self, result):
        return [e['message'] for e in result['errors']]

    def test_valid_document_passes(self):
        result = self.check(VALID)
        self.assertEqual(result['errors'], [])
        self.assertTrue(result['ok'])

    def test_missing_chapter_reported(self):
        text = VALID.replace(
            '## 6. 排除项\n\n| 排除内容 | 排除原因 | 替代方式或重新评估条件 |\n'
            '| --- | --- | --- |\n| 示例排除 | 示例原因 | 示例替代 |\n\n', '')
        result = self.check(text)
        self.assertFalse(result['ok'])
        self.assertTrue(any('缺少章节：6. 排除项' in m for m in self.messages(result)))

    def test_missing_info_field_reported(self):
        text = VALID.replace('| 负责人 | 示例负责人 |\n', '')
        result = self.check(text)
        self.assertTrue(any('文档信息缺少字段：负责人' in m for m in self.messages(result)))

    def test_duplicate_r_id_reported(self):
        row = '| `R01` | 示例能力 | 示例闭环 | 示例结果 | 示例场景 | 用户需求 | 本期 | 待评审 |'
        text = VALID.replace(row, row + '\n' + row)
        result = self.check(text)
        self.assertTrue(any('编号重复：R01' in m for m in self.messages(result)))

    def test_confirmed_document_with_open_question_reported(self):
        text = VALID.replace('| 状态 | 待评审 |', '| 状态 | 已确认 |')
        text = text.replace('| 确认 | 待确认 |',
                            '| 确认 | 张三 / 业务负责人 / 确认 / 2026-12-17 |')
        result = self.check(text)
        self.assertTrue(any('仍有 1 个 open/blocked 的 Q' in m for m in self.messages(result)))

    def test_undefined_id_reported(self):
        text = VALID.replace('示例问题。', '示例问题，参见 R99。')
        result = self.check(text)
        self.assertTrue(any('引用了未定义的编号：R99' in m for m in self.messages(result)))

    def test_current_capability_without_acceptance_reported(self):
        row = '| `R01` | 示例能力 | 示例闭环 | 示例结果 | 示例场景 | 用户需求 | 本期 | 待评审 |'
        text = VALID.replace(row, row.replace('示例能力', '另一能力'))
        result = self.check(text)
        self.assertTrue(any('R01（另一能力）没有对应的验收基线 AC' in m for m in self.messages(result)))

    def test_missing_shape_field_reported(self):
        text = VALID.replace('- 人与系统的分工：示例分工\n', '')
        result = self.check(text)
        self.assertTrue(any('4.5 缺少字段：人与系统的分工' in m for m in self.messages(result)))

    def test_sample_deliverable_passes(self):
        sample = BASE / 'examples' / 'round-001' / 's1' / 'brd.md'
        if not sample.exists():
            self.skipTest('示例不在本仓库')
        result = self.check(sample.read_text(encoding='utf-8-sig'))
        self.assertEqual(result['errors'], [])


if __name__ == '__main__':
    unittest.main()
