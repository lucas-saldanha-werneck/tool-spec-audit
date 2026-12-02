from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

from .checks import audit


def load_tools(data) -> list[dict]:
    if isinstance(data, dict):
        data = data.get("tools", [])
    # unwrap OpenAI {"type": "function", "function": {...}}
    return [t["function"] if "function" in t else t for t in data]


def render(tools: list[dict], findings) -> str:
    counts = Counter(f.severity for f in findings)
    lines = [f"# Tool spec audit", "",
             f"{len(tools)} tools, {len(findings)} findings "
             f"(high {counts['high']}, medium {counts['medium']}, low {counts['low']}).", ""]
    for f in findings:
        lines.append(f"- **{f.severity.upper()}** `{f.tool}` {f.code}: {f.message}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tool-spec-audit",
                                 description="Lint LLM tool definitions (JSON file).")
    ap.add_argument("file")
    ap.add_argument("--fail-on", choices=["high", "medium", "low"], default="high")
    args = ap.parse_args(argv)
    with open(args.file, encoding="utf-8") as fh:
        tools = load_tools(json.load(fh))
    findings = audit(tools)
    sys.stdout.write(render(tools, findings))
    order = ["high", "medium", "low"]
    limit = order.index(args.fail_on)
    return 1 if any(order.index(f.severity) <= limit for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
