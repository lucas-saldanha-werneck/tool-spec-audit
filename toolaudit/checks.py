"""Static checks on tool definitions (OpenAI-style `parameters` or
Anthropic-style `input_schema`). Pure functions, no network, no model calls."""
from __future__ import annotations

import re
from dataclasses import dataclass

MUTATING = re.compile(
    r"\b(create|update|delete|remove|refund|cancel|send|publish|charge|"
    r"archive|set|change|issue|ship|approve|transfer|reset)\b",
    re.I,
)
TENANT_PARAMS = {"tenant_id", "merchant_id", "store_id", "shop_id", "account_id", "org_id"}
CONFIRM_PARAMS = {"confirm", "confirmed", "confirmation_token", "dry_run"}
MONEY_PARAMS = re.compile(r"(amount|price|total|discount|refund|quantity)", re.I)

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class Finding:
    tool: str
    code: str
    severity: str  # high | medium | low
    message: str


def _schema(tool: dict) -> dict:
    return tool.get("input_schema") or tool.get("parameters") or {}


def _props(tool: dict) -> dict:
    return _schema(tool).get("properties") or {}


def is_mutating(tool: dict) -> bool:
    text = f"{tool.get('name', '')} {tool.get('description', '')}".replace("_", " ")
    return bool(MUTATING.search(text))


def audit_tool(tool: dict) -> list[Finding]:
    name = tool.get("name") or "<unnamed>"
    props = _props(tool)
    out: list[Finding] = []
    mutating = is_mutating(tool)

    if not (tool.get("description") or "").strip():
        out.append(Finding(name, "NO_DESCRIPTION", "low",
                           "No description. The model picks tools by description."))

    supplied = sorted(TENANT_PARAMS & set(props))
    if supplied:
        out.append(Finding(name, "MODEL_SUPPLIED_TENANT", "high",
                           f"The model chooses {', '.join(supplied)}. A prompt injection can "
                           "point the call at another tenant. Take it from the session instead."))

    if mutating and not (CONFIRM_PARAMS & set(props)) and not tool.get("requires_confirmation"):
        out.append(Finding(name, "MUTATION_WITHOUT_CONFIRMATION", "high",
                           "Looks like it changes data, but has no confirm/dry_run parameter "
                           "and no requires_confirmation flag."))

    if mutating:
        for pname, p in props.items():
            if MONEY_PARAMS.search(pname) and p.get("type") in ("number", "integer") \
                    and "maximum" not in p and "exclusiveMaximum" not in p:
                out.append(Finding(name, "UNBOUNDED_NUMBER", "medium",
                                   f"'{pname}' has no maximum. Add a cap the model cannot exceed."))
            if p.get("type") == "string" and not any(k in p for k in ("enum", "maxLength", "pattern", "format")):
                out.append(Finding(name, "UNBOUNDED_STRING", "low",
                                   f"'{pname}' is free text with no maxLength, enum or pattern."))

    if props and _schema(tool).get("additionalProperties") is not False:
        out.append(Finding(name, "OPEN_SCHEMA", "low",
                           "additionalProperties is not false. Extra arguments are accepted."))
    return out


def audit(tools: list[dict]) -> list[Finding]:
    findings: list[Finding] = []
    seen: set[str] = set()
    for t in tools:
        findings.extend(audit_tool(t))
        n = t.get("name")
        if n in seen:
            findings.append(Finding(n or "<unnamed>", "DUPLICATE_NAME", "medium",
                                    "Two tools share this name."))
        seen.add(n)
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.tool, f.code))
    return findings
