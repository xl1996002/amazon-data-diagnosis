---
name: amazon-data-diagnosis
version: "V1.2"
display_name: "亚马逊数据诊断（Sorftime 季节性 + 复盘）"
display_name_en: "Amazon Data Diagnosis"
description: 独立的亚马逊数据诊断技能——给一个 Amazon 链接、ASIN、类目或关键词，按商品所属站点单独诊断，按 Sorftime 十步协议取数，默认交付单页 HTML 报告，包含 0.2 数据摘要、五维诊断、12 个月季节性系数；有多年数据时增加往年同期对比与多年季节性系数。另支持在售品周/月运营复盘（独立触发，含财务成本链与每单净利）。不写 Listing，不做广告。当用户说「数据诊断」「市场体检」「看这个 ASIN 的数据」「季节性分析」「多年趋势」「旺季判断」「只出诊断不写文案」时用现状诊断。说「复盘」「周报」「月报」「环比」「运营复盘」时用复盘层。
agent_created: true
---

# 亚马逊数据诊断（V1.2 · 默认 HTML 报告）

> 从 `amazon-ops-v4` 的「第 1 步十步取数 + 第 2 步数据摘要与五维诊断 + 季节性系数」抽出的独立技能，V1.1 升级为「三层 + 两主轴」。  
> **只出诊断，不写 Listing、不做 A+、不做广告。** 需要写页面时再转 `amazon-ops-v4` 的 S09。  
> 本技能独立分发，不修改、不依赖 v4 目录运行（只复用同源代码副本）。

## 三层架构

| 层 | 触发 | 状态 |
|---|---|---|
| ① 立项闸门 | 新 SPU / 测款立项前 | P1（未落地，见 `references/03-recap-fields.md` 附注的 market_gate 规划） |
| ② 现状诊断 | 任一 ASIN 按需 | ✅ 默认，本文件「主流程（五步）」 |
| ③ 运营复盘 | 在售品 周/月 | ✅ 独立触发，见「第 6 步」 |

**两主轴**：现状主轴（十步取数 → 0.2 摘要 → 五维 → 季节性，横轴）+ 财务主轴（售价 → 逐项成本 → 每单净利 → 测款利润，纵轴，见 `references/04-finance-model.md`）。

## 何时用 / 何时别用

**用**：一个 ASIN / 类目 / 关键词要看市场和竞争数据 · 只出数据诊断不出文案 · 判断旺季淡季与排期 · 给选品或立项提供数据依据 · 在售品周/月运营复盘（独立触发）。

**别用**：写 Listing / 改五点 / 做主附图与 A+ → 用 `amazon-ops-v4` · 只要单点数据查询（一个词的搜索量等）→ 直接调 Sorftime 工具，不启动本流程 · 只要算财务损益不结合市场数据 → 直接用 `scripts/finance_calc.py`，不走本流程。

---

## 五条铁律（违反即返工）

1. **准确性第一。** 不确定必须显式标 `待确认` / `未验证`，禁止猜测填空。每个数字必须带出处（工具名 + 参数 + 站点 + 取数日期）。
2. **自动取数只走 Sorftime MCP。** 禁止 SellerSprite 的 `SPR` / `$` 价格带 / FBA 费用 / `MCP Key` 口径混入；Sorftime 没有的字段写「待确认」，不得编造。
3. **季节性系数只用于淡旺季判断与排期，不写进 Listing 文案。** 任何文案里的具体数字只能来自产品资料或 Sorftime 实测字段。
4. **系数必须脚本复算，不手工拍数。** 用 `scripts/seasonality_index.py`；禁用 `category_report` 的销量预测涨幅反推系数。
5. **财务成本链手工填，不自动猜。** 复盘层的产品成本/头程/尾程/仓储/广告/税由用户提供；拿不到的写「待确认」，禁止用 `profit_rate`（成本按 0）或 `price=0.0` 反推。每单净利用 `scripts/finance_calc.py` 复算。

---

## 输入

| 项    | 必填 | 说明                                           |
| ---- | -- | -------------------------------------------- |
| 主题 | ✅ | Amazon 商品链接 / ASIN / 类目节点 / 关键词 |
| 站点 | 自动识别或指定 | 从商品链接域名识别，内部 UK 映射为 Sorftime GB。 |
| 取数日期 | ✅  | 当日日期，写进 evidence                             |

