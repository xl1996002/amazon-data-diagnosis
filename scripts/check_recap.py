#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
运营复盘层闸门（零依赖）。

校验 ③ 复盘月度快照：
  三组字段齐全 · evidence 非空 · 禁用字段未混入 · 净利一致性 · 无占位残留。
不强制「全 PASS 才有结论」——财务成本项手工填、拿不到标 null 属正常，
这里只拦结构性错误与失真值。

用法：
  python3 check_recap.py <复盘JSON> [--json-report <报告>.json]
"""
import argparse
import io
import json
import re
import sys

NL = chr(10)

FORBIDDEN = [
    ("profit_rate", "成本按 0 算的失真利润率字段"),
    ("price=0.0", "价格为 0 的失真值"),
    ("FBA fee", "本公司无 FBA，费用口径不适用"),
    ("FBA 费", "本公司无 FBA，费用口径不适用"),
    ("SPR", "SellerSprite 口径，禁止混入"),
]
PLACEHOLDERS = ["TODO", "待替换", "XXX_PLACEHOLDER", "{{", "}}"]
COST_KEYS = ["product_cost", "freight", "last_mile", "storage", "ad_cost", "tax"]
GROUPS = ["market", "self", "finance"]


def parse_args():
    p = argparse.ArgumentParser(description="运营复盘层闸门")
    p.add_argument("target", help="复盘 JSON 路径")
    p.add_argument("--json-report", help="结构化报告输出路径")
    return p.parse_args()


def load(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def flatten(obj):
    parts = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str):
                    parts.append(k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            parts.append(o)

    walk(obj)
    return NL.join(parts)


def check(d):
    findings = []

    # 0. 顶层必填
    for k in ("asin", "site", "snapshot"):
        if not d.get(k):
            findings.append(("ERROR", "MISSING_" + k.upper(), "缺顶层字段 %s" % k))

    # 1. 三组字段
    for g in GROUPS:
        if g not in d or not isinstance(d.get(g), dict):
            findings.append(("ERROR", "GROUP_MISSING", "缺复盘分组「%s」" % g))

    # 2. evidence
    ev = d.get("evidence") or []
    if not ev:
        findings.append(("ERROR", "EVIDENCE_MISSING", "evidence 为空，数字无出处"))
    for i, e in enumerate(ev):
        if not isinstance(e, dict):
            continue
        has_tool = e.get("tool")
        has_source = e.get("source")
        if not (has_tool or has_source):
            findings.append(("WARN", "EVIDENCE_SOURCE", "evidence[%d] 无 tool 也无 source" % i))
        for k in ("site", "date"):
            if not e.get(k):
                findings.append(("ERROR", "EVIDENCE_INCOMPLETE", "evidence[%d] 缺 %s" % (i, k)))

    # 3. 财务净利一致性（成本项齐全但净利为 null -> WARN）
    fin = d.get("finance") or {}
    sale = fin.get("sale_price")
    if sale is not None and float(sale) <= 0:
        findings.append(("ERROR", "FIN_SALE", "finance.sale_price 必须 > 0"))
    cost_missing = [k for k in COST_KEYS if fin.get(k) is None]
    if not cost_missing and fin.get("net_per_unit") is None:
        findings.append(("WARN", "FIN_NET_MISSING",
                         "成本项齐全但每单净利为 null，应可算出"))

    # 4. 禁用字段与占位
    text = flatten(d)
    for token, why in FORBIDDEN:
        if re.search(re.escape(token), text, re.I):
            findings.append(("ERROR", "FORBIDDEN_FIELD", "%s：%s" % (token, why)))
    for token in PLACEHOLDERS:
        if token in text:
            findings.append(("ERROR", "RESIDUE", "残留占位：%s" % token))

    return findings


def main():
    args = parse_args()
    try:
        d = load(args.target)
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)
        sys.exit(1)

    findings = check(d)
    errors = [f for f in findings if f[0] == "ERROR"]
    warns = [f for f in findings if f[0] == "WARN"]
    result = "PASS" if not errors else "FAIL"
    print("TARGET: " + args.target)
    for level, code, detail in findings:
        print("%s [%s] %s" % (level, code, detail))
    print("RESULT: %s (%d ERROR / %d WARN)" % (result, len(errors), len(warns)))

    if args.json_report:
        payload = {
            "target": args.target,
            "result": result,
            "errors": len(errors),
            "warnings": len(warns),
            "findings": [{"level": a, "code": b, "detail": c} for a, b, c in findings],
        }
        with io.open(args.json_report, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    sys.exit(0 if result == "PASS" else 1)


if __name__ == "__main__":
    main()
