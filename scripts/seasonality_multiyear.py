#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多年季节性 + 年度增长对比（零依赖）。

输入 Sorftime keyword_trend(type=2) 返回的完整 search_volume_trend 数组，
输出：
  1) 逐年完整度（哪些年缺月份）
  2) 年度总量（只统计实际返回的月份，不补造）
  3) 今年 vs 前几年【同期】增长比例（只用今年覆盖的月份逐年对比）
  4) 逐年同比（每年 vs 上一年，同期口径）
  5) 多年季节性系数（多个完整年同月均值，峰值月=1.0）

口径铁律：
  - 不补造任何缺失月份；缺失月份不参与求和与对比
  - 今年（最新年）通常不完整（如 2026 只有 1-10 月），一律用「今年覆盖的月份」做同期对比
  - 首年若从 3 月起，同样只算实际有的月份，并在报告标注
  - 所有增长比例来自脚本计算，不手工拍数

用法：
  python3 seasonality_multiyear.py --input kw_trends_multiyear.json \
      [--current-year 2026] [--months 12] \
      --output 多年季节性.md --json-report 多年季节性.json --stdout
"""
import argparse
import io
import json
import sys
from collections import defaultdict

NL = chr(10)


def parse_args():
    p = argparse.ArgumentParser(description="多年季节性 + 年度增长对比")
    p.add_argument("--input", required=True, help="含 keyword/search_volume_trend 的 JSON")
    p.add_argument("--current-year", type=int, help="今年；缺省=数据里最大年份")
    p.add_argument("--months", type=int, default=12, help="用于同期对比的月份数（默认 1-今月覆盖）")
    p.add_argument("--output", help="MD 输出路径")
    p.add_argument("--json-report", help="JSON 输出路径")
    p.add_argument("--stdout", action="store_true", help="打印摘要")
    return p.parse_args()


def load(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_series(arr):
    """['202103','8818',...] -> {year: {month: value}}；跳过非 8 位/非数字。"""
    out = defaultdict(dict)
    if not isinstance(arr, list):
        return out
    for i in range(0, len(arr) - 1, 2):
        p, v = str(arr[i]), arr[i + 1]
        if len(p) != 6 or not p.isdigit():
            continue
        try:
            val = float(v)
        except (ValueError, TypeError):
            continue
        out[int(p[:4])][int(p[4:])] = val
    return out


def year_total(series, year):
    return sum(series.get(year, {}).values()), len(series.get(year, {}))


def pct(cur, prev):
    if prev in (None, 0) or cur is None:
        return None
    return round((cur - prev) / prev * 100, 1)


def year_comparison(series, year, prev_year, months):
    """同期对比：只在两个年份都存在的月份上求和。"""
    cur_m = series.get(year, {})
    prev_m = series.get(prev_year, {})
    common = [m for m in sorted(cur_m) if m in prev_m and m <= months]
    if not common:
        return None
    cur = sum(cur_m[m] for m in common)
    prev = sum(prev_m[m] for m in common)
    return {
        "year": year, "vs_year": prev_year,
        "months": common,
        "cur_total": round(cur, 1), "prev_total": round(prev, 1),
        "growth_pct": pct(cur, prev),
        "note": "同期 %d 个月（%d–%d）" % (len(common), min(common), max(common))
    }


def seasonality_multiyear(series, min_years=2):
    """用完整 12 个月的年份，同月取均值，再除以窗口峰值。"""
    full_years = [y for y, m in series.items() if len(m) == 12]
    if len(full_years) < min_years:
        return {"source": "seasonality_multiyear.py", "method": "mean of full years / peak",
                "full_years": full_years, "insufficient": True,
                "note": "完整年份不足 %d 个，不出多年系数" % min_years}
    means = {}
    for m in range(1, 13):
        vals = [series[y][m] for y in full_years if m in series[y]]
        means[m] = round(sum(vals) / len(vals), 1) if vals else None
    valid = [v for v in means.values() if v is not None and v > 0]
    peak = max(valid) if valid else None
    coef = {}
    for m in range(1, 13):
        v = means[m]
        coef["%02d" % m] = round(v / peak, 1) if (v and peak) else None
    peak_month = next((m for m in range(1, 13) if means[m] == peak), None)
    return {
        "source": "seasonality_multiyear.py",
        "method": "mean of full years per month / window_peak",
        "full_years": sorted(full_years),
        "insufficient": False,
        "monthly_mean_search_volume": {"%02d" % m: means[m] for m in range(1, 13)},
        "peak_month": "%02d" % peak_month if peak_month else None,
        "coefficients": coef
    }


def analyze(kw, series, current_year, months_hint):
    years = sorted(series)
    if not years:
        return {"keyword": kw, "error": "无有效月份数据"}
    cur_year = current_year or years[-1]
    # 同期对比窗口 = 今年实际覆盖的最大月份（不补造、不外推）
    cur_months = sorted(series.get(cur_year, {}))
    if not cur_months:
        return {"keyword": kw, "error": "今年无数据"}
    window = max(cur_months) if months_hint is None else min(months_hint, max(cur_months))

    annual = []
    for y in years:
        total, n = year_total(series, y)
        annual.append({
            "year": y, "months_count": n,
            "months": sorted(series[y]),
            "total": round(total, 1),
            "complete": n == 12,
            "note": "完整年" if n == 12 else "仅 %d 个月（%02d–%02d）" % (n, min(series[y]), max(series[y]))
        })

    yoy = []
    for y in range(cur_year, years[0], -1):
        r = year_comparison(series, y, y - 1, window)
        if r:
            yoy.append(r)

    vs_earlier = []
    for y in years:
        if y >= cur_year:
            continue
        r = year_comparison(series, cur_year, y, window)
        if r:
            vs_earlier.append(r)

    return {
        "keyword": kw,
        "window_end_month": window,
        "coverage": annual,
        "yoy": yoy,
        "current_vs_earlier": vs_earlier,
        "seasonality_multiyear": seasonality_multiyear(series)
    }


def fmt_pct(v):
    if v is None:
        return "—"
    return ("+" if v > 0 else "") + str(v) + "%"


def to_md(results, source_note):
    lines = ["# 多年季节性与年度增长对比", "", "> 数据来源：Sorftime keyword_trend(type=2) · " + source_note,
             "> 口径：不补造缺失月份；今年未结束一律用「今年覆盖月份」做同期对比。", ""]
    for r in results:
        if r.get("error"):
            lines += ["## %s" % r["keyword"], "", "数据不可用：%s" % r["error"], ""]
            continue
        lines += ["## %s" % r["keyword"], "",
                  "同期对比窗口：1–%d 月（今年实际覆盖）" % r["window_end_month"], "",
                  "### 逐年覆盖与总量", "",
                  "| 年份 | 覆盖月数 | 月搜索量合计 | 口径 |", "|---|---:|---:|---|"]
        for a in r["coverage"]:
            lines.append("| %d | %d | %s | %s |" % (a["year"], a["months_count"], a["total"], a["note"]))
        lines += ["", "### 今年 vs 往年（同期口径）", "",
                  "| 对比 | 今年合计 | 往年合计 | 增长比例 | 同期口径 |", "|---|---:|---:|---:|---|"]
        for c in r["current_vs_earlier"]:
            lines.append("| 今年 vs %d | %s | %s | %s | %s |" % (
                c["vs_year"], c["cur_total"], c["prev_total"], fmt_pct(c["growth_pct"]), c["note"]))
        lines += ["", "### 逐年同比（同期口径）", "",
                  "| 年份 | 上年 | 本年合计 | 上年合计 | 同比 |", "|---|---|---:|---:|---:|"]
        for c in r["yoy"]:
            lines.append("| %d | %d | %s | %s | %s |" % (
                c["year"], c["vs_year"], c["cur_total"], c["prev_total"], fmt_pct(c["growth_pct"])))
        sm = r["seasonality_multiyear"]
        lines += ["", "### 多年季节性系数（%d 个完整年：%s）" % (
            len(sm.get("full_years", [])), ", ".join(str(y) for y in sm.get("full_years", []))), ""]
        if sm.get("insufficient"):
            lines += ["> %s" % sm.get("note", "完整年份不足"), ""]
            continue
        lines += ["| 月 | 同月均值搜索量 | 系数 |", "|---|---:|---:|"]
        coef = sm["coefficients"]
        means = sm["monthly_mean_search_volume"]
        for m in range(1, 13):
            k = "%02d" % m
            lines.append("| %d | %s | %s |" % (m, means.get(k), coef.get(k)))
        lines.append("")
    return NL.join(lines)


def main():
    args = parse_args()
    try:
        d = load(args.input)
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)
        sys.exit(1)

    kws = d.get("keywords") or []
    if not kws:
        print("ERROR: 输入里没有 keywords", file=sys.stderr)
        sys.exit(1)

    results = []
    for kw in kws:
        name = kw.get("keyword") or "?"
        series = parse_series(kw.get("search_volume_trend"))
        results.append(analyze(name, series, args.current_year, args.months))

    md = to_md(results, d.get("source_note", "见 evidence"))
    if args.output:
        with io.open(args.output, "w", encoding="utf-8") as f:
            f.write(md + NL)
    if args.json_report:
        with io.open(args.json_report, "w", encoding="utf-8") as f:
            json.dump({"results": results}, f, ensure_ascii=False, indent=2)
    if args.stdout:
        print(md)
    sys.exit(0)


if __name__ == "__main__":
    main()
