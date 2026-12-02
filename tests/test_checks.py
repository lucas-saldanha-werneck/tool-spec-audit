import json
import pathlib

from toolaudit.checks import audit, audit_tool, is_mutating
from toolaudit.cli import load_tools, main

ROOT = pathlib.Path(__file__).resolve().parent.parent


def codes(tool):
    return {f.code for f in audit_tool(tool)}


def test_read_tool_is_clean_enough():
    t = {"name": "get_order", "description": "Read one order.",
         "input_schema": {"type": "object", "additionalProperties": False,
                          "properties": {"order_id": {"type": "string", "pattern": "^o"}}}}
    assert codes(t) == set()


def test_mutation_without_confirmation_flagged():
    t = {"name": "delete_product", "description": "Delete a product.",
         "parameters": {"type": "object", "properties": {"id": {"type": "string", "maxLength": 20}},
                        "additionalProperties": False}}
    assert "MUTATION_WITHOUT_CONFIRMATION" in codes(t)


def test_confirm_param_or_flag_satisfies_check():
    base = {"name": "cancel_order", "description": "Cancel an order."}
    with_param = {**base, "input_schema": {"properties": {"confirm": {"type": "boolean"}}}}
    with_flag = {**base, "requires_confirmation": True}
    assert "MUTATION_WITHOUT_CONFIRMATION" not in codes(with_param)
    assert "MUTATION_WITHOUT_CONFIRMATION" not in codes(with_flag)


def test_model_supplied_tenant_is_high():
    t = {"name": "get_orders", "description": "Read orders.",
         "input_schema": {"properties": {"tenant_id": {"type": "string"}}}}
    f = [x for x in audit_tool(t) if x.code == "MODEL_SUPPLIED_TENANT"]
    assert f and f[0].severity == "high"


def test_unbounded_number_only_for_mutations():
    read = {"name": "get_total", "description": "Read totals.",
            "input_schema": {"properties": {"amount": {"type": "number"}}}}
    write = {"name": "refund_order", "description": "Refund.", "requires_confirmation": True,
             "input_schema": {"properties": {"amount": {"type": "number"}}}}
    assert "UNBOUNDED_NUMBER" not in codes(read)
    assert "UNBOUNDED_NUMBER" in codes(write)


def test_maximum_silences_unbounded_number():
    t = {"name": "refund_order", "description": "Refund.", "requires_confirmation": True,
         "input_schema": {"properties": {"amount": {"type": "number", "maximum": 10}}}}
    assert "UNBOUNDED_NUMBER" not in codes(t)


def test_no_description_and_open_schema():
    t = {"name": "search", "description": " ",
         "input_schema": {"properties": {"q": {"type": "string"}}}}
    assert {"NO_DESCRIPTION", "OPEN_SCHEMA"} <= codes(t)


def test_duplicate_names():
    t = {"name": "a", "description": "x"}
    assert any(f.code == "DUPLICATE_NAME" for f in audit([t, dict(t)]))


def test_is_mutating_uses_name_with_underscores():
    assert is_mutating({"name": "update_product_price", "description": ""})
    assert not is_mutating({"name": "list_products", "description": "List products."})


def test_load_tools_unwraps_openai_format():
    data = [{"type": "function", "function": {"name": "x", "description": "d"}}]
    assert load_tools(data)[0]["name"] == "x"


def test_findings_sorted_high_first():
    findings = audit(load_tools(json.loads((ROOT / "examples/sample_tools.json").read_text())))
    sev = [f.severity for f in findings]
    assert sev == sorted(sev, key=["high", "medium", "low"].index)


def test_sample_file_expected_findings():
    tools = load_tools(json.loads((ROOT / "examples/sample_tools.json").read_text()))
    got = {(f.tool, f.code) for f in audit(tools)}
    assert ("update_product_price", "MUTATION_WITHOUT_CONFIRMATION") in got
    assert ("update_product_price", "MODEL_SUPPLIED_TENANT") in got
    assert ("update_product_price", "UNBOUNDED_NUMBER") in got
    assert ("refund_order", "UNBOUNDED_STRING") in got
    assert ("search_help_docs", "NO_DESCRIPTION") in got
    assert not any(t == "get_order" for t, _ in got)
    assert not any(t == "list_products" for t, _ in got)


def test_cli_exit_codes(capsys):
    sample = str(ROOT / "examples/sample_tools.json")
    assert main([sample]) == 1
    out = capsys.readouterr().out
    assert "update_product_price" in out