---

## 按商品确定站点

- 输入英国商品链接（amazon.co.uk）时只分析 GB，德国商品链接（amazon.de）时只分析 DE。识别 URL 的真实主机名，支持 www 和商品详情页的不同路径；短链接解析到最终 Amazon 商品页后再确定。其他已支持站点也匹配各自域名。
- 裸 ASIN 本身不编码国家。可用用户明确指定的站点或能唯一匹配该 ASIN 的已知站点记录；两者都缺少或相互冲突时，先确认站点。链接与文字站点冲突时也先确认。单站任务全程使用确定的站点。
- 各次调用显式传入同一站点（按工具使用 amz_site、keyword_support_site 或 site）。使用本站的节点、商品、关键词和币种；字段不可用时记录本站缺口。多条链接按各自站点处理，跨站比较仅在用户明确要求时生成。
- 在诊断 JSON 根级记录 site，有商品链接时另存 source_url。证据逐条填写实际站点和工具参数，校验脚本核对报告、商品链接和证据的站点一致性。

## 输出范围

| 内容                         | 默认 | 文件                    |
| -------------------------- | -- | --------------------- |
| 单页 HTML 诊断报告 | ✅ 首选交付 | `{主题}_数据诊断_{日期}.html` |
| Sorftime 数据摘要（0.2 固定格式）    | ✅  | `{主题}_数据诊断_{日期}.md`   |
| 五维诊断（每维一句结论 + 一个数字 + 一个动作） | ✅  | 同上                    |
| Sorftime 12 个月季节性系数表       | ✅  | `{主题}_季节性系数_{日期}.md`  |
| 多年季节性与年度增长对比              | 有多年数据时 | `{主题}_多年季节性_{日期}.md` |
| 结构化诊断数据（闸门输入）              | ✅  | `{主题}_数据诊断_{日期}.json` |
| 校验报告                       | ✅  | `{主题}_校验报告_{日期}.json` |
| 运营复盘快照 + 每单净利（③ 层，独立触发）  | 触发才出 | `{主题}_复盘_{日期}.md` / `{主题}_复盘_{日期}.json` |

目录：`诊断_{主题}/{站点}/`，先建目录再动手。文件名不带站点（站点写在文件内部）。复盘层快照存 `诊断_{主题}/{站点}/recap/{YYYYMM}.json`，历史滚入 `recap_history.json`。

HTML 整合诊断正文、季节性明细和取数证据，有多年数据时纳入同比报告。交付时把 HTML 链接放在首位，Markdown 与 JSON 可供复用。用户明确指定其他输出格式时按其要求交付。

---

## 主流程（② 现状诊断 · 默认五步）

### 第 1 步：Sorftime 十步取数

严格按 `references/01-sorftime-10steps.md` 第零章的 0.1 顺序跑，不跳步：

1. `product_search_from_name` / `product_search` → 竞品 ASIN + 价格 + 销量 + 评分
2. `product_content` → 五点原文、属性表、Buyer Focus、A+ 结构
3. `product_customers_say` → 正/负面共识
4. `product_reviews(Negative)` → 差评原文
5. `product_detail` → 标题/品牌/价格/评分/销量/类目/上架日
6. `product_traffic_terms` → 近 30 天流量词
7. `keyword_extends` → 长尾词 + 搜索量
8. `keyword_detail` → 搜索量 / CPC / 90 天转化 / Top3 垄断度
9. `category_keywords` → 类目核心词
10. `keyword_list` → 实时飙升词

**第 1 步的第一个动作永远是确认「这个产品到底是什么」**，不沿用上一轮对话的假设。真实事故：给 ASIN 说做体操杠，实际是飞镖垫，前面产出全废。

**三条失真必须记住**：`profit_rate` 成本按 0 算直接弃用；`monthly_sales_volume` 是父体级不可相加；含垫/套装判定必须看 `product_variations` 属性名。完整陷阱表见 `references/02-field-notes.md`。

抓不到数据时：要求用户提供后台导出或页面截图，该步标「未验证」，报告开头写「未使用 Sorftime 数据，结论基于经验推断」。不允许凭印象补全。

### 第 2 步：0.2 固定格式数据摘要

按 `references/01-sorftime-10steps.md` 的 0.2 格式输出，不自创结构：

