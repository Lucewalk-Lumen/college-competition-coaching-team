#!/usr/bin/env python3
"""工作台生成器：把诊断结论 JSON 渲染成自包含的可交互工作台 HTML。

使用边界（重要）：
  - `--out` **只应写当前工作目录内的路径**（如 `out/评审工作台.html`）。本脚本**拒绝写入
    系统目录与包内目录**，其余位置由调用方负责——**不要指向他人目录**（写错路径产生的
    文件无法从本脚本恢复）。
  - 输入 `--data` 支持 JSON 文件路径，或以 `{` 开头的内联 JSON 字符串。
  - 除 `--out` 指定的文件外，本脚本不写任何其他路径。
"""
import argparse
import json
import os
import sys

_BANNED_PREFIXES = ("/System", "/Library", "/usr", "/etc", "/bin", "/sbin", "/var", "/private/etc", "/private/var")


def _out_blocked(out_abs: str) -> str | None:
    for b in _BANNED_PREFIXES:
        if out_abs == b or out_abs.startswith(b + os.sep):
            return "system directory"
    pkg_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if out_abs == pkg_root or out_abs.startswith(pkg_root + os.sep):
        return "package directory"
    return None


def main() -> int:
    p = argparse.ArgumentParser(description="Render a workbench HTML from diagnostic JSON.")
    p.add_argument("--template", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"))
    p.add_argument("--data", required=True, help="Path to JSON file, or inline JSON string starting with '{'")
    p.add_argument("--out", required=True,
                   help="Output HTML path. Write inside the current working directory only "
                        "(e.g. out/review-board.html); do not point at system or package paths.")
    args = p.parse_args()

    if args.data.lstrip().startswith("{"):
        data = json.loads(args.data)
    else:
        with open(args.data, encoding="utf-8") as f:
            data = json.load(f)

    with open(args.template, encoding="utf-8") as f:
        tpl = f.read()

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    if "__WB_DATA__" not in tpl:
        print("ERROR: template missing __WB_DATA__ placeholder", file=sys.stderr)
        return 1
    html = tpl.replace("__WB_DATA__", payload)

    blocked = _out_blocked(os.path.abspath(args.out))
    if blocked:
        print("ERROR: --out must not point into a " + blocked, file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    print("OK: " + args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
