"""The claim layer's gate: a prose report's claims ledger, checked the way check_control_wiring checks code.

A control registry proves that a CONTROL exists and behaves. This proves that a CLAIM carries the evidence its
own class requires. The two are the same discipline applied to code and to prose.

Four classes, and each one owes something different:

    OBSERVED  -- owes `command`.        You must say what was RUN.
    DERIVED   -- owes `formula` and `assumption`. A derived number without its assumption is how a 2x error
                 ships: `N_eff` meant equicorrelation and was read as effective breadth.
    ASSERTED  -- owes `why_unmeasured`. An unmeasured claim must say why it is unmeasured, not go quiet.
    REFUTED   -- owes `refuted_by`.     Refuted claims are KEPT, with what refuted them.

Plus an ambiguity register: quantities that mean different things under different assumptions must carry a
qualifier, because shipping one under its bare name hides the assumption inside the name. That register grows
as ambiguities are found and never shrinks.

PORTED 2026-10-06 from the private scripts/check_claim_labels.py so it can be exposed over MCP. The port is
faithful to the checking logic and adds ONE thing: `check_text`, a path-free entry point. The original takes a
Path and reads it; an MCP client already holds the text, and a tool that reads arbitrary files is a filesystem
surface this one does not need. `check_report` is kept as a thin wrapper so CLI behaviour is unchanged.
"""

from __future__ import annotations

import re
from pathlib import Path

VALID_CLASSES = {"OBSERVED", "DERIVED", "ASSERTED", "REFUTED"}

REQUIRED_FIELDS = {
    "OBSERVED": ("command",),
    "DERIVED": ("formula", "assumption"),
    "ASSERTED": ("why_unmeasured",),
    "REFUTED": ("refuted_by",),
}

# Quantities that mean DIFFERENT THINGS under different assumptions. Shipping one under its bare name hides the
# assumption inside the name, which is how a 2x error reached a report and survived to a commit. Each must carry
# a qualifier; the list grows as ambiguities are found, never shrinks.
AMBIGUOUS = {
    "n_eff": "equicorrelation | participation_ratio | residual",
    "effective_n": "equicorrelation | participation_ratio | residual",
    "breadth": "raw | residual | per_year",
    "ir": "annualised | per_period | required | attained",
    "power": "target | attained | analytical | simulated",
    "correlation": "pairwise_mean | pairwise_median | residual | rule_stream | leg",
    "sharpe": "annualised | per_trade | observed_rate",
    "drawdown": "max | conditional | of_12m_returns",
    "coverage": "registered | active | behaviour_claims",
}

LEDGER = re.compile(r"```ya?ml\s*\n(claims:.*?)\n```", re.S)


def parse_ledger(text: str):
    """The `claims:` list from the first fenced yaml block, or None when the report has no ledger."""
    m = LEDGER.search(text)
    if not m:
        return None
    import yaml
    doc = yaml.safe_load(m.group(1))
    return (doc or {}).get("claims")


def ambiguous_hits(entry: dict) -> list[str]:
    """Bare ambiguous names anywhere in the claim's own text or evidence pointer."""
    blob = " ".join(str(entry.get(k, "")) for k in ("text", "evidence", "formula")).lower()
    out = []
    for name, qualifiers in AMBIGUOUS.items():
        for mm in re.finditer(rf"(?<![\w]){re.escape(name)}(?![\w])", blob):
            tail = blob[mm.end():mm.end() + 40]
            if not re.match(r"[ _-]*(?:" + "|".join(q.strip().replace(" ", "") for q in qualifiers.split("|"))
                            + ")", tail):
                out.append(f"bare ambiguous quantity {name!r} -- qualify it ({qualifiers})")
            break
    return out


def check_text(text: str, source: str = "<string>", required: bool = False) -> list[dict]:
    """Problems with the claims ledger in `text`. Empty list means the ledger is well-formed.

    `source` is a label only -- it is echoed into each problem so a caller can say WHICH report, and is never
    opened, resolved or touched as a path. That is deliberate: this function has no filesystem surface.

    `required` is the --require semantics: a report with NO ledger is a problem only when it was promised one.
    """
    problems: list[dict] = []
    claims = parse_ledger(text)
    if claims is None:
        if required:
            problems.append({"report": source, "claim": "-",
                             "problem": "no claims ledger, and this path is on the --require list. Add a "
                                        "```yaml block with a top-level `claims:` key"})
        return problems
    if not isinstance(claims, list) or not claims:
        problems.append({"report": source, "claim": "-", "problem": "`claims` is empty or not a list"})
        return problems
    for i, entry in enumerate(claims):
        cid = (entry or {}).get("id", f"#{i}") if isinstance(entry, dict) else f"#{i}"
        if not isinstance(entry, dict):
            problems.append({"report": source, "claim": cid, "problem": "claim is not a mapping"})
            continue
        if not entry.get("text"):
            problems.append({"report": source, "claim": cid, "problem": "missing `text`"})
        klass = entry.get("class")
        if klass not in VALID_CLASSES:
            problems.append({"report": source, "claim": cid,
                             "problem": f"class {klass!r} not in {sorted(VALID_CLASSES)}"})
            continue
        for field in REQUIRED_FIELDS[klass]:
            if not entry.get(field):
                problems.append({"report": source, "claim": cid,
                                 "problem": f"class {klass} requires `{field}`. "
                                            + ("A DERIVED number without its assumption is how a 2x error "
                                               "shipped: `N_eff` meant equicorrelation and was read as "
                                               "effective breadth." if field == "assumption" else
                                               "An OBSERVED claim must say what was RUN."
                                               if field == "command" else "")})
        for hit in ambiguous_hits(entry):
            problems.append({"report": source, "claim": cid, "problem": hit})
    return problems


def check_report(path: Path, required: bool = False) -> list[dict]:
    """File-reading wrapper over check_text, so CLI behaviour matches the original script."""
    p = Path(path)
    return check_text(p.read_text(encoding="utf-8", errors="replace"), source=p.as_posix(), required=required)
