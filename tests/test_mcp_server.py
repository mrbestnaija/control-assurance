"""Integration test for the MCP server: a real handshake over the real protocol, then each tool.

The load-bearing tests are the confinement ones. `prove` copies a tree, mutates it and runs pytest -- so a
server that accepted a free-text root would let any connected model execute the test suite of any directory on
the machine. test_prove_refuses_with_no_allowlist and test_prove_refuses_outside_the_allowlist are the only
reason it is safe to hand this to an AI client at all.
"""

from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control_assurance import mcp_server as M  # noqa: E402

CLEAN_REPORT = """# Report

```yaml
claims:
  - id: C1
    text: the gate exits zero
    class: OBSERVED
    command: python scripts/check.py
```
"""

BAD_REPORT = """# Report

```yaml
claims:
  - id: C1
    text: breadth is 12
    class: DERIVED
    formula: n / t
```
"""


def rpc(method, params=None, mid=1):
    return M.handle({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


# ------------------------------------------------------------------ protocol
def test_initialize_echoes_the_clients_protocol_version():
    r = rpc("initialize", {"protocolVersion": "2099-01-01", "capabilities": {}})
    assert r["result"]["protocolVersion"] == "2099-01-01", (
        "the version must be echoed: a hardcoded string is the field most likely to drift out from under a "
        "pinned server, and these tools use no version-specific feature")
    assert r["result"]["capabilities"]["tools"] == {"listChanged": False}
    assert r["result"]["serverInfo"]["name"] == "control-assurance"


def test_initialize_falls_back_when_the_client_sends_no_version():
    assert rpc("initialize", {})["result"]["protocolVersion"] == M.SPEC_REVISION


def test_notifications_are_never_answered():
    assert M.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_unknown_method_is_a_protocol_error():
    assert rpc("tools/nope")["error"]["code"] == -32601


def test_unknown_tool_is_a_protocol_error_not_a_tool_error():
    """Per spec: an unknown tool is a JSON-RPC error; a tool that ran and failed is isError."""
    r = rpc("tools/call", {"name": "definitely_not_a_tool", "arguments": {}})
    assert r["error"]["code"] == -32602
    assert "Unknown tool" in r["error"]["message"]


def test_tools_list_shape_matches_the_spec():
    tools = rpc("tools/list")["result"]["tools"]
    assert {t["name"] for t in tools} == {"prove", "discover", "check_claim_labels"}
    for t in tools:
        assert t["inputSchema"]["type"] == "object"
        assert isinstance(t["description"], str) and t["description"]
        assert isinstance(t["inputSchema"].get("properties"), dict)


def test_malformed_json_gets_a_parse_error_and_the_loop_survives():
    out = io.StringIO()
    M.serve(stdin=io.StringIO('not json\n{"jsonrpc":"2.0","id":7,"method":"ping"}\n'), stdout=out)
    lines = [json.loads(x) for x in out.getvalue().strip().splitlines()]
    assert lines[0]["error"]["code"] == -32700
    assert lines[1]["id"] == 7 and lines[1]["result"] == {}, "a bad line must not kill the session"


# ------------------------------------------------------------------ confinement (the load-bearing part)
def test_prove_refuses_with_no_allowlist(monkeypatch, tmp_path):
    """FAIL-CLOSED. An operator who has not said which repos may be proved has not authorised all of them."""
    monkeypatch.delenv(M.ROOTS_ENV, raising=False)
    r = rpc("tools/call", {"name": "prove", "arguments": {"root": str(tmp_path)}})
    assert r["result"]["isError"] is True
    body = r["result"]["content"][0]["text"]
    assert "no filesystem roots are allowed" in body
    assert M.ROOTS_ENV in body, "the refusal must say how to fix it"


def test_prove_refuses_outside_the_allowlist(monkeypatch, tmp_path):
    allowed = tmp_path / "allowed"
    (allowed / "config").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setenv(M.ROOTS_ENV, str(allowed))
    r = rpc("tools/call", {"name": "prove", "arguments": {"root": str(outside)}})
    assert r["result"]["isError"] is True
    assert "outside every allowed root" in r["result"]["content"][0]["text"]


def test_dotdot_cannot_escape_the_allowlist(monkeypatch, tmp_path):
    """Resolution happens BEFORE the comparison, so traversal is not a bypass."""
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    monkeypatch.setenv(M.ROOTS_ENV, str(allowed))
    with pytest.raises(M.Refused) as e:
        M.resolve_root(str(allowed / ".." / "elsewhere"))
    assert "outside every allowed root" in str(e.value)


def test_a_subdirectory_of_an_allowed_root_is_allowed(monkeypatch, tmp_path):
    allowed = tmp_path / "allowed"
    sub = allowed / "nested" / "deep"
    sub.mkdir(parents=True)
    monkeypatch.setenv(M.ROOTS_ENV, str(allowed))
    assert M.resolve_root(str(sub)) == sub.resolve()


def test_an_allowed_but_nonexistent_root_is_refused(monkeypatch, tmp_path):
    monkeypatch.setenv(M.ROOTS_ENV, str(tmp_path))
    with pytest.raises(M.Refused) as e:
        M.resolve_root(str(tmp_path / "ghost"))
    assert "does not exist" in str(e.value)


def test_registry_must_resolve_inside_root(monkeypatch, tmp_path):
    """Otherwise `registry` is a second, unconfined path argument."""
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    monkeypatch.setenv(M.ROOTS_ENV, str(allowed))
    r = rpc("tools/call", {"name": "prove",
                           "arguments": {"root": str(allowed), "registry": "../../etc/passwd"}})
    assert r["result"]["isError"] is True
    assert "must resolve inside `root`" in r["result"]["content"][0]["text"]


@pytest.mark.parametrize("bad", [0, -1, M.MAX_PROVE_TIMEOUT + 1, "300", 1.5, True])
def test_timeout_is_validated(monkeypatch, tmp_path, bad):
    allowed = tmp_path / "allowed"
    (allowed / "config").mkdir(parents=True)
    (allowed / "config" / "control_registry.yml").write_text("controls: []", encoding="utf-8")
    monkeypatch.setenv(M.ROOTS_ENV, str(allowed))
    r = rpc("tools/call", {"name": "prove", "arguments": {"root": str(allowed), "timeout": bad}})
    assert r["result"]["isError"] is True
    assert "timeout" in r["result"]["content"][0]["text"]


# ------------------------------------------------------------------ check_claim_labels needs no root
def test_check_claim_labels_works_with_no_allowlist_at_all(monkeypatch):
    """It takes TEXT, so it has no filesystem surface to confine. That is why it is exempt."""
    monkeypatch.delenv(M.ROOTS_ENV, raising=False)
    r = rpc("tools/call", {"name": "check_claim_labels", "arguments": {"text": CLEAN_REPORT}})
    assert r["result"]["isError"] is False
    payload = json.loads(r["result"]["content"][0]["text"])
    assert payload["verdict"] == "CLEAN" and payload["n_problems"] == 0


def test_check_claim_labels_catches_a_derived_claim_missing_its_assumption():
    r = rpc("tools/call", {"name": "check_claim_labels",
                           "arguments": {"text": BAD_REPORT, "source": "r.md"}})
    payload = json.loads(r["result"]["content"][0]["text"])
    assert payload["verdict"] == "PROBLEMS"
    joined = " ".join(p["problem"] for p in payload["problems"])
    assert "requires `assumption`" in joined
    assert "bare ambiguous quantity 'breadth'" in joined, "the ambiguity register must fire too"
    assert all(p["report"] == "r.md" for p in payload["problems"])


def test_a_missing_ledger_is_a_problem_only_when_required():
    base = {"name": "check_claim_labels", "arguments": {"text": "# no ledger here"}}
    assert json.loads(rpc("tools/call", base)["result"]["content"][0]["text"])["n_problems"] == 0
    req = {"name": "check_claim_labels", "arguments": {"text": "# no ledger here", "required": True}}
    assert json.loads(rpc("tools/call", req)["result"]["content"][0]["text"])["n_problems"] == 1


@pytest.mark.parametrize("args", [{}, {"text": 123}, {"text": "x", "source": 5}, {"text": "x", "required": "yes"}])
def test_check_claim_labels_validates_its_inputs(args):
    r = rpc("tools/call", {"name": "check_claim_labels", "arguments": args})
    assert r["result"]["isError"] is True


# ------------------------------------------------------------------ no billing, and say so
def test_there_is_no_billing_or_metering_in_this_module():
    """The instruction was "without billing". Pinned so a later edit cannot add one silently.

    SCANS CODE, NOT PROSE. The first version of this test matched raw file text and failed on the word
    "metering" inside the docstring that explains there IS no metering -- a scanner that cannot tell a mention
    from an implementation. That is the same defect as a secrets rule firing on a sha256 field, and the rule was
    wrong rather than the prose, so the rule changed: identifiers and imports only, via AST. Docstrings and
    comments are not identifiers, so explaining the absence can never trip it.
    """
    import ast
    tree = ast.parse(Path(M.__file__).read_text(encoding="utf-8"))

    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id.lower())
        elif isinstance(node, ast.Attribute):
            names.add(node.attr.lower())
        elif isinstance(node, ast.arg):
            names.add(node.arg.lower())
        elif isinstance(node, ast.Import):
            names.update(a.name.split(".")[0].lower() for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0].lower())

    forbidden = {"stripe", "paddle", "braintree", "api_key", "apikey", "meter", "metering",
                 "usage_counter", "billing", "charge", "invoice", "subscription"}
    hits = sorted(names & forbidden)
    assert not hits, f"billing/metering identifiers present: {hits} -- explicitly out of scope"


def test_print_roots_reports_the_empty_default(monkeypatch, capsys):
    monkeypatch.delenv(M.ROOTS_ENV, raising=False)
    assert M.main(["--print-roots"]) == 0
    out = capsys.readouterr().out
    assert "<empty>" in out and "REFUSE" in out
