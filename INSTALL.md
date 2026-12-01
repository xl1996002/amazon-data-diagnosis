# amazon-data-diagnosis 安装说明（V1.2）

## 安装

把整个目录复制到技能目录：

```
C:\Users\wangyu.wang\.workbuddy\skills\amazon-data-diagnosis\
├── SKILL.md                       入口
├── INSTALL.md                     本文件
├── references/
│   ├── 01-sorftime-10steps.md     十步取数协议 + 0.2 摘要格式（从 v4 复制的同源代码）
│   ├── 02-field-notes.md          Sorftime 实测坑总表（从 v4 复制的同源代码）
│   ├── 03-recap-fields.md         ③ 运营复盘层字段 + 快照格式（V1.1 新增）
│   └── 04-finance-model.md        财务主轴成本链 + 每单净利口径（V1.1 新增）
├── scripts/
│   ├── seasonality_index.py        Sorftime 12 个月系数（零依赖）
│   ├── seasonality_multiyear.py    多年季节性 + 年度增长对比（零依赖）
│   ├── check_diagnosis.py          现状诊断报告闸门（零依赖）
│   ├── render_diagnosis_html.py    单页 HTML 诊断报告（零依赖）
│   ├── finance_calc.py             每单净利 / 测款利润计算（零依赖）
│   └── check_recap.py              运营复盘层闸门（零依赖）
└── assets/
    ├── diagnosis-report.html      HTML 报告模板
    ├── selftest-diagnosis.md       HTML 自测用诊断正文
    ├── selftest-sorftime.json      系数脚本自测输入
    ├── selftest-multiyear.json     多年季节性自测输入
    ├── selftest-diagnosis.json     诊断闸门自测输入
    ├── selftest-finance.json       财务计算自测输入
    └── selftest-recap.json         复盘闸门自测输入
```

无需安装第三方依赖，所有脚本只用 Python 标准库。本技能不修改、不依赖 `amazon-ops-v4` 目录。

### 多年季节性数据能取到多久

`keyword_trend(type=2, keyword_support_site=站点)` 实测返回 **2021-03 起至当前月的完整月度序列**（一个词约 68 个月），不是只有 12 个月。`seasonality_index.py` 用最近 12 个月出淡旺季系数；`seasonality_multiyear.py` 用全部年份做「今年 vs 前几年同期」增长对比 + 多年季节性系数。两者并存，不覆盖。

**同期口径**：最新年通常不完整（2026 只有 1–10 月），必须只比今年覆盖的月份；首年常从 3 月起，也只算实际月份。禁止全年比半年。

## 自测

```bash
cd C:/Users/wangyu.wang/.workbuddy/skills/amazon-data-diagnosis
python3 scripts/seasonality_index.py --input assets/selftest-sorftime.json --months 12 --stdout
python3 scripts/seasonality_multiyear.py --input assets/selftest-multiyear.json --stdout
python3 scripts/check_diagnosis.py assets/selftest-diagnosis.json
python3 scripts/finance_calc.py --input assets/selftest-finance.json --stdout
python3 scripts/check_recap.py assets/selftest-recap.json
```

期望：系数表 12 行、峰值 1.0；多年脚本输出逐年覆盖 + 今年 vs 往年同期对比 + 多年系数（自测数据 2026 只到 6 月，同期窗口应为 1–6）；诊断闸门与复盘闸门均 `RESULT: PASS (0 ERROR / 0 WARN)`；财务计算输出每单净利(海运) £25.64、净利率 46.6%。

按 [README 自测](README.md#自测) 生成 HTML 并在浏览器查看诊断正文、季节性和证据。

## 三层定位

| 层 | 触发 | 落地 |
|---|---|---|
| ① 立项闸门 | 新 SPU / 测款立项前 | P1 未落地 |
| ② 现状诊断 | 任一 ASIN 按需 | ✅ 默认五步主流程 |
| ③ 运营复盘 | 在售品 周/月 | ✅ 独立触发（第 6 步） |

## 与 v4 的关系

| | amazon-data-diagnosis | amazon-ops-v4 |
|---|---|---|
| 范围 | 只出数据诊断 + 季节性 + 运营复盘 | Listing 19 段 + 作图 + A+ + 可复制页 + 合并交付 |
| 取数 | Sorftime 十步（同源） | Sorftime 十步（同源） |
| 季节性 | Sorftime 12 月 + 多年同期增长对比（68 个月实测） | Sorftime 12 月 |
| 复盘 | 月度快照 + 环比同比 + 每单净利 | 无 |
| 输出 | 默认诊断 HTML，附诊断 MD/JSON、季节性明细与校验报告。复盘按需触发。 | 诊断 + 文案 + 提示词 + HTML |
| 闸门 | `check_diagnosis.py` + `check_recap.py` | `check_all.py` 三道 + 场景闸门 |

需要写页面时，把诊断结果作为事实源转给 `amazon-ops-v4` 的 S09，不要在诊断阶段写文案。

## 已知口径问题

- v4 的 SKILL.md 提到「references/04 的二·补」，但该文件实际无此小节；本技能以 SKILL.md 第 4 步描述为准。
