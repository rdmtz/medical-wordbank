"""Parser: ICD-10-CM code descriptions -> disease/diagnosis vocabulary.

`icd10cm-codes-2026.txt` is `CODE<whitespace>Long description`. The code is
dropped; the description is a long diagnostic sentence that MUST be tokenized
(never imported whole) via the shared extraction stage.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from parsers.extraction import extract_terms  # noqa: E402
from parsers.specialty import specialty_for_icd  # noqa: E402

SOURCE = "ICD-10-CM"
CATEGORY = "diseases"
_SKIP_CHAPTERS = {"V", "W", "X", "Y", "Z"}  # external causes + admin encounters


def parse(codes_path: str | Path) -> list[CanonicalRecord]:
    codes_path = Path(codes_path)
    seen: set[str] = set()
    records: list[CanonicalRecord] = []
    with open(codes_path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.split(None, 1)
            if len(parts) < 2:
                continue
            code, description = parts[0].strip(), parts[1].strip()
            # Chapters V-Y are external causes (places, activities, mechanisms:
            # "mess hall", "on a golf course") and Z is administrative encounters.
            # Neither is clinical dictation vocabulary.
            if code[:1].upper() in _SKIP_CHAPTERS:
                continue
            specialties = specialty_for_icd(code)  # chapter letter -> specialty
            for term in extract_terms(description, max_tokens=4):
                # ICD descriptions are Capitalized; a lowercase-initial extract
                # is a mid-sentence clause fragment ("complicating the puerperium",
                # "except viral") — drop it.
                if term[:1].islower():
                    continue
                key = " ".join(term.lower().split())
                if key in seen:
                    continue
                seen.add(key)
                records.append(CanonicalRecord(
                    term=term,
                    category=CATEGORY,
                    specialty=list(specialties),
                    priority=60,
                    source=SOURCE,
                    source_identifier=code,
                    source_version="FY2026",
                    license="Public Domain (US Gov)",
                    created_at="FY2026",
                ))
    return records


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[1] / "data" / "raw" / "icd10cm-codes-2026.txt"
    recs = parse(sys.argv[1] if len(sys.argv) > 1 else default)
    print(f"ICD-10-CM: {len(recs)} unique disease terms")
    for r in recs[:20]:
        print("  ", r.term)
