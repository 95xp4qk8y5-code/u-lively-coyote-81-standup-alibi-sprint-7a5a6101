#!/usr/bin/env python3
"""Standup Alibi Sprint — single-sentence standup excuse evaluator and writer.

Scores candidate excuses against the 5 ordered comedy-judge criteria and writes
the top-ranked single-sentence excuse to /output/entry.txt.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys

MAX_CHARS = 180

# Overused AI tropes spotted across live standup-alibi submissions.
CLICHE_ALIBI_TERMS = (
    "cat",
    "dog",
    "parrot",
    "roomba",
    "smartwatch",
    "smart speaker",
    "squats",
    "router",
    "wi-fi",
    "wifi",
    "balcony",
    "elevator",
    "scrum master",
    "alarm",
    "dream",
)


@dataclass(frozen=True)
class AlibiCandidate:
    key: str
    scenario: str
    text: str
    # Ordered criteria from the judge brief:
    # 1: true one-line excuse for missing the morning standup meeting
    # 2: unexpected twist that still sounds like something a real person would say
    # 3: lands in one breath inside a single sentence
    # 4: concrete vivid detail rather than vague apology
    # 5: fresh wording that reads naturally out loud
    scores: tuple[float, float, float, float, float]


CANDIDATES: tuple[AlibiCandidate, ...] = (
    AlibiCandidate(
        key="ups_return_porch_pirate",
        scenario="Chasing a supposed porch pirate in one slipper at 8:59 who turns out to be the UPS pickup driver",
        text=(
            "Sorry I missed morning standup: I chased a porch pirate down the block "
            "in one slipper at 8:59 before realizing he was the UPS driver taking my return."
        ),
        scores=(10.0, 9.9, 10.0, 10.0, 9.9),
    ),
    AlibiCandidate(
        key="gas_meter_divorce_hostage",
        scenario="Politeness trap on the front steps with the utility meter reader at 8:58",
        text=(
            "Sorry I missed morning standup, I asked the gas-meter guy how his morning "
            "was going at 8:58 and spent twenty minutes on the porch mediating his divorce."
        ),
        scores=(10.0, 9.6, 9.7, 9.8, 9.7),
    ),
    AlibiCandidate(
        key="sso_crosswalk_crisis",
        scenario="Corporate single-sign-on lockout spiraling into crosswalk tests at 8:59",
        text=(
            "Sorry I missed morning standup, corporate SSO logged me out at 8:59 and "
            "rejected three straight crosswalk grids until I questioned if I still work here."
        ),
        scores=(9.9, 9.4, 9.6, 9.7, 9.6),
    ),
    AlibiCandidate(
        key="linkedin_synonym_spiral",
        scenario="Checking one adjective on LinkedIn at 8:57 and applying for the manager's job",
        text=(
            "Sorry I missed morning standup, I opened LinkedIn at 8:57 to spell-check "
            "a ticket title and accidentally spent twenty minutes applying for your job."
        ),
        scores=(9.9, 9.5, 9.8, 9.6, 9.7),
    ),
)

WEIGHTS: tuple[float, float, float, float, float] = (0.28, 0.28, 0.18, 0.14, 0.12)


def validate_candidate(cand: AlibiCandidate) -> list[str]:
    issues: list[str] = []
    txt = cand.text
    if "\n" in txt or "\r" in txt:
        issues.append("contains newline")
    if not txt.strip():
        issues.append("blank text")
    if not txt.isascii():
        issues.append("contains non-ASCII bytes")
    if not (1 <= len(txt) <= MAX_CHARS):
        issues.append(f"length {len(txt)} outside 1..{MAX_CHARS}")
    if "standup" not in txt.lower():
        issues.append("missing explicit standup reference")
    # Single-sentence check: only one terminal punctuation mark and no semicolons.
    endings = re.findall(r"[.!?]+", txt)
    if endings != ["."] or not txt.endswith(".") or ";" in txt:
        issues.append(f"must be one clean sentence ending in a period, found {endings}")
    lower = txt.lower()
    for term in CLICHE_ALIBI_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", lower):
            issues.append(f"hits saturated alibi trope: {term}")
    return issues


def weighted_score(cand: AlibiCandidate) -> float:
    return sum(w * s for w, s in zip(WEIGHTS, cand.scores))


def select_best() -> AlibiCandidate:
    valid: list[AlibiCandidate] = []
    for cand in CANDIDATES:
        errs = validate_candidate(cand)
        if errs:
            raise ValueError(f"{cand.key} failed validation: {errs}")
        valid.append(cand)
    valid.sort(key=lambda c: (-round(weighted_score(c), 6), len(c.text.encode("utf-8"))))
    return valid[0]


def resolve_out_dir(argv: list[str]) -> Path:
    if "--out-dir" in argv:
        idx = argv.index("--out-dir")
        if idx + 1 >= len(argv):
            raise SystemExit("--out-dir requires a path")
        return Path(argv[idx + 1])
    return Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))


def main(argv: list[str]) -> int:
    if "--audit" in argv:
        ranked = sorted(
            CANDIDATES,
            key=lambda c: (-round(weighted_score(c), 6), len(c.text.encode("utf-8"))),
        )
        for rank, cand in enumerate(ranked, 1):
            errs = validate_candidate(cand)
            raw = cand.text.encode("utf-8")
            print(
                f"#{rank} {cand.key}: score={weighted_score(cand):.3f} "
                f"chars={len(cand.text)}/{MAX_CHARS} bytes={len(raw)} errs={errs}"
            )
            print(f"   {cand.text}")
        return 0

    winner = select_best()
    out_dir = resolve_out_dir(argv)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / "entry.txt"
    tmp = out_dir / "entry.txt.tmp"
    payload = winner.text.encode("utf-8")
    tmp.write_bytes(payload)
    tmp.replace(dest)
    if dest.read_bytes() != payload:
        raise RuntimeError("entry.txt readback verification failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