```
【Sorftime 数据摘要】
竞品 ASIN 清单：
竞品属性表覆盖对比：字段 | 竞品1 | 竞品2 | 竞品3 | 本产品（待填）
Buyer Focus 评分：[维度 权重] × N
Customers Say 负面共识：（= Rufus 最可能被问的问题）
差评高频痛点 TOP 5
竞品流量词缺口
关键词量化数据（Top 20）：词 | 月搜索量 | CPC | 90天转化 | Top3垄断度 | 建议分配去向
飙升词 TOP 10
```

### 第 3 步：五维诊断

每维一句结论 + 一个数字 + 一个动作，数字必须挂 evidence：

| 维度    | 看什么                         |
| ----- | --------------------------- |
| 市场结构  | 集中度（商品/品牌/卖家）、自营占比、退货率      |
| 需求与词  | 主词月搜索量级、ABA 周排名、建议 CPC、旺季月份 |
| 竞争位   | 同形态对手数量与价格带、我们现在的自然位        |
| 页面资产  | A+ / 视频 / 变体数 / 评论量，对比同价位对手 |
| 商业可行性 | 售价 × CVR vs CPC 的三角         |

### 第 4 步：Sorftime 12 个月季节性系数

主词取 3–5 个，用 `keyword_trend(type=2, keyword_support_site=站点)` 的 `search_volume_trend`，取最近 12 个**完整月**（未结束当月剔除），窗口内最高月 = 1.0，其余 = 该月量 / 峰值，四舍五入保留 1 位小数：

```bash
python3 scripts/seasonality_index.py --input kw_trends.json --months 12 \
    --output 季节性系数.md --json-report 季节性系数.json --stdout
```

输入文件只写 Sorftime 实际返回的月份，**不得补造缺失月份**（曾因补两个月被及时纠正）。

### 第 4 步附：多年季节性与年度增长对比（有多年数据时加）

`keyword_trend(type=2)` 实测返回 **2021-03 起至当前月的完整月度序列**（一个词约 68 个月），不止 12 个月。当取到多年数据时，加做年度增长分析，回答「今年比前几年是增长还是萎缩」：

```bash
python3 scripts/seasonality_multiyear.py --input kw_trends_multiyear.json \
    --current-year 2026 --output 多年季节性.md --json-report 多年季节性.json --stdout
```

口径铁律（违反即返工）：
- **同期对比**：最新年通常不完整（如 2026 只有 1–10 月），一律用「最新年实际覆盖的月份」逐年对比，不拿全年比半年。
- **不补造缺失月份**：首年常从 3 月起（如 2021），该年合计只算实际月份，报告标注覆盖月数。
- **多年季节性系数**：用完整 12 个月的年份同月取均值再除峰值，比单年窗口抗异常；单年 12 月系数仍保留，两者并存不互相覆盖。
- 增长比例由脚本计算，不手工拍数；`search_volume_trend` 是绝对月搜索量，可直接跨年比（与 Google Trends 0–100 相对指数不同）。

**实测反例**：B0CHML29YG 的 `recurve bow` 单看 12 个月 −20.77% 判「缩量」，但多年同期口径今年 vs 2025 是 **+1.2%**（企稳）、vs 2021 是 **−31.4%**（长期缩量）——两个结论都对但时间尺度不同，报告必须同时给，不能只取一个。

### 第 5 步：闸门与交付

```bash
python3 scripts/check_diagnosis.py <单站诊断目录> --json-report <校验报告>.json
```

闸门检查：evidence 非空且含工具名/参数/站点/日期 · 禁用字段（`profit_rate` / `price=0.0` / FBA 费用）不出现 · 季节性系数来自脚本复算且未写进文案 · 五维齐全 · 无 TODO / 未替换占位。

默认交付时，拿到 `RESULT: PASS` 后，把同一站点的产物合成 HTML。若有多年数据，在命令末尾加 `--multiyear "{主题}_多年季节性_{日期}.md"`。用实际文件路径替换示例，工作目录在技能目录之外时使用脚本的绝对路径。

```bash
python3 scripts/render_diagnosis_html.py --diagnosis "{主题}_数据诊断_{日期}.json" --report "{主题}_数据诊断_{日期}.md" --seasonality "{主题}_季节性系数_{日期}.md" --output "{主题}_数据诊断_{日期}.html"
```

