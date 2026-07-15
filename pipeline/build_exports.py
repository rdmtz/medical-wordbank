"""Build the "one big file" exports + the everything ZIP.

    python3 pipeline/build_exports.py

These are the downloads for builders and the curious — NOT for importing into
Wispr (they're far over the 1,000-row cap; the page says so explicitly):

    output/master/wordbank-complete.txt   one term per line
    output/master/wordbank-complete.json  full records (term, category, specialty, definition)
    output/master/wordbank-all-packs.zip  every Wispr pack, zipped
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from medical_wordbank.schema import read_master_csv  # noqa: E402

MASTER = ROOT / "output" / "master" / "medical-wordbank-master.csv"
OUT = ROOT / "output" / "master"
PACKS = ROOT / "output" / "wispr-packs"

_ATTRIBUTION = (
    "Dr. M's Super Duper Medical Wordbank — https://staghorn.ai — CC BY 4.0. "
    "Compiled from public-domain US government terminologies (NLM MeSH, CDC, CMS, FDA). "
    "Not endorsed by those agencies. Not medical advice."
)


def build() -> None:
    rows = read_master_csv(MASTER)

    # --- plain text: one term per line -------------------------------------
    txt = OUT / "wordbank-complete.txt"
    txt.write_text("\n".join(r["term"] for r in rows) + "\n", encoding="utf-8")

    # --- json: full records -------------------------------------------------
    records = [{
        "term": r["term"],
        "category": r["category"],
        "specialty": [s for s in (r.get("specialty") or "").split("|") if s],
        "term_type": r.get("term_type", ""),
        "definition": r.get("definition", ""),
        "source": r.get("source", ""),
        "priority": int(r.get("priority") or 50),
    } for r in rows]
    js = OUT / "wordbank-complete.json"
    js.write_text(json.dumps({
        "name": "Dr. M's Super Duper Medical Wordbank",
        "license": "CC-BY-4.0",
        "attribution": _ATTRIBUTION,
        "count": len(records),
        "terms": records,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- zip of every pack --------------------------------------------------
    zp = OUT / "wordbank-all-packs.zip"
    packs = sorted(p for p in PACKS.rglob("*.csv"))
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for p in packs:
            z.write(p, arcname=str(p.relative_to(PACKS)))
        z.writestr("LICENSE.txt", _ATTRIBUTION + "\n\nFull license: https://creativecommons.org/licenses/by/4.0/\n")

    for f in (txt, js, zp):
        print(f"  {f.name:30} {f.stat().st_size // 1024:6} KB")
    print(f"  ({len(rows)} terms; zip holds {len(packs)} pack files)")


if __name__ == "__main__":
    build()
