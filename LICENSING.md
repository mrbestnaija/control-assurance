# Licensing decision record — drafted 2026-10-06, NOT applied

Operator instruction, verbatim 2026-10-06: *"change the apache to license that allow payment for customers"*.

**Nothing has been changed.** `LICENSE` is still Apache 2.0 and `pyproject.toml` still declares
`license = "Apache-2.0"`. Three findings have to land with you first, because one of them means the
instruction's premise is not what you probably think it is, and another means the change buys less than it
appears to.

---

## Finding 1 — Apache 2.0 **already** allows you to charge customers

There is no payment restriction anywhere in Apache 2.0. Under it you may already:

- sell the software,
- sell hosted access to it (a paid MCP endpoint, metered per call),
- sell support, integration or private builds,
- charge whatever you like, to whomever you like.

So "a licence that allows payment" is not the change you need — you have it. The README's own licence section
already says so: *"You may use, modify and redistribute this, including commercially"*.

**What Apache 2.0 does not give you is EXCLUSIVITY.** Anyone may take the code and offer the identical service
without paying you. That is the real exposure, and it is the one that matches what you actually said you were
protecting against: *"theft of proprietary novelty and utility without valuable returns to the original
owner"*.

So the question to decide is not "can I charge?" but **"what do I want to stop someone else doing?"**

## Finding 2 — version 0.1.0 cannot be un-Apache'd. Ever.

`control-assurance` 0.1.0 is already published to PyPI and GitHub under Apache 2.0. That grant is
**irrevocable** for anyone who has obtained, or later obtains, that version. You are the copyright holder, so
you may license **future** versions however you choose — but 0.1.0 remains Apache 2.0 permanently, and anyone
may fork from it.

Practical consequence: relicensing protects **what you build from here**, not what is already out. Yanking
0.1.0 from PyPI would not help — yanking discourages installs, it does not revoke a licence grant.

This is not a reason to skip relicensing. It is a reason not to expect it to close the door behind you.

## Finding 3 — the right licence depends on what the product is

**If the product is the hosted service** (your words: *"paid tool-call is the commercial primitive"*), then the
licence is nearly irrelevant. Customers pay for access to *your* endpoint. Apache 2.0 does not stop you, costs
you nothing, and keeps adoption and goodwill — which for a tool that has to be *trusted* is not a small asset.

**If you fear a competitor self-hosting it** and taking the market without paying you, Apache 2.0 cannot stop
that and a source-available licence can.

---

## Recommendation: BUSL-1.1 for 0.2.0 onward

Given your stated priority — recoup the research spend, prevent resale without returns — the licence that most
directly implements *"commercial use requires paying me"* is the **Business Source License 1.1**.

How it works: source-available; free for non-production use; **production/commercial use requires a licence
from you**; and it auto-converts to a named open licence after a Change Date you set (conventionally 4 years).
That conversion is what distinguishes it from plain proprietary — it is the model HashiCorp, MariaDB,
CockroachDB and Sentry have used.

### The SPDX trap, and it is a dangerous one

```
BUSL-1.1   = Business Source License 1.1   <-- what you want
BSL-1.0    = Boost Software License 1.0    <-- PERMISSIVE. Not this.
```

Writing `BSL-1.0` would publish the package under a **permissive** licence — the opposite of the intent, and it
would look plausible in review. Verified 2026-10-06 against `spdx.org/licenses/BUSL-1.1.html`, which also
states plainly: *the Business Source License is not an Open Source license.*

### What that costs you

- **Not OSI-approved.** Some corporate buyers have procurement rules that exclude non-OSI licences outright.
- **Reduced adoption.** Fewer casual users, fewer contributors, less word of mouth.
- **PyPI is fine with it** — no obstacle there.

That trade is probably right for you. It is still a trade, and it is yours to make, not mine.

### Parameters to fill (these values are ours to choose, so they are decided here)

```
Licensor:             Bestman Ezekwu Enock
Licensed Work:        control-assurance 0.2.0 and later
Additional Use Grant: Non-production use. Use by a single individual or an organisation of fewer
                      than N people in production. (Pick N, or delete this line for none.)
Change Date:          2030-10-06          (four years from today)
Change License:       Apache License, Version 2.0
```

`Change License` must be GPL-2.0-compatible under BUSL's own covenants; Apache 2.0 satisfies that and keeps
continuity with 0.1.0.

---

## Why I did not write the LICENSE file

The BUSL-1.1 body is a **copyrighted legal document**. I will not paraphrase or reconstruct it from memory: a
paraphrased licence can be unenforceable, or can accidentally grant more than intended, and either failure is
invisible until it matters. I also could not retrieve it verbatim — both `spdx.org` and `mariadb.com/bsl11`
were fetched and neither returned a reproducible parameterised body.

So the one step left is yours, and it is mechanical:

1. Copy the canonical BUSL-1.1 text from <https://mariadb.com/bsl11/>.
2. Fill the Parameters block with the values above.
3. Save as `LICENSE`; move the current Apache text to `LICENSE-APACHE-2.0` and keep it — 0.1.0 is genuinely
   under it and deleting it would misstate that version's provenance.

Then tell me, and I will make the two wiring changes in one commit:

```toml
version = "0.2.0"            # was 0.1.0
license = "BUSL-1.1"         # was "Apache-2.0"
license-files = ["LICENSE", "LICENSE-APACHE-2.0"]
```

…plus the README licence section rewritten, and a build run to confirm the PEP 639 metadata validates. That
last check matters: an Apache classifier beside an SPDX expression already broke this package's build once on
2026-09-25, and the SPDX expression and `License ::` classifier are mutually exclusive under PEP 639.

**I deliberately did not change `pyproject.toml` ahead of the LICENSE file.** Declaring `BUSL-1.1` in metadata
while the file on disk still says Apache 2.0 would be worse than either state on its own — the package would
ship a licence claim it contradicts.

---

## Status

| | |
|---|---|
| `LICENSE` | **unchanged** — Apache 2.0 |
| `pyproject.toml` `license` | **unchanged** — `Apache-2.0` |
| Published 0.1.0 | Apache 2.0, **irrevocably** |
| Decision | **awaiting operator** on Finding 3, then the canonical text |
| Published to PyPI/GitHub | **no** — nothing in this change-set has been published |
