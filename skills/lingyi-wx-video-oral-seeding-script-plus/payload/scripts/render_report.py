#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""视频号口播种草脚本生成—— 输出后端报告

后端返回完整、可交付的报告正文。本脚本从接口响应里取出来原样写盘，**不做任何转换**：

    data.result.html      → 完整单文件 HTML 报告（优先；data.html 也兼容读取）
    data.result.markdown  → Markdown 报告（回落）

优先级由 --format 控制，默认 auto：有 html 就出 html，没有才出 md。
后端上线 HTML 之前，auto 会一直走 markdown 分支，行为与改造前一致。

用法:
    python3 render_report.py --in <resp.json> --out <report.html>
    python3 render_report.py --in <resp.json> --out <report.md> --format md

stdout 输出一行 JSON，供 generate_script.py 解析实际落盘路径、格式与 HTML 结构版本：
    {"path": "/abs/path/report.html", "format": "html", "html_version": "2.0"}

退出码:
    0  成功
    22 输入文件读不到 / 写盘失败
    23 响应里既没有 html 也没有 markdown（或指定格式的字段缺失）
"""

import argparse
import json
import sys
from pathlib import Path

E_OK = 0
E_IO = 22
E_NO_CONTENT = 23

EXT = {"html": ".html", "md": ".md"}
# --out 带的是这几种扩展名时按实际格式替换；别的（如「报告v1.2」里的「.2」）不当扩展名，直接追加
REPORT_EXTS = (".md", ".markdown", ".html", ".htm")


def _data(obj):
    """定位 data，拿不到返回空 dict。"""
    if not isinstance(obj, dict):
        return {}
    data = obj.get("data")
    return data if isinstance(data, dict) else {}


def _result(obj):
    """定位 data.result，拿不到返回空 dict。"""
    result = _data(obj).get("result")
    return result if isinstance(result, dict) else {}


def _text(result, key):
    v = result.get(key)
    return v if isinstance(v, str) and v.strip() else None


def _html(resp):
    """取 HTML 报告：先 data.result.html，再兼容 data.html。返回 (正文, html_version)。"""
    for layer in (_result(resp), _data(resp)):
        html = _text(layer, "html")
        if html:
            hv = layer.get("html_version")
            return html, ("" if hv is None else str(hv))
    return None, ""


def pick(resp, fmt):
    """按 fmt 选出 (格式, 正文, html_version)。选不到返回 (None, None, "")。"""
    html, hv = _html(resp)
    md = _text(_result(resp), "markdown")
    if fmt == "html":
        return ("html", html, hv) if html else (None, None, "")
    if fmt == "md":
        return ("md", md, "") if md else (None, None, "")
    # auto：html 优先，markdown 回落
    if html:
        return "html", html, hv
    if md:
        return "md", md, ""
    return None, None, ""


def resolve_out(out, fmt):
    """把 --out 的扩展名对齐到实际格式，避免 html 内容落进 .md 文件。"""
    p = Path(out)
    want = EXT[fmt]
    if p.suffix.lower() == want:
        return p
    if p.suffix.lower() in REPORT_EXTS:
        return p.with_suffix(want)
    return p.with_name(p.name + want)


def main():
    ap = argparse.ArgumentParser(description="输出后端报告（视频号口播种草脚本生成；HTML 优先，Markdown 回落）")
    ap.add_argument("--in", dest="inp", required=True, help="输入接口响应 JSON 路径")
    ap.add_argument("--out", required=True, help="输出报告路径（扩展名会按实际格式自动对齐）")
    ap.add_argument("--format", choices=["auto", "html", "md"], default="auto",
                    help="auto=有 html 用 html，没有回落 md（默认）")
    args = ap.parse_args()

    inp = Path(args.inp)
    try:
        resp = json.loads(inp.read_text("utf-8"))
    except FileNotFoundError:
        print("[render_report] 输入文件不存在：%s" % inp, file=sys.stderr)
        sys.exit(E_IO)
    except (json.JSONDecodeError, OSError) as e:
        print("[render_report] 读取/解析失败：%s" % e, file=sys.stderr)
        sys.exit(E_IO)

    fmt, body, html_version = pick(resp, args.format)
    if not body:
        if args.format == "auto":
            print("[render_report] 响应里既没有 data.result.html 也没有 data.result.markdown",
                  file=sys.stderr)
        else:
            print("[render_report] 响应里没有 data.result.%s"
                  % ("html" if args.format == "html" else "markdown"), file=sys.stderr)
        sys.exit(E_NO_CONTENT)

    try:
        out = resolve_out(args.out, fmt)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(body if body.endswith("\n") else body + "\n", "utf-8")
    except (OSError, ValueError) as e:
        print("[render_report] 写盘失败：%s" % e, file=sys.stderr)
        sys.exit(E_IO)

    info = {"path": str(out.resolve()), "format": fmt}
    if fmt == "html":
        info["html_version"] = html_version
    print(json.dumps(info, ensure_ascii=False))
    print("[render_report] 已写入（后端 %s 原样直出）：%s" % (fmt, out), file=sys.stderr)
    sys.exit(E_OK)


if __name__ == "__main__":
    main()
