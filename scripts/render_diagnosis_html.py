#!/usr/bin/env python3
"""Render a validated diagnosis and its seasonality reports as one HTML file."""

import argparse
import json
import re
import sys
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

from check_diagnosis import check


ASSET = Path(__file__).resolve().parent.parent / "assets" / "diagnosis-report.html"
INLINE = re.compile(r"`(?P<code>[^`]+)`|\[(?P<label>[^\]]+)\]\((?P<url>[^)]+)\)|\*\*(?P<strong>[^*]+)\*\*")
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+)$")
LIST_ITEM = re.compile(r"^(?P<marker>[-+*]|\d+\.)[ \t]+(?P<text>.+)$")
DIVIDER = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
TABLE_CELL = re.compile(r"(?<!\\)\|")
TABLE_SEPARATOR = re.compile(r":?-{3,}:?")


def link(label, url):
    url = url.strip()
    try:
        parts = urlsplit(url)
    except ValueError:
        return label
    if any(char.isspace() for char in url) or "\\" in url:
        return label
    if (parts.scheme in ("https", "http") and parts.netloc) or url.startswith("#"):
        return '<a href="{}">{}</a>'.format(escape(url, quote=True), label)
    return label


def inline(text):
    parts = []
    cursor = 0
    for match in INLINE.finditer(text):
        parts.append(escape(text[cursor:match.start()]))
        if match["code"] is not None:
            parts.append("<code>{}</code>".format(escape(match["code"])))
        elif match["label"] is not None:
            parts.append(link(escape(match["label"]), match["url"]))
        else:
            parts.append("<strong>{}</strong>".format(escape(match["strong"])))
        cursor = match.end()
    parts.append(escape(text[cursor:]))
    return "".join(parts)


def cells(line):
    line = line.strip().lstrip("|")
    if line.endswith("|") and not line.endswith(r"\|"):
        line = line[:-1]
    return [value.strip().replace(r"\|", "|") for value in TABLE_CELL.split(line)]


def table(headers, rows):
    head = "".join('<th scope="col">{}</th>'.format(value) for value in headers)
    body = "".join("<tr>{}</tr>".format("".join("<td>{}</td>".format(value) for value in row)) for row in rows)
    return ('<div class="table-wrap" role="region" aria-label="数据表，可横向滚动" tabindex="0">'
            "<table><thead><tr>{}</tr></thead><tbody>{}</tbody></table></div>").format(head, body)


def table_at(lines, i):
    if i + 1 >= len(lines) or "|" not in lines[i]:
        return False
    header, separator = cells(lines[i]), cells(lines[i + 1])
    return len(header) == len(separator) and all(TABLE_SEPARATOR.fullmatch(value) for value in separator)


def render_markdown(markdown):
    """Render the report's headings, prose, lists, quotes, code blocks and GFM tables."""
    lines = markdown.strip().splitlines()
    if not lines:
        raise ValueError("报告正文为空")
    if lines[0].startswith("# "):
        # The surrounding panel supplies the document title.
        lines = lines[1:]

    html = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        header = HEADING.match(line)
        item = LIST_ITEM.match(line)
        if not line:
            i += 1
        elif line.startswith("```") or line.startswith("~~~"):
            fence = line[:3]
            i += 1
            start = i
            while i < len(lines) and not lines[i].strip().startswith(fence):
                i += 1
            html.append("<pre><code>{}</code></pre>".format(escape("\n".join(lines[start:i]))))
            i += 1
        elif header:
            level = min(6, max(3, len(header[1]) + 1))
            html.append("<h{0}>{1}</h{0}>".format(level, inline(header[2])))
            i += 1
        elif DIVIDER.fullmatch(line):
            html.append("<hr>")
            i += 1
        elif table_at(lines, i):
            headings = cells(lines[i])
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                values = cells(lines[i])
                values = (values + [""] * len(headings))[:len(headings)]
                rows.append([inline(value) for value in values])
                i += 1
            html.append(table([inline(value) for value in headings], rows))
        elif item:
            ordered = item["marker"].endswith(".")
            tag = "ol" if ordered else "ul"
            start_attr = ' start="{}"'.format(int(item["marker"][:-1])) if ordered else ""
            html.append("<{}{}>".format(tag, start_attr))
            while item and item["marker"].endswith(".") == ordered:
                html.append("<li>{}</li>".format(inline(item["text"])))
                i += 1
                item = LIST_ITEM.match(lines[i].strip()) if i < len(lines) else None
            html.append("</{}>".format(tag))
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(inline(lines[i].strip()[1:].strip()))
                i += 1
            html.append("<blockquote>{}</blockquote>".format("<br>\n".join(quote)))
        else:
            paragraph = [line]
            i += 1
            while i < len(lines):
                line = lines[i].strip()
                if (not line or HEADING.match(line) or LIST_ITEM.match(line)
                        or line.startswith((">", "```", "~~~")) or DIVIDER.fullmatch(line) or table_at(lines, i)):
                    break
                paragraph.append(line)
                i += 1
            html.append("<p>{}</p>".format(inline(" ".join(paragraph))))
    if not html:
        raise ValueError("报告仅含标题")
    return "\n".join(html)


