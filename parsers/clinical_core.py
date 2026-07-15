"""Curated source: high-yield clinical vocabulary a medical student meets.

This exists because of a coverage audit. The automated sources have a
structural blind spot: MeSH is *concept-level*, so the single words a student
actually says on rounds — borborygmi, tenesmus, egophony, odynophagia — are
simply not descriptors. And MeSH tree D (chemicals) is excluded from this
pipeline to keep obscure chemicals out of the medications packs, which silently
took every lab analyte with it (troponin, creatinine, bilirubin, procalcitonin).

So this list is generated from 14 clinical lenses (wards, OR, peds, OB/GYN,
psych, neuro exam, EM, exam signs, Step-1 pathology, micro, pharm, labs,
anatomy, and the minor rotations), diffed against the corpus to keep only what
was genuinely missing, then adversarially verified term-by-term before landing
here. Every term still passes the ordinary-English filter on ingest like any
other source — nothing here is exempt.

Edit data/curated/clinical_core.json by hand freely; it is the source of truth.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from parsers.specialty import specialty_for_subcategory  # noqa: E402

SOURCE = "Curated clinical core"


def parse(path: str | Path) -> list[CanonicalRecord]:
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    out: list[CanonicalRecord] = []
    for it in items:
        term = (it.get("term") or "").strip()
        category = (it.get("category") or "").strip()
        if not term or not category:
            continue
        is_abbr = category == "abbreviations"
        out.append(CanonicalRecord(
            term=term,
            category=category,
            subcategory=it.get("lens", ""),
            specialty=specialty_for_subcategory(it.get("lens", "")),
            # High: these were selected precisely because a student meets them
            # and dictation fumbles them — the product's whole reason to exist.
            priority=92,
            term_type="abbreviation" if is_abbr else "",
            is_abbreviation=is_abbr,
            definition=it.get("definition", ""),
            source=SOURCE,
            source_version="v1",
            license="CC-BY-4.0 (compiled)",
            created_at="v1",
        ))
    return out


if __name__ == "__main__":
    default = ROOT / "data" / "curated" / "clinical_core.json"
    recs = parse(sys.argv[1] if len(sys.argv) > 1 else default)
    from collections import Counter
    c = Counter(r.category for r in recs)
    print(f"clinical core: {len(recs)} terms")
    for k, v in c.most_common():
        print(f"  {k:14} {v}")
