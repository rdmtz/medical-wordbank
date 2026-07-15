"""Regenerate data/curated/common_english.txt (the ordinary-English token list).

    python3 -m venv .venv && .venv/bin/pip install wordfreq
    .venv/bin/python pipeline/gen_common_english.py

The product is SPECIALTY vocabulary. Words a speech recognizer already knows
("heart", "pain", "cancer", "milk", "shock") add nothing to a custom dictionary
and can actively hurt recognition by biasing the language model. So any term
whose every token is ordinary English gets dropped.

"Ordinary English" is decided by **frequency**, not dictionary membership —
frequency is the better proxy for "the recognizer already knows this word."
wordfreq's Zipf scale separates them cleanly:

    single 5.41   heart 5.31   pain 5.03   cancer 4.93   milk 4.66   <- drop
    pheochromocytoma 1.82   metoprolol 1.84   epistaxis 1.60         <- keep

wordfreq is a one-time generation dependency only: the committed token list is
the artifact, so the pipeline itself stays stdlib-only and reproducible.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "output" / "master" / "medical-wordbank-master.csv"
OUT = ROOT / "data" / "curated" / "common_english.txt"

# Tuning knob. 3.5 removes clearly-common words (pneumonia 3.74, artery 3.65,
# brace 3.72) while keeping the moderately-technical ones (cholera 3.29,
# meningitis 3.20, carcinoma 3.15). Lower it to ~3.0 for a stricter,
# "specialty-only" list; raise it to be more permissive.
THRESHOLD = 3.5


def main() -> None:
    try:
        from wordfreq import zipf_frequency
    except ImportError:
        sys.exit("wordfreq not installed. See this file's docstring.")

    tokens: set[str] = set()
    for r in csv.DictReader(open(MASTER, encoding="utf-8")):
        for t in re.split(r"[^A-Za-z]+", r["term"]):
            if t:
                tokens.add(t.lower())

    common = sorted(t for t in tokens if zipf_frequency(t, "en") >= THRESHOLD)
    header = (
        f"# Common-English tokens (wordfreq Zipf >= {THRESHOLD}) that occur in the wordbank.\n"
        f"# A term whose every token is listed here is ordinary English the recognizer\n"
        f"# already knows -> dropped, since the product is SPECIALTY vocabulary.\n"
        f"# Regenerate: .venv/bin/python pipeline/gen_common_english.py\n"
        f"# tokens scanned: {len(tokens)} | common: {len(common)}\n"
    )
    OUT.write_text(header + "\n".join(common) + "\n", encoding="utf-8")
    print(f"scanned {len(tokens)} tokens -> {len(common)} common written to {OUT}")


if __name__ == "__main__":
    main()