def evidence_rows(records):
    rows = []
    for record in records:
        params = record["params"]
        if isinstance(params, dict):
            params = " · ".join("{}={}".format(key, value) for key, value in params.items())
        rows.append(["<code>{}</code>".format(escape(record["tool"])), escape(str(params)),
                     escape(record["site"]), escape(record["date"])])
    return rows


def render(data, report, seasonality, multiyear=None):
    errors = [detail for level, _, detail in check(data) if level == "ERROR"]
    if errors:
        raise ValueError("诊断未通过校验\n" + "\n".join(errors))

    topic = escape(str(data.get("topic") or data.get("asin") or "Amazon"))
    metadata = " · ".join(escape(str(data[key])) for key in ("site", "date") if data.get(key))
    amazon = link("Amazon 商品页", data["source_url"]) if data.get("source_url") else ""
    attachments = [
        ("report", "现状诊断", report),
        ("seasonality", "12 个月季节性", seasonality),
    ]
    if multiyear is not None:
        attachments.append(("multiyear", "多年季节性与同期对比", multiyear))
    nav = ['<a href="#{}">{}</a>'.format(anchor, label) for anchor, label, _ in attachments]
    nav.append('<a href="#evidence">取数记录</a>')
    panels = []
    for anchor, label, markdown in attachments:
        panels.append('<section id="{}"><h2>{}</h2>{}</section>'.format(anchor, label, render_markdown(markdown)))
    records = evidence_rows(data["evidence"])
    details = '<details><summary>查看取数记录（{} 条）</summary>{}</details>'.format(
        len(records), table(["工具", "参数", "站点", "日期"], records)
    )
    panels.append('<section id="evidence"><h2>取数证据</h2>{}</section>'.format(details))
    return Template(ASSET.read_text(encoding="utf-8")).substitute(
        topic=topic, metadata=metadata, source_link=amazon,
        nav="\n".join(nav), panels="\n".join(panels)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnosis", type=Path, required=True, help="已校验的诊断 JSON")
    parser.add_argument("--report", type=Path, required=True, help="诊断正文 Markdown")
    parser.add_argument("--seasonality", type=Path, required=True, help="12 个月季节性 Markdown")
    parser.add_argument("--multiyear", type=Path, help="多年季节性 Markdown（如有）")
    parser.add_argument("--output", type=Path, required=True, help="待生成的 HTML 文件")
    args = parser.parse_args()

    def read(path):
        return path.read_text(encoding="utf-8-sig")

    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("--output 必须使用 .html 扩展名")
        data = json.loads(read(args.diagnosis))
        if not isinstance(data, dict):
            raise ValueError("--diagnosis 必须是 JSON 对象")
        html = render(data, read(args.report), read(args.seasonality),
                      read(args.multiyear) if args.multiyear else None)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(html, encoding="utf-8")
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, "ERROR: {}\n".format(error))
    print("HTML: {}".format(args.output))


if __name__ == "__main__":
    sys.exit(main())