默认交付前确认 HTML 能打开，正文、季节性、取数证据和有数据时的多年对比均已嵌入。报告里的「未验证」「待确认」项目照实保留。若生成失败，排查后重试，仍失败则报告具体原因。

---

## 第 6 步：③ 运营复盘（独立触发）

仅当用户说「复盘 / 周报 / 月报 / 环比 / 运营复盘」时启用，不随现状诊断默认输出。

字段分三组（市场面 / 本品面 / 财务面），详见 `references/03-recap-fields.md`：
- **市场面 + 本品面**走 Sorftime（`product_detail` / `category_report` / `product_traffic_terms` / `category_trend` / `keyword_trend`）。
- **财务面成本链手工填**（售价 / 产品成本 / 头程 / 佣金 / 尾程 / 海外仓仓储 / 广告 / 税），拿不到写「待确认」，不自动猜。
- 每单净利 + 测款利润（海运）用 `scripts/finance_calc.py` 复算，口径见 `references/04-finance-model.md`。

快照存 `recap/{YYYYMM}.json`，历史滚入 `recap_history.json`，环比/同比按最近快照对比。校验用 `scripts/check_recap.py`，拿到 `RESULT: PASS` 才交付。

---

## 目录与命名

```
诊断_{主题}/{站点}/
├── {主题}_数据诊断_{日期}.html  ← 首选交付
├── {主题}_数据诊断_{日期}.md
├── {主题}_数据诊断_{日期}.json
├── {主题}_季节性系数_{日期}.md
├── {主题}_多年季节性_{日期}.md   ← 有多年数据时才有
├── {主题}_校验报告_{日期}.json
├── recap/
│   ├── {YYYYMM}.json          ← 复盘月度快照（独立触发才有）
│   └── recap_history.json      ← 历史滚动
└── _工作脚本/
    ├── kw_trends.json           ← 最近 12 个月
    ├── kw_trends_multiyear.json ← 多年原始序列（有多年数据时）
    └── finance_input.json       ← 手工填的成本链输入
```

命名：`{主题}_{中文定义}_{YYYYMMDD}.{ext}`，不带站点。

---

## 交付前自检

- [ ] 第一个动作确认了产品身份，未沿用上一轮假设
- [ ] 十步取数顺序完整，或有「未验证」标注与原因
- [ ] 摘要按 0.2 固定格式，不是自创结构
- [ ] 五维各有一句结论 + 一个数字 + 一个动作，数字挂 evidence
- [ ] `profit_rate` / `price=0.0` / 父体销量相加等失真值已弃用
- [ ] 季节性系数由 `seasonality_index.py` 复算，未手工拍数，未写进文案
- [ ] 多年数据用 `seasonality_multiyear.py` 复算，增长对比为同期口径、缺失月份未补造、每年覆盖月数已标注
- [ ] `check_diagnosis.py` → `RESULT: PASS`
- [ ] 默认 HTML 报告已生成并核对章节，交付链接指向该文件
- [ ] 待确认项集中在一处，未散落正文
- [ ] 交付内容不含推理过程、试错版本、工具原始返回

---

## 原文口径问题（如实标注）

1. `references/01-sorftime-10steps.md` 中季节性算法原注为「04 的二·补」，但该文件实际只有「零 / 一 / 二 / 三 / 四」节，无「二·补」小节；本技能以 `SKILL.md` 第 4 步的算法描述为准，不照抄错误引用。
2. `Buyer Focus 评分` 在第五版规范中无定义口径；按 `product_content` 实际返回取用，取不到写「待补充」，不自己编权重。
3. Rufus 适配主要面向美国站；非美国站仍按可提取性逻辑诊断，但实际生效范围以平台为准。

---

## 自测（确认脚本可用）

```bash
cd <skill-dir>
python3 scripts/seasonality_index.py --input assets/selftest-sorftime.json --months 12 --stdout
python3 scripts/seasonality_multiyear.py --input assets/selftest-multiyear.json --stdout
python3 scripts/check_diagnosis.py assets/selftest-diagnosis.json
python3 scripts/finance_calc.py --input assets/selftest-finance.json --stdout
python3 scripts/check_recap.py assets/selftest-recap.json
```

脚本只用 Python 标准库。HTML 自测命令见 `README.md` 的「自测」。
