"""Parser: CDC CVX vaccine codes -> vaccine names + vaccine abbreviations.

Pipe-delimited: `code | short name | full name | notes | status | flag | date`.
The short name carries compact clinical terms and abbreviations (MMR, DTaP,
Tdap); the full name is a descriptive phrase to tokenize. A leading UTF-8 BOM on
the first line is stripped.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from parsers.extraction import extract_terms  # noqa: E402

SOURCE = "CDC CVX"

# Generic vaccine words that carry no dictation value on their own.
_VACCINE_NOISE = {
    "vaccine", "live", "inactivated", "recombinant", "attenuated", "oral",
    "intranasal", "injectable", "adjuvanted", "conjugate", "polysaccharide",
    "formulation", "preservative", "free", "valent", "unspecified", "no",
    "administered", "unknown", "reserved", "component", "antigen", "dose",
    "adsorbed", "intravenous", "intramuscular", "subcutaneous", "pediatric",
    "adult", "booster", "tetravalent", "bivalent", "trivalent", "quadrivalent",
    "monovalent", "prophylaxis", "exposure", "pre-exposure", "post-exposure",
    "purified", "split", "subunit", "whole", "surface", "immune", "globulin",
    "antitoxin", "toxoid", "toxoids", "reduced", "cell", "based", "derived",
}


def _is_abbrev(term: str) -> bool:
    core = term.replace("-", "").replace(".", "")
    return 2 <= len(term) <= 7 and core.isupper() and any(c.isalpha() for c in core)


def parse(cvx_path: str | Path) -> list[CanonicalRecord]:
    cvx_path = Path(cvx_path)
    seen: set[str] = set()
    records: list[CanonicalRecord] = []
    with open(cvx_path, encoding="utf-8-sig", errors="replace") as fh:  # -sig drops BOM
        for line in fh:
            fields = [f.strip() for f in line.split("|")]
            if len(fields) < 3:
                continue
            for source_text in (fields[1], fields[2]):
                if not source_text:
                    continue
                for term in extract_terms(source_text, max_tokens=4):
                    toks = [t for t in term.split() if t.lower() not in _VACCINE_NOISE]
                    term = " ".join(toks).strip()
                    if not term:
                        continue
                    key = term.lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    is_abbr = _is_abbrev(term)
                    records.append(CanonicalRecord(
                        term=term,
                        category="abbreviations" if is_abbr else "medications",
                        subcategory="vaccine",
                        priority=75 if is_abbr else 55,
                        term_type="abbreviation" if is_abbr else "",
                        is_abbreviation=is_abbr,
                        source=SOURCE,
                        source_version="current",
                        license="Public Domain (US Gov)",
                        created_at="current",
                    ))
    return records


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[1] / "data" / "raw" / "cvx.txt"
    recs = parse(sys.argv[1] if len(sys.argv) > 1 else default)
    print(f"CVX: {len(recs)} unique vaccine terms ({sum(1 for r in recs if r.is_abbreviation)} abbreviations)")
    for r in recs[:20]:
        print(f"   [{r.category[:5]}] {r.term}")
