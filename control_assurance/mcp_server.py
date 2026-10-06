"""MCP server exposing control-assurance to any MCP-capable AI client. stdio, JSON-RPC 2.0, no SDK dependency.

Three tools:

    prove               -- mutation-prove registered controls: mutate the anchor, run the named test, and
                           require the test to FAIL. A control whose test passes under mutation proves nothing.
    discover            -- scan a repo and emit candidate control registrations.
    check_claim_labels  -- check a prose report's claims ledger: each class owes its own evidence.

WHY NO SDK. The package's install footprint is `pyyaml` and `pytest`. MCP's stdio transport is JSON-RPC 2.0
over newline-delimited stdin/stdout and the server needs exactly four methods, so a dependency on the `mcp`
SDK would be a larger supply-chain surface than the protocol it speaks. Shapes verified 2026-10-06 against
https://modelcontextprotocol.io/specification/2025-06-18/server/tools rather than from memory.

VERSION NEGOTIATION. `initialize` echoes back the client's requested `protocolVersion` when it sends one, and
falls back to SPEC_REVISION otherwise. Echoing is deliberate: a hardcoded version string is the field most
likely to drift out from under a pinned server, and this server's three tools use no version-specific feature.

=== SECURITY, and this is the load-bearing part of the file =========================================

The spec's own security section requires a server to validate inputs and implement access controls. For this
server that is not boilerplate:

    `prove` COPIES A TREE, APPLIES A MUTATION TO IT, AND RUNS PYTEST ON THE RESULT.

That is arbitrary code execution, driven by a path, reachable by any client that can speak to this process. A
server exposing it with a free-text `root` would let a connected model run the test suite of any directory on
the machine -- including one it had just written files into.

So filesystem roots are ALLOWLISTED and the allowlist is EMPTY BY DEFAULT:

    CONTROL_ASSURANCE_MCP_ROOTS=/abs/path/one:/abs/path/two     (os.pathsep-separated)

With no allowlist, `prove` and `discover` refuse every call and say why. Fail-closed is the only safe default
for a code-execution tool: an operator who has not yet decided which repos may be proved has not implicitly
authorised all of them. `check_claim_labels` is exempt because it takes report TEXT and never touches the
filesystem -- the one tool with no surface to confine.

Confinement resolves symlinks before comparing (`Path.resolve()`), so `<allowed>/../../etc` does not escape.

NOT IN THIS FILE, deliberately: API-key metering and billing. The operator's instruction was "build the MCP
wrapper without billing", so there is no key check, no usage counter and no payment hook. This server is
therefore NOT ready to expose to untrusted callers over a network -- it is ready for a local, trusted MCP
client. Metering is a separate change-set and must not be inferred from this one.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any

SPEC_REVISION = "2025-06-18"          # the revision whose shapes this server was verified against
SERVER_NAME = "control-assurance"
ROOTS_ENV = "CONTROL_ASSURANCE_MCP_ROOTS"
DEFAULT_PROVE_TIMEOUT = 300
MAX_PROVE_TIMEOUT = 1800


# --------------------------------------------------------------------------------------- root confinement
def allowed_roots() -> list[Path]:
    raw = os.environ.get(ROOTS_ENV, "").strip()
    if not raw:
        return []
    out = []
    for part in raw.split(os.pathsep):
        part = part.strip()
        if part:
            try:
                out.append(Path(part).resolve(strict=False))
            except Exception:                                  # noqa: BLE001 -- a bad entry is not a root
                continue
    return out


class Refused(Exception):
    """A tool-level refusal: reported to the caller as isError, never as a crash."""


def resolve_root(candidate: str) -> Path:
    """The resolved path, or Refused. Resolution happens BEFORE the comparison so symlinks cannot escape."""
    roots = allowed_roots()
    if not roots:
        raise Refused(
            f"refused: no filesystem roots are allowed. This tool copies a tree, mutates it and runs pytest, "
            f"so it is allowlisted and the allowlist is empty by default. Set {ROOTS_ENV} to an "
            f"{os.pathsep!r}-separated list of absolute paths that may be proved.")
    if not candidate or not str(candidate).strip():
        raise Refused("refused: `root` is required and must be a non-empty path")
    try:
        want = Path(candidate).resolve(strict=False)
    except Exception as exc:                                   # noqa: BLE001
        raise Refused(f"refused: `root` is not a usable path: {type(exc).__name__}") from None
    for allowed in roots:
        if want == allowed or allowed in want.parents:
            if not want.exists():
                raise Refused(f"refused: {want.as_posix()} is inside an allowed root but does not exist")
            return want
    raise Refused(
        f"refused: {want.as_posix()} is outside every allowed root "
        f"({', '.join(r.as_posix() for r in roots)}). Resolution happens before the comparison, so '..' and "
        f"symlinks cannot escape.")


# --------------------------------------------------------------------------------------- tools
TOOLS: list[dict[str, Any]] = [
    {
        "name": "prove",
        "title": "Mutation-prove registered controls",
        "description": (
            "Mutation-prove controls in a repo's control registry. For each control: apply its mutation to a "
            "sandboxed copy, run its named test, and require the test to FAIL. A control whose test still "
            "passes under mutation proves nothing and is reported as such. Requires the repo to be inside an "
            "allowlisted root -- this tool runs pytest."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "root": {"type": "string", "description": "Absolute path to the repo. Must be inside an "
                                                          "allowlisted root."},
                "registry": {"type": "string",
                             "description": "Registry path relative to root. Default config/control_registry.yml"},
                "name": {"type": "string", "description": "Prove only this control. Omit to prove all."},
                "timeout": {"type": "integer",
                            "description": f"Per-test timeout in seconds. Default {DEFAULT_PROVE_TIMEOUT}, "
                                           f"max {MAX_PROVE_TIMEOUT}."},
            },
            "required": ["root"],
        },
    },
    {
        "name": "discover",
        "title": "Discover candidate controls",
        "description": ("Scan a repo and emit candidate control registrations as registry YAML, with call-site "
                        "counts and the tests whose names reference each candidate. Read-only, but requires an "
                        "allowlisted root because it walks the tree."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "root": {"type": "string", "description": "Absolute path to the repo. Must be inside an "
                                                          "allowlisted root."},
                "as_yaml": {"type": "boolean",
                            "description": "Return registry YAML instead of the raw structure. Default true."},
            },
            "required": ["root"],
        },
    },
    {
        "name": "check_claim_labels",
        "title": "Check a report's claims ledger",
        "description": (
            "Check the claims ledger in a prose report. Each class owes its own evidence: OBSERVED owes a "
            "command, DERIVED owes a formula AND an assumption, ASSERTED owes why_unmeasured, REFUTED owes "
            "refuted_by. Also flags bare ambiguous quantities (n_eff, breadth, ir, power, sharpe, drawdown, "
            "correlation, coverage) that mean different things under different assumptions. Takes report TEXT, "
            "not a path -- this tool never touches the filesystem and needs no allowlisted root."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The report's full markdown text."},
                "source": {"type": "string",
                           "description": "Label echoed into each problem, e.g. a filename. Never opened."},
                "required": {"type": "boolean",
                             "description": "Treat a MISSING ledger as a problem. Default false."},
            },
            "required": ["text"],
        },
    },
]


def _tool_prove(args: dict) -> str:
    from . import prove as prove_mod
    root = resolve_root(args.get("root", ""))
    rel = str(args.get("registry") or "config/control_registry.yml")
    registry = (root / rel).resolve(strict=False)
    if root != registry and root not in registry.parents:
        raise Refused("refused: `registry` must resolve inside `root`")
    if not registry.exists():
        raise Refused(f"refused: registry not found at {registry.as_posix()}")

    timeout = args.get("timeout", DEFAULT_PROVE_TIMEOUT)
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not (1 <= timeout <= MAX_PROVE_TIMEOUT):
        raise Refused(f"refused: `timeout` must be an integer in 1..{MAX_PROVE_TIMEOUT}")

    name = args.get("name")
    if name is not None and not isinstance(name, str):
        raise Refused("refused: `name` must be a string")

    doc = prove_mod.load_registry(registry)
    selected = prove_mod.select(doc, name)
    if not selected:
        raise Refused(f"refused: no control matches name={name!r} in {registry.as_posix()}")

    results = [prove_mod.prove_control(root, c, timeout) for c in selected]
    verdicts = {}
    for r in results:
        v = str(r.get("verdict", "UNKNOWN"))
        verdicts[v] = verdicts.get(v, 0) + 1
    return json.dumps({"registry": registry.as_posix(), "n_controls": len(results),
                       "verdicts": verdicts, "results": results}, indent=2, sort_keys=True, default=str)


def _tool_discover(args: dict) -> str:
    from . import discover as discover_mod
    root = resolve_root(args.get("root", ""))
    as_yaml = args.get("as_yaml", True)
    if not isinstance(as_yaml, bool):
        raise Refused("refused: `as_yaml` must be a boolean")
    data = discover_mod.build(root)
    return discover_mod.to_registry_yaml(data) if as_yaml else json.dumps(data, indent=2, sort_keys=True,
                                                                          default=str)


def _tool_check_claim_labels(args: dict) -> str:
    from . import claim_labels
    text = args.get("text")
    if not isinstance(text, str):
        raise Refused("refused: `text` is required and must be a string")
    source = args.get("source", "<mcp>")
    if not isinstance(source, str):
        raise Refused("refused: `source` must be a string")
    required = args.get("required", False)
    if not isinstance(required, bool):
        raise Refused("refused: `required` must be a boolean")
    problems = claim_labels.check_text(text, source=source, required=required)
    return json.dumps({"source": source, "n_problems": len(problems),
                       "verdict": "CLEAN" if not problems else "PROBLEMS",
                       "problems": problems}, indent=2, sort_keys=True)


DISPATCH = {"prove": _tool_prove, "discover": _tool_discover,
            "check_claim_labels": _tool_check_claim_labels}


# --------------------------------------------------------------------------------------- protocol
def handle(message: dict) -> dict | None:
    """One request in, one response out. None means 'notification, nothing to send'."""
    method = message.get("method")
    mid = message.get("id")
    params = message.get("params") or {}

    if mid is None:                       # a notification: never answered, per JSON-RPC
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, msg):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": msg}}

    if method == "initialize":
        # Echo the client's version when it sends one. See VERSION NEGOTIATION in the module docstring.
        version = params.get("protocolVersion") or SPEC_REVISION
        if not isinstance(version, str):
            version = SPEC_REVISION
        return ok({
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": _package_version()},
        })

    if method == "ping":
        return ok({})

    if method == "tools/list":
        return ok({"tools": TOOLS})

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name not in DISPATCH:
            return err(-32602, f"Unknown tool: {name}")
        if not isinstance(args, dict):
            return err(-32602, "`arguments` must be an object")
        try:
            text = DISPATCH[name](args)
            return ok({"content": [{"type": "text", "text": text}], "isError": False})
        except Refused as exc:
            # A refusal is a TOOL result, not a protocol error: the call was well-formed and the server
            # declined it. isError lets the model read the reason and correct itself.
            return ok({"content": [{"type": "text", "text": str(exc)}], "isError": True})
        except Exception as exc:                               # noqa: BLE001
            return ok({"content": [{"type": "text",
                                    "text": f"{type(exc).__name__}: {exc}\n"
                                            f"{traceback.format_exc(limit=6)}"}],
                       "isError": True})

    return err(-32601, f"Method not found: {method}")


def _package_version() -> str:
    try:
        from importlib.metadata import version
        return version("control-assurance")
    except Exception:                                          # noqa: BLE001
        return "0+unknown"


def serve(stdin=None, stdout=None) -> int:
    """Newline-delimited JSON-RPC over stdio. Returns 0 at clean EOF."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            stdout.write(json.dumps({"jsonrpc": "2.0", "id": None,
                                     "error": {"code": -32700, "message": f"Parse error: {exc}"}}) + "\n")
            stdout.flush()
            continue
        response = handle(message) if isinstance(message, dict) else err_batch()
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()
    return 0


def err_batch() -> dict:
    return {"jsonrpc": "2.0", "id": None,
            "error": {"code": -32600, "message": "Invalid Request: batches are not supported"}}


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--print-roots", action="store_true",
                    help="print the allowlisted roots and exit, without serving")
    a = ap.parse_args(argv)
    if a.print_roots:
        roots = allowed_roots()
        print(f"{ROOTS_ENV}=" + (os.pathsep.join(r.as_posix() for r in roots) if roots else "<empty>"))
        if not roots:
            print("prove and discover will REFUSE every call. check_claim_labels is unaffected.")
        return 0
    return serve()


if __name__ == "__main__":
    raise SystemExit(main())
