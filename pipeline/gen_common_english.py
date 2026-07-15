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


import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline"))

OUT = ROOT / "data" / "curated" / "common_english.txt"

# Tuning knob. 3.5 removes clearly-common words (pneumonia 3.74, artery 3.65,
# brace 3.72) while keeping the moderately-technical ones (cholera 3.29,
# meningitis 3.20, carcinoma 3.15). Lower it to ~3.0 for a stricter,
# "specialty-only" list; raise it to be more permissive.
THRESHOLD = 3.0


def _raw_tokens() -> set[str]:
    """Every token the PARSERS produce, before any filtering.

    Critically this scans raw parser output, not the built master. Scanning the
    master would be self-defeating: a word already dropped ("fear") no longer
    appears there, so it would fall out of this list and sneak straight back in
    on the next rebuild. Ask the sources, not the survivors.
    """
    import importlib

    from build_master import SOURCES

    tokens: set[str] = set()
    for module_name, func_name, arg in SOURCES:
        if not Path(arg).exists():
            print(f"  skip {module_name}: missing {arg}")
            continue
        mod = importlib.import_module(module_name)
        for rec in getattr(mod, func_name)(arg):
            for t in re.split(r"[^A-Za-z]+", rec.term):
                if t:
                    tokens.add(t.lower())
    return tokens


def main() -> None:
    try:
        from wordfreq import zipf_frequency
    except ImportError:
        sys.exit("wordfreq not installed. See this file's docstring.")

    tokens = _raw_tokens()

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
