# tool-spec-audit

Independent demo, not affiliated with Bask Health.

A small linter for LLM tool definitions. You give it a JSON file with the tools an assistant can call. It reads each one and lists the ones that could let a model do damage: a data change with no confirmation step, a tenant ID the model fills in, a money amount with no cap.

I built it after reading a job post for an AI engineer role on a merchant copilot. That kind of assistant reads store data and takes actions for a merchant, so the tool definitions are where a mistake costs money. The checks are static. They do not call a model.

## Run it

Python 3.10 or newer, no dependencies.

```
python -m toolaudit examples/sample_tools.json
```

The file can be a list of tools, an object with a `tools` key, or OpenAI-style `{"type": "function", "function": {...}}` entries. Both `parameters` and `input_schema` work. The exit code is 1 if anything at or above `--fail-on` (default `high`) is found, so you can use it in CI.

## Checks

| Code | Severity | Fires when |
|---|---|---|
| `MODEL_SUPPLIED_TENANT` | high | A parameter like `store_id` or `merchant_id` is left to the model. A prompt injection could aim the call at another tenant. |
| `MUTATION_WITHOUT_CONFIRMATION` | high | The name or description looks like a write, and there is no `confirm` or `dry_run` parameter and no `requires_confirmation: true` on the tool. |
| `UNBOUNDED_NUMBER` | medium | A write tool has an amount, price, total or quantity with no `maximum`. |
| `DUPLICATE_NAME` | medium | Two tools share a name. |
| `UNBOUNDED_STRING` | low | A write tool has a free-text string with no `maxLength`, `enum`, `pattern` or `format`. |
| `OPEN_SCHEMA` | low | `additionalProperties` is not `false`. |
| `NO_DESCRIPTION` | low | The description is empty. |

## Example

`examples/sample_tools.json` is an invented tool set. It is not taken from any real product. Running it gives 7 findings across 6 tools. The tool that updates a product price takes `store_id` from the model, has no confirmation and no cap on `price`, so it gets two high findings and one medium. The tools `get_order` and `list_products` come out clean.

## Tests

```
pip install pytest
python -m pytest -q
```

## What was tested

- 13 offline unit tests: each check fires on a bad tool and stays quiet on a good one, the sorting, OpenAI-style unwrapping, and the CLI exit code on the sample file.
- The same suite runs in GitHub Actions on Ubuntu with Python 3.12, plus one run of the CLI on the sample file.
- I ran it locally on Python 3.15 on macOS.

## What was not tested

- Real tool definitions from any product. The only input is the invented sample.
- Whether the checks agree with what a security reviewer would flag. The rules are my judgment and they are blunt.
- The "looks like a write" check is a word match on the name and description. It will miss a tool named `process_order` and will flag a read tool whose description says "set of".
- It cannot see what happens at run time. A tool can have a `confirm` flag and still ignore it. Whether the server checks the tenant is outside what a spec can show.
- Python versions other than 3.12 in CI and 3.15 locally.
