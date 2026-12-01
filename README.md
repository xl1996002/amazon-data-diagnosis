# amazon-data-diagnosis

亚马逊数据诊断独立技能（V1.2）。给一个 Amazon 链接、ASIN、类目或关键词，按 Sorftime 十步协议取数，默认生成单页 HTML 报告，包含 0.2 数据摘要、五维诊断、12 个月季节性系数和取数证据。有多年数据时加入今年与往年同期对比。在售品可独立触发运营复盘（含 FBM 财务主轴）。

**只出诊断，不写 Listing、不做 A+、不做广告。** 页面撰写转 `amazon-ops-v4`。

> ⚠️ 本仓库含内部运营口径（FBM 成本链、失真字段禁用表等），请保持 Private。

## 📊 技能内容展示（HTML）

技能说明页汇总定位、三层架构、输出范围、脚本自测和季节性口径。每次现状诊断会另生成 `{主题}_数据诊断_{日期}.html`，可以离线用浏览器打开。

- 在线预览：https://htmlpreview.github.io/?https://github.com/xl1996002/amazon-data-diagnosis/blob/main/SKILL_OVERVIEW.html
- 源文件：SKILL_OVERVIEW.html（浅色主题，下载后浏览器直接打开）

## 安装

把本目录复制到技能目录即可（`%USERPROFILE%\.workbuddy\skills\amazon-data-diagnosis\`），零第三方依赖，只用 Python 标准库。

## 目录

```
├── SKILL.md                       入口：五步主流程 + 第 6 步复盘 + 五条铁律
├── INSTALL.md                     安装与自测说明
├── SKILL_OVERVIEW.html            技能内容展示看板（浅色，一页看全）
├── references/
│   ├── 01-sorftime-10steps.md     十步取数协议 + 0.2 摘要格式
│   ├── 02-field-notes.md          Sorftime 实测坑总表
│   ├── 03-recap-fields.md         ③ 运营复盘层字段 + 快照格式
│   └── 04-finance-model.md        财务主轴成本链 + 每单净利口径
├── scripts/
│   ├── seasonality_index.py       12 个月季节性系数（零依赖）
│   ├── seasonality_multiyear.py   多年季节性 + 年度增长对比（零依赖）
│   ├── check_diagnosis.py         现状诊断闸门（零依赖）
│   ├── render_diagnosis_html.py   单页 HTML 诊断报告（零依赖）
│   ├── finance_calc.py            每单净利 / 测款利润（零依赖）
│   └── check_recap.py             运营复盘层闸门（零依赖）
└── assets/
    ├── diagnosis-report.html    HTML 报告模板
    ├── selftest-diagnosis.md     HTML 自测用诊断正文
    ├── selftest-sorftime.json     系数脚本自测输入
    ├── selftest-multiyear.json    多年季节性自测输入
    ├── selftest-diagnosis.json    诊断闸门自测输入
    ├── selftest-finance.json      财务计算自测输入
    └── selftest-recap.json        复盘闸门自测输入
```

## 自测

```bash
python3 scripts/seasonality_index.py --input assets/selftest-sorftime.json --months 12 --stdout
python3 scripts/seasonality_multiyear.py --input assets/selftest-multiyear.json --stdout
python3 scripts/check_diagnosis.py assets/selftest-diagnosis.json
python3 scripts/finance_calc.py --input assets/selftest-finance.json --stdout
python3 scripts/check_recap.py assets/selftest-recap.json
```

期望：系数表 12 行峰值 1.0；多年脚本输出逐年覆盖 + 今年 vs 往年同期对比；诊断闸门与复盘闸门均 `RESULT: PASS (0 ERROR / 0 WARN)`；财务计算每单净利(海运) £25.64、净利率 46.6%。

HTML 自测会在当前目录生成三份自测产物。打开 `selftest-diagnosis.html`，检查诊断正文、两类季节性分析与取数证据。

```bash
python3 scripts/seasonality_index.py --input assets/selftest-sorftime.json --months 12 --output selftest-seasonality.md
python3 scripts/seasonality_multiyear.py --input assets/selftest-multiyear.json --output selftest-multiyear.md
python3 scripts/render_diagnosis_html.py --diagnosis assets/selftest-diagnosis.json --report assets/selftest-diagnosis.md --seasonality selftest-seasonality.md --multiyear selftest-multiyear.md --output selftest-diagnosis.html
```

## 三层架构

| 层 | 触发 | 落地 |
|---|---|---|
| ① 立项闸门 | 新 SPU / 测款立项前 | P1 未落地 |
| ② 现状诊断 | 任一 ASIN 按需 | 默认五步主流程 |
| ③ 运营复盘 | 在售品周/月 | 独立触发（第 6 步） |

多年季节性口径：`keyword_trend(type=2)` 实测返回 2021-03 起约 68 个月；最新年不完整时只比今年实际覆盖的月份（同期口径），不补造缺失月份。
