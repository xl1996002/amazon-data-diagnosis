# ③ 运营复盘层字段与取数（独立触发）

> V1.1 新增。仅当用户说「复盘 / 周报 / 月报 / 环比 / 运营复盘」时启用，不随现状诊断默认输出。
> 目的：在售品的「放大 / 维持 / 优化 / 止损」判断，靠月度快照 + 环比同比滚动，接「先统计 → 再问原因 → 再看当日」的复盘习惯。

---

## 一、触发与范围

- **触发词**：复盘、周报、月报、环比、同比、运营复盘、这个月怎么样、涨了还是跌了。
- **独立于现状诊断**：现状诊断（②）看的是「链接长什么样」，复盘（③）看的是「随时间怎么变」。
- **粒度**：按 ASIN（在售品）或按 SPU 汇总，站点单独处理（GB / DE 不混）。

---

## 二、三组字段

### 1. 市场面（Sorftime · 自动取数）

| 字段 | 工具 | 说明 |
|---|---|---|
| 主词月搜索量 | `keyword_detail` / `keyword_trend` | 对比上月，涨跌幅度 |
| ABA 周排名 | `keyword_detail` | 名次上升=词在变热 |
| 类目 Top100 月销量 | `category_report` | 类目总盘是否在扩张 |
| 类目均价 | `category_report` | 价格带是否下移 |
| 类目退货率 | `category_report` | 类目级，非本品 |
| Top3 集中度 | `category_report` | 头部是否更垄断 |
| 自营占比 | `category_trend`(AmazonSalesAmountShare) | 自营是否在抢量 |
| 半年内新品数 | `product_search`(online_date_range) | 新进入者是否变多 |

### 2. 本品面（Sorftime · 自动取数）

| 字段 | 工具 | 说明 |
|---|---|---|
| 售价 | `product_detail` | 是否跟价/掉价 |
| 评分 / 评论数 | `product_detail` | 评论增速 vs 对手 |
| 自然位 | `product_traffic_terms` | 核心词自然排名变化 |
| 广告位 | `product_traffic_terms` | 有没有在投 |
| 近 30 天流量词数 | `product_traffic_terms` | 词覆盖是否变宽 |
| 变体数 | `product_variations` | 结构变化 |

### 3. 财务面（成本链 · 手工填）

> **全部手工填，不自动猜。** 拿不到写 `待确认`，禁止用 `profit_rate`（成本按 0）反推。

| 字段 | 键名 | 说明 |
|---|---|---|
| 售价 | `sale_price` | 实收到手价（当地币） |
| 佣金率 | `commission_rate` | 平台佣金，如 GB 0.15 |
| 产品成本 | `product_cost` | 采购成本（到仓前） |
| 头程运费 | `freight` | 测款按**海运**；可另给空运做参考 |
| 尾程派送费 | `last_mile` | 海外仓 → 买家 |
| 海外仓仓储费 | `storage` | 单均分摊 |
| 广告费 | `ad_cost` | 单均广告 |
| 税费 | `tax` | VAT 等 |

计算交给 `scripts/finance_calc.py`，公式见 `references/04-finance-model.md`。

---

## 三、月度快照 JSON 格式

```json
{
  "asin": "B0CHML29YG",
  "site": "GB",
  "snapshot": "202611",
  "market": {
    "main_keyword": "recurve bow",
    "main_kw_search_volume": 7291,
    "main_kw_aba_rank": null,
    "category_top100_sales": null,
    "category_avg_price": 38.2,
    "category_return_rate": 0.0154,
    "top3_concentration": 0.3728,
    "amazon_share": 0.0,
    "new_products_6m": 14
  },
  "self": {
    "price": 54.99,
    "rating": 4.5,
    "review_count": 120,
    "natural_rank": null,
    "ad_rank": null,
    "traffic_terms_30d": 6,
    "variation_count": 0
  },
  "finance": {
    "sale_price": 54.99,
    "commission_rate": 0.15,
    "product_cost": null,
    "freight": null,
    "last_mile": null,
    "storage": null,
    "ad_cost": null,
    "tax": null,
    "net_profit_per_unit": null,
    "net_margin": null,
    "test_sale_profit": null
  },
  "evidence": [
    {"tool": "keyword_detail", "params": {"keyword": "recurve bow"}, "site": "GB", "date": "2026-12-01"}
  ]
}
```

- `market` / `self` 里 Sorftime 没返回的字段写 `null`，不补造。
- `finance` 里手工项没给写 `null`，`net_*` 由脚本回填；有 `null` 成本项时净利标 `待确认`。

---

## 四、环比 / 同比规则

- **环比**：本月快照 vs 上个月快照（`recap/{YYYYMM}.json` 找最近一期）。
- **同比**：本月 vs 去年同月（`recap/{YYYY-1MM}.json`），有则比，无则标「无同比」。
- 只对**同字段同口径**做差：销量、价格、评分、评论、退货率、每单净利、主词搜索量。
- 异常波动（如销量 ±30%、净利转负、评分掉 0.3+）单列「需下钻」，不急着下结论。

---

## 五、取数顺序（省调用）

```
product_detail            ← 本品售价/评分/评论 + node_id
  ├─ category_report      ← 类目大盘一次够
  ├─ category_trend       ← 自营占比（AmazonSalesAmountShare）
  └─ product_traffic_terms← 自然位/广告位/流量词数
keyword_detail            ← 主词搜索量 + ABA 排名（1–3 个词）
product_search            ← 半年内新品数（online_date_range_min）
finance_calc.py           ← 手工成本链算净利（本地，不占调用）
```

通常 **6–8 次调用**即可出完整复盘快照。

---

## 附：① 立项闸门（market_gate）规划（P1，未落地）

- 11 维选品框架降级为一次性立项判断，阈值改用类目 **Top100** 的 P25/P50/P75 分位（不再写死「>10 万月搜」等绝对阈值）。
- 拟新增 `scripts/market_gate.py` + `references/05-market-gate.md`，本次 P0 阶段不实现，待复盘层 + 财务主轴验证后再挂。
