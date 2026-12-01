#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
财务主轴：每单净利 / 测款利润计算（零依赖）。

成本链（全 FBM 自发货，海外仓）：
  每单净利 = 售价 × (1 − 佣金率) − 产品成本 − 头程 − 尾程 − 海外仓仓储 − 广告 − 税
  测款利润 = 每单净利(海运口径)

成本链手工填，拿不到的写 null，脚本对该项净利输出「待确认」，不强行给数。

用法：
  python3 finance_calc.py --input finance_input.json [--stdout] [--json-report out.json]
"""
import argparse
import io
import json
import sys

NL = chr(10)

# 参与净利计算的成本项（freight 单独传参，不含在此；缺任一 -> 净利待确认）
COST_KEYS = ["product_cost", "last_mile", "storage", "ad_cost", "tax"]


def parse_args():
    p = argparse.ArgumentParser(description="每单净利 / 测款利润计算")
    p.add_argument("--input", required=True, help="手工填的成本链 JSON")
    p.add_argument("--stdout", action="store_true", help="打印结果")
    p.add_argument("--json-report", help="结构化结果输出路径")
    return p.parse_args()


def load(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def num(v):
    return None if v is None or v == "" else float(v)


def r2(v):
    return None if v is None else round(v, 2)


def calc(d):
    sale = num(d.get("sale_price"))
    comm_rate = num(d.get("commission_rate"))
    comm_rate = comm_rate if comm_rate is not None else 0.0

    if sale is None or sale <= 0:
        return {"error": "sale_price 必填且 > 0"}

    commission = sale * comm_rate

    def net(freight):
        if freight is None:
            return None
        parts = [num(d.get(k)) for k in COST_KEYS]
        if any(x is None for x in parts):
            return None
        return sale - commission - parts[0] - freight - parts[1] - parts[2] - parts[3] - parts[4]

    net_sea = net(num(d.get("freight_sea")))
    net_air = net(num(d.get("freight_air")))

    margin_sea = None if net_sea is None else (net_sea / sale)
    margin_air = None if net_air is None else (net_air / sale)

    return {
        "currency": d.get("currency", ""),
        "sale_price": sale,
        "commission": r2(commission),
        "net_per_unit_sea": r2(net_sea),
        "net_per_unit_air": r2(net_air),
        "net_margin_sea": None if margin_sea is None else round(margin_sea * 100, 1),
        "net_margin_air": None if margin_air is None else round(margin_air * 100, 1),
        "test_sale_profit": r2(net_sea),
        "pending": None if net_sea is not None else
                   "成本项有缺失（null），每单净利待确认",
    }


def fmt_cur(v, cur):
    return "%s %.2f" % (cur, v) if v is not None else "待确认"


def main():
    args = parse_args()
    try:
        d = load(args.input)
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)
        sys.exit(1)

    r = calc(d)
    if "error" in r:
        print("ERROR: " + r["error"], file=sys.stderr)
        sys.exit(1)

    cur = r.get("currency") or ""
    if args.stdout:
        print("售价:            %s" % fmt_cur(r["sale_price"], cur))
        print("佣金:            %s" % fmt_cur(r["commission"], cur))
        print("每单净利(海运):  %s" % fmt_cur(r["net_per_unit_sea"], cur))
        print("每单净利(空运):  %s" % fmt_cur(r["net_per_unit_air"], cur))
        print("净利率(海运):    %s" % (
            ("%.1f%%" % r["net_margin_sea"]) if r["net_margin_sea"] is not None else "待确认"))
        print("净利率(空运):    %s" % (
            ("%.1f%%" % r["net_margin_air"]) if r["net_margin_air"] is not None else "待确认"))
        print("测款利润(海运):  %s" % fmt_cur(r["test_sale_profit"], cur))
        if r["pending"]:
            print("备注: %s" % r["pending"])

    if args.json_report:
        with io.open(args.json_report, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)

    sys.exit(0)


if __name__ == "__main__":
    main()
