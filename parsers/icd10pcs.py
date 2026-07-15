"""Parser: ICD-10-PCS code titles -> procedure / anatomy / device vocabulary.

`icd10pcs_codes_2026.txt` is `CODE<space>Long Title`. Titles are machine-built
from a fixed PCS vocabulary ("Bypass Cerebral Ventricle to Nasopharynx with
Autologous Tissue Substitute, Open Approach") and repeat the same ~few-thousand
phrases across 79k codes -- so extraction + aggressive dedupe is essential.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from parsers.extraction import extract_terms  # noqa: E402

SOURCE = "ICD-10-PCS"
CATEGORY = "procedures"


def parse(codes_path: str | Path) -> list[CanonicalRecord]:
    codes_path = Path(codes_path)
    seen: set[str] = set()
    records: list[CanonicalRecord] = []
    with open(codes_path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.split(None, 1)
            if len(parts) < 2:
                continue
            title = parts[1].strip()
            for term in extract_terms(title, max_tokens=3, drop_laterality=True):
                key = " ".join(term.lower().split())
                if key in seen:
                    continue
                seen.add(key)
                records.append(CanonicalRecord(
                    term=term,
                    category=CATEGORY,
                    source=SOURCE,
                    source_version="FY2026",
                    license="Public Domain (US Gov)",
                    created_at="FY2026",
                ))
    return records


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[1] / "data" / "raw" / "icd10pcs_codes_2026.txt"
    recs = parse(sys.argv[1] if len(sys.argv) > 1 else default)
    print(f"ICD-10-PCS: {len(recs)} unique procedure/anatomy terms")
    for r in recs[:20]:
        print("  ", r.term)
