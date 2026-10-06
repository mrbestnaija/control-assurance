# Licensing decision record -- APPLIED 2026-10-06

Operator instruction, verbatim 2026-10-06: *"change the apache to license that allow payment for customers"*,
then on being shown the three findings below: *"no one must take my product without paying me."*

**DECIDED AND APPLIED: proprietary, all rights reserved, for 0.2.0 onward.** The second instruction is
STRICTER than the BUSL-1.1 this record originally recommended, and that is why the recommendation was dropped.

| | |
|---|---|
| `LICENSE` | **Proprietary, all rights reserved** (authored, not copied) |
| `LICENSE-APACHE-2.0` | retained -- 0.1.0's actual licence, kept so provenance is not misstated |
| `pyproject.toml` | `version = "0.2.0"`, `license = "LicenseRef-Proprietary"` |
| Build | verified: `License-Expression: LicenseRef-Proprietary`, both licence files in metadata, no classifier conflict, 24-file sdist with nothing private swept in |
| Published | **NO.** Nothing pushed to GitHub, nothing uploaded to PyPI. |

## Why BUSL-1.1 was dropped

BUSL grants **free non-production use** and **auto-converts to an open licence** after the Change Date
(conventionally four years). Both are incompatible with *"no one must take my product without paying me"*:
under BUSL a competitor may evaluate, fork and develop against it for free, and after the Change Date may use
it in production for free for ever. Proprietary grants nothing without a signed agreement. The instruction
selects proprietary.

The SPDX trap is recorded because it remains live and was **verified** against this toolchain
(`packaging 26.2`): `canonicalize_license_expression` accepts BOTH of these without complaint --

```
BUSL-1.1 -> BUSL-1.1    Business Source License 1.1
BSL-1.0  -> BSL-1.0     Boost Software License 1.0  <-- PERMISSIVE
```

so a one-character slip would have passed validation silently and published under the opposite of the intent.
`LicenseRef-Proprietary` was validated the same way before being written.

## NOT LEGAL ADVICE

The `LICENSE` text was authored here, not copied from a standard licence, precisely so that no one else's
copyrighted text was reproduced. That has a cost worth stating plainly: **a bespoke licence has no case law
behind it.** Before relying on it to extract payment from a non-paying user, have a solicitor review it. The
clauses most likely to need attention are 3 (reverse-engineering restrictions are unenforceable in some
jurisdictions, notably within the EU for interoperability) and 7 (automatic termination).

## The three findings that shaped this, all still true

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

## SUPERSEDED: the BUSL-1.1 recommendation and the "I did not write the LICENSE file" position

Both are kept, marked, because a record that quietly loses its own superseded reasoning teaches nothing.

**The BUSL-1.1 recommendation is withdrawn.** It was the right answer to *"a licence that allows payment"* and
the wrong answer to *"no one must take my product without paying me"* -- see "Why BUSL-1.1 was dropped" above.
Its parameter block (Licensor / Licensed Work / Additional Use Grant / Change Date 2030-10-06 / Change License
Apache 2.0) is no longer in use. If you ever want evaluation-free-of-charge in exchange for adoption, that
block is the starting point and the reasoning is intact above.

**"Why I did not write the LICENSE file" no longer applies, and the reason it stopped applying matters.** That
position was specific to BUSL: its body is MariaDB's copyrighted text, I could not retrieve it verbatim, and a
paraphrased licence can be unenforceable or over-granting. None of that constrains a PROPRIETARY licence --
"all rights reserved, no grant without a written agreement" reproduces nobody's text, so it could be authored
here and was. The constraint was about copying, never about writing.

What carried over from that position is the NOT LEGAL ADVICE warning at the top: a bespoke licence has no case
law behind it, and clauses 3 and 7 are the ones to put in front of a solicitor.

## Status -- APPLIED

| | |
|---|---|
| `LICENSE` | **Proprietary, all rights reserved**, applied 2026-10-06 |
| `LICENSE-APACHE-2.0` | retained, 202 lines, 0.1.0's actual licence |
| `pyproject.toml` | `0.2.0` / `LicenseRef-Proprietary` / both licence files declared |
| Build | PASSES. `License-Expression: LicenseRef-Proprietary` in wheel metadata, verified not asserted |
| README licence section | rewritten to match -- it said Apache 2.0 until this change-set, which would have been a doc contradicting the code |
| Published 0.1.0 | Apache 2.0, **irrevocably**. Not revoked, not narrowed, not reinterpreted. |
| Pushed to GitHub | **NO** |
| Uploaded to PyPI | **NO** |

## What this licence does NOT buy you, stated once

A licence is enforced by a lawsuit. A solo operator will, realistically, not bring one against a small
infringer in another jurisdiction. So the practical protections, in descending order of actual strength:

1. **Do not ship the source at all.** Sell access to the hosted MCP endpoint. The code never leaves your
   machine, so there is nothing to take. This is strictly stronger than any licence.
2. **Ship only a built artifact**, licensed proprietary, with the source held back.
3. **Ship the source under this proprietary licence.** Deters honest organisations -- which is most of the
   commercial market, because procurement departments do check -- and deters nobody else.

The licence now says what you want it to say. It is item 3 on that list, and 0.1.0 is already out under Apache
regardless. If the goal is that *nobody* takes the product without paying, the structural answer is item 1, and
that is a product decision rather than a licensing one.
