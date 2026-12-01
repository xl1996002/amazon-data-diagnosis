#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据诊断报告闸门（零依赖）。

检查：evidence 来源完整 · 禁用字段未混入 · 五维齐全 · 系数脚本可复算
      · 无占位残留。

用法：
  python3 check_diagnosis.py <诊断JSON 或 诊断目录> [--json-report <报告>.json]
"""
import argparse
import glob
import io
import json
import os
import re
import sys
from urllib.parse import urlsplit

NL = chr(10)

FORBIDDEN = [
    ("profit_rate", "成本按 0 算的失真利润率字段"),
    ("price=0.0", "价格为 0 的失真值"),
    ("FBA fee", "本公司无 FBA，费用口径不适用"),
    ("FBA 费", "本公司无 FBA，费用口径不适用"),
    ("SPR", "SellerSprite 口径，禁止混入"),
]
PLACEHOLDERS = ["TODO", "待替换", "XXX_PLACEHOLDER", "{{", "}}"]
DIM_NAMES = ["市场结构", "需求与词", "竞争位", "页面资产", "商业可行性"]


def parse_args():
    p = argparse.ArgumentParser(description="数据诊断报告闸门")
    p.add_argument("target", help="诊断 JSON 路径，或诊断目录")
    p.add_argument("--json-report", help="结构化报告输出路径")
    return p.parse_args()


def resolve(path):
    if os.path.isfile(path):
        return path
    cands = sorted(glob.glob(os.path.join(path, "*_数据诊断_*.json")))
    if not cands:
        raise ValueError("目录里找不到 *_数据诊断_*.json")
    return cands[-1]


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


AMAZON_SITES = {"amazon.co.uk": "GB", "amazon.de": "DE", "amazon.fr": "FR", "amazon.com": "US"}
SITE_PARAMS = ("amz_site", "keyword_support_site", "site", "amz_seller_site")


def check_sites(d):
    findings = []
    site = d.get("site")
    if not isinstance(site, str) or not site.strip():
        return [("ERROR", "SITE_MISSING", "缺少报告站点 site")]
    url = d.get("source_url")
    if url:
        try:
            host = (urlsplit(url).hostname or "").lower()
        except (ValueError, TypeError, AttributeError):
            host = ""
        if not host:
            findings.append(("ERROR", "SOURCE_URL", "商品链接缺少有效主机名"))
        for domain, expected in AMAZON_SITES.items():
            if (host == domain or host.endswith("." + domain)) and expected != site:
                findings.append(("ERROR", "URL_SITE", "商品链接与报告站点不一致"))
                break
    for i, evidence in enumerate(d.get("evidence") or []):
        if not isinstance(evidence, dict) or evidence.get("site") != site:
            findings.append(("ERROR", "EVIDENCE_SITE", "evidence[%d] 与报告站点不一致" % i))
            continue
        params = evidence.get("params")
        if isinstance(params, dict):
            sites = [params[key] for key in SITE_PARAMS if key in params]
        elif isinstance(params, str):
            sites = re.findall(r"(?:^|[?&,;\s])(?:%s)\s*=\s*([A-Za-z]+)\b" % "|".join(SITE_PARAMS), params)
        else:
            sites = []
        if any(value != site for value in sites):
            findings.append(("ERROR", "PARAM_SITE", "evidence[%d] 的取数参数与报告站点不一致" % i))
    return findings


def check(d):
    findings = check_sites(d)

    # 1. evidence
    ev = d.get("evidence") or []
    if not ev:
        findings.append(("ERROR", "EVIDENCE_MISSING", "evidence 为空，数字无出处"))
    for i, e in enumerate(ev):
        if not isinstance(e, dict):
            continue
        miss = [k for k in ("tool", "params", "site", "date") if not e.get(k)]
        if miss:
            findings.append(("ERROR", "EVIDENCE_INCOMPLETE",
                             "evidence[%d] 缺字段：%s" % (i, ", ".join(miss))))

    # 2. 五维
    dims = d.get("five_dimensions") or []
    got = [x.get("name") for x in dims if isinstance(x, dict)]
    for name in DIM_NAMES:
        if name not in got:
            findings.append(("ERROR", "DIM_MISSING", "五维诊断缺「%s」" % name))
    for x in dims:
        if not isinstance(x, dict):
            continue
        miss = [k for k in ("conclusion", "number", "action") if not x.get(k)]
        if miss:
            findings.append(("ERROR", "DIM_INCOMPLETE",
                             "「%s」缺 %s" % (x.get("name", "?"), ", ".join(miss))))

    # 3. 季节性系数
    se = d.get("seasonality") or {}
    if not se:
        findings.append(("ERROR", "SEASON_MISSING", "缺 Sorftime 季节性系数"))
    else:
        if se.get("source") != "seasonality_index.py":
            findings.append(("ERROR", "SEASON_SOURCE", "系数来源不是 seasonality_index.py"))
        if "window_peak" not in str(se.get("method", "")):
            findings.append(("ERROR", "SEASON_METHOD", "系数算法与脚本口径不符"))
        if se.get("in_listing") is True:
            findings.append(("ERROR", "SEASON_IN_LISTING", "季节性系数不得写进 Listing 文案"))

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
        path = resolve(args.target)
        d = load(path)
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)
        sys.exit(1)

    findings = check(d)
    errors = [f for f in findings if f[0] == "ERROR"]
    warns = [f for f in findings if f[0] == "WARN"]
    result = "PASS" if not errors else "FAIL"
    print("TARGET: " + path)
    for level, code, detail in findings:
        print("%s [%s] %s" % (level, code, detail))
    print("RESULT: %s (%d ERROR / %d WARN)" % (result, len(errors), len(warns)))

    if args.json_report:
        payload = {
            "target": path,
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
