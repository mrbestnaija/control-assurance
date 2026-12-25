# control-assurance

**Prove that a safety control can actually fail.**

A guard that cannot go red is not a guard. This tool takes the controls you have *declared*, breaks each one on
purpose in a throwaway copy of your project, and requires the test you named to fail. If the test still passes,
the control was decoration — and you find that out from a command instead of from an incident.

```
max_position_cap          PROVED       1/1 mutations detected
admission_floor           NOT_PROVED   0/1 mutations detected
```

**That second line is the product.**

## What this measures that other tools do not

Coverage tells you a line ran. Mutation testing (`mutmut`, `cosmic-ray`) tells you your suite notices changes to
code the tool picked. Neither answers the question an auditor actually asks:

> You wrote down that this system refuses orders above the cap. What test fails if that stops being true, and
> have you ever seen it fail?

`control-assurance` binds a **declared claim** to a **named falsifier** and refuses the claim when nothing
carries it. The unit is not a line or a function — it is the sentence in your control register.

And it enforces one distinction that is the whole point: **a scan proves a thing exists; it never proves that it
works.** A registry entry matching a string, a function name or an invocation line establishes presence, nothing
more. Behaviour is established only by breaking the thing and watching a named test notice.

## Install

```bash
pip install control-assurance
```

Python 3.10+. Requires `pyyaml` and `pytest`.
[On PyPI](https://pypi.org/project/control-assurance/0.1.0/) since 2026-09-25, and verified by installing from
PyPI into a clean virtualenv rather than by assuming the upload worked.

To track the repo ahead of a release:

```bash
pip install git+https://github.com/mrbestnaija/control-assurance
```

Both paths verified on a first run from a clean environment: Ubuntu 22.04 / Python 3.10.12, and
Windows / Python 3.12.

**If `control-assurance` is not found after installing,** pip put the console script in a directory that is not
on your `PATH`. This is the normal outcome of a `--user` install, which pip chooses automatically when
site-packages is not writable — and it is easy to mistake for a failed install, because the package is in fact
installed:

```bash
python -m control_assurance.cli prove --help   # always works, no PATH needed
~/.local/bin/control-assurance prove --help    # the script pip actually wrote
export PATH="$HOME/.local/bin:$PATH"           # or put it on PATH
```

The `python -m` form is the one to use in CI and in scripts, because it does not depend on `PATH` at all.

**Hard limit, stated before you install rather than after:** your falsifiers must be runnable by pytest.
`run_test` shells `python -m pytest <falsifier>`. A project whose tests run under `unittest` alone, `go test`,
`jest` or a shell script is out of scope until a runner adapter exists. There is no adapter and no date.

## Start here if you have no control register

Most teams don't have one, and `prove` needs one. So don't write it — generate it:

```bash
control-assurance discover --root . --out controls.yml
```

One command, no configuration, no prerequisite. It reads your Python, proposes the functions that look like
enforcement points, and tells you three things immediately:

```
  19 propose a BEHAVIOUR claim (a test names them and they raise on refusal)
 106 have NO test naming them at all
 152 have ZERO call sites outside their own file -- present, possibly never reached

  0 of 198 are PROVED.
```

That last line is the number this tool exists to move, and you get it on the first run against a codebase
that had no register a minute earlier.

**These are candidates, not findings.** Detection is lexical — a function named `reject_*`, or one whose
docstring's first line speaks of refusal *and* which actually raises. A guard named `_h` with no docstring is
invisible to it; a helper called `validate_email_format` is proposed though it enforces nothing interesting.
Both errors are cheap and neither is hidden. Delete what does not matter; the ones left are your register.

**`discover` writes the mutations too, so the next command already works:**

```bash
control-assurance prove --registry controls.yml --root . --all
```

```
enforce_max_position   PROVED       1/1 mutations detected
enforce_min_lot        NOT_PROVED   0/1 mutations detected
    guard_disabled_enforce_min_lot: UNDETECTED -- the falsifier passed while the control was broken
```

Two commands, no configuration, no register beforehand, nothing hand-edited — and the second line is a real
finding: that control's test passes whether or not the control works.

It proposes a mutation by finding the `if ...:` guard that leads to a `raise` and turning it off. It only does
so when the guard is a single line and appears exactly once in the file, because `prove` refuses an ambiguous
anchor and a multi-line condition cannot be replaced without producing a syntax error. Where no such guard is
found it writes a `TODO` stub instead and says so — a mutation you must write yourself, rather than a
plausible-looking one that proves nothing.

## Try it on the shipped example

The distribution ships a two-control example — one honest falsifier, one lazy one — so you see a `PROVED` and
a `NOT_PROVED` together:

```bash
control-assurance prove --registry examples/demo/controls.yml --root examples/demo --all
```

A tool that only ever prints success teaches nothing about what it measures.

## Use it on your own project

```yaml
# controls.yml
controls:
  - name: max_position_cap
    asserts: behaviour
    falsified_by: tests/test_risk_limits.py
    mutations:
      - id: cap_removed
        file: src/risk_limits.py
        anchor: '    if size > cap:'
        replacement: '    if False:'
```

```bash
control-assurance prove --registry controls.yml --root . --all --json proof.json
```

Exit 0 when every control proved, 1 otherwise. `--json` writes a report carrying a sha256 of its own content,
suitable for attaching to an audit trail.

## Verdicts

| Verdict | Meaning |
|---|---|
| `PROVED` | every declared mutation applied and the named falsifier failed on each |
| `NOT_PROVED` | a mutation left the falsifier passing — the control did not notice being broken |
| `BASELINE_FAILS` | the falsifier was already failing; it can prove nothing |
| `NO_FALSIFIER` | the control names no test |
| `NO_MUTATIONS` | the control names no way to break it |

`HARNESS_FAILURE` appears per mutation when a mutation could not be honestly applied — the anchor matched zero
or several times, or the mutated file does not parse. It is **never** counted as a detection and never silently
skipped.

## Three refusals, each one a real defect it was built from

**A mutation that did not apply proves nothing.** An anchor must occur exactly once. A stale anchor is the most
common way a mutation suite rots, and treating it as a skip converts rot into a green light.

**A mutation must compile.** On 2026-09-21 a YAML plain scalar folded a three-line replacement into one line of
invalid Python. The falsifier failed — on a `SyntaxError`, not on the planted defect — and the tool reported
`PROVED`. That false proof reached the project's operator before anyone read what the YAML parsed to. The guard
now compiles every mutated `.py`, because a mutation must be valid code that behaves *wrongly*; code that does
not parse tests the interpreter, not your control. Two tests pin it, including one that a legitimate multi-line
mutation is still applied normally.

**Your source tree is never written to.** Mutations land in a temp copy, and a test asserts the bytes of the
mutated file are identical before and after a full run. That test exists because an in-place harness once
rewrote every line ending and then hashed the *text* rather than the bytes, reporting the restore as clean.

## Honest limits

- **Pytest only.** See above.
- **You write the mutations.** Deliberately: a generated mutation tests your code, a hand-written one tests *the
  claim you made*. Your coverage is exactly as good as your willingness to write down how each control could
  break, and that is the real work. The tool is the cheap part.
- **A proof decays.** It is a fact about one tree at one moment. Run it in CI or it means nothing next month.
- **Minutes, not seconds.** Each mutation copies the tree and runs pytest. Measured 1m35s for four controls on
  the originating project. CI-scale, not pre-commit-scale.
- **An existence claim is legitimate.** Many controls honestly assert only that something is present, and
  mutating those is theatre. The tool restricts its demand to entries declaring `asserts: behaviour`.

## Use it from an AI client (MCP)

`control_assurance.mcp_server` exposes three tools to any MCP-capable client over stdio. No extra dependency:
MCP's stdio transport is JSON-RPC 2.0 and the server speaks it directly, so the install footprint stays
`pyyaml` + `pytest`. Shapes verified against the [2025-06-18 tools spec][mcpspec].

| tool | does | needs a root? |
|---|---|---|
| `prove` | mutation-prove registered controls | **yes** |
| `discover` | scan a repo, emit candidate registrations | **yes** |
| `check_claim_labels` | check a prose report's claims ledger | no |

### `prove` runs pytest, so roots are allowlisted and the allowlist is empty by default

`prove` copies your tree, applies a mutation and runs pytest on the result. That is code execution driven by a
path. A server that accepted a free-text `root` would let any connected model run the test suite of any
directory on the machine — including one it had just written files into. So:

```bash
export CONTROL_ASSURANCE_MCP_ROOTS=/abs/path/to/repo:/abs/path/to/another
python -m control_assurance.mcp_server
```

With no allowlist, `prove` and `discover` refuse every call and say how to fix it. Fail-closed is the only
defensible default here: an operator who has not yet said which repos may be proved has not implicitly
authorised all of them. Paths are resolved *before* the comparison, so `..` and symlinks cannot escape.

`check_claim_labels` is exempt because it takes report **text**, not a path — it has no filesystem surface to
confine. Check the wiring without serving:

```bash
python -m control_assurance.mcp_server --print-roots
```

### Client config

```json
{
  "mcpServers": {
    "control-assurance": {
      "command": "python",
      "args": ["-m", "control_assurance.mcp_server"],
      "env": { "CONTROL_ASSURANCE_MCP_ROOTS": "/abs/path/to/repo" }
    }
  }
}
```

### No metering, and therefore not network-ready

There is **no API key, no usage counter and no billing hook** — a test asserts their absence via AST, so a
later edit cannot add one silently. This server is built for a **local, trusted** client. Do not expose it to
untrusted callers over a network: without metering or authentication, `prove` is an unauthenticated
code-execution endpoint, and the root allowlist limits *where* it runs, not *who* may run it.

[mcpspec]: https://modelcontextprotocol.io/specification/2025-06-18/server/tools

## The authors' own coverage

Published because a tool whose authors will not show their own number should not be trusted with yours. On the
originating project: **4 of 22** active behaviour claims are mutation-proved. The other 18 each need a falsifying
test written before they can be proved at all.

## Commercial `0.2.1` Edition & Pre-Audit Assurance Sprint

Teams needing CI/CD PR merge enforcement, auditor-ready verification dossiers, or hands-on falsifier engineering can adopt the commercial `0.2.1` release (operated by **BEJJ Enterprise**, 100% air-gapped, zero external telemetry):

- **Product & Interactive Examples:** https://control-assurance.pages.dev
- **Live Sample Dossier & SARIF Output:** https://control-assurance.pages.dev/sample-dossier/
- **Unvarnished Quant Case Study (`89/89` execution guards + verbatim `FAIL` empirical claims):** https://control-assurance.pages.dev/case-study/
- **Pre-Audit Assurance Sprint (`$4,500`, 5-day fixed scope — top 10 critical controls + CI SARIF gate + 6 months Team CI):** [Book 30-min Scope Call](https://cal.com/bestman-ezekwu-enock-gccizm/pre-audit-assurance-sprint)
- **Team CI (`$299/mo` — GitHub Actions `SARIF 2.1.0`, `init-ci`, `--dossier`, signed offline `.whl` + multi-seat `CA2` key):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_dMiPecxW5VLypabQL2V9SHXQZwdug65HJNNAs2C7IfL)
- **Core (`$99/mo` — single-seat local `--dossier`, MCP Verification Console, signed offline `CA2` key):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_TUX6LIsdgh321bp4leQw7JLIhcD7ICLaHAZmq2Ow8uV)
- **Enterprise Invoicing / Scoping Inquiries:** `csgtmalice@protonmail.ch`

## Licence

**Proprietary. All rights reserved.** Copyright 2026 Bestman Ezekwu Enock. See [`LICENSE`](LICENSE).

**Version 0.2.0 and later: no licence is granted by possession.** Obtaining a copy gives you no right to use,
run, copy, modify, host or redistribute it. Any use requires a current written licence agreement with the
author specifying scope and fees. Contact the author for licensing.

**Version 0.1.0 is different, and permanently so.** It was published under the Apache License 2.0 and that
grant is irrevocable: anyone who obtained — or later obtains — 0.1.0 holds Apache 2.0 rights in *that version*
for ever, including commercial use and redistribution. The text as it applied to 0.1.0 is kept as
[`LICENSE-APACHE-2.0`](LICENSE-APACHE-2.0) so that version's provenance is not misstated. Nothing in the
current licence revokes or narrows it.

See [`LICENSING.md`](LICENSING.md) for why this changed, what the change does and does not buy, and the
alternatives that were considered and rejected.
