"""Canonical record schema and the master-CSV writer.

Two artifacts, one source of truth:

* the **master CSV** (this module) is the rich "everything" file -- every term
  with category, provenance, and room for definition/pronunciation. It has a
  header and many columns. It is *not* directly importable into Wispr.
* the **Wispr packs** (``wispr_export``) are a lossy *rendering* of the master
  down to what Wispr ingests: one column, no header, <=1000 rows/file.

Provenance is never discarded: every canonical record remembers where its term
came from, under what license, at what source version.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Iterable

# Ordered columns of the master CSV. Adding a column here is the only place a
# new field needs to be declared for export.
MASTER_COLUMNS = [
    "term",              # surface form as it should appear in a dictionary
    "normalized_term",   # lowercased/space-normalized key for dedupe/search
    "preferred_term",    # canonical name when this term is an alias
    "category",          # top-level pack bucket: medications, diseases, ...
    "specialty",         # "|"-joined specialties (a term may serve several)
    "priority",          # 0-100 ranking; higher = more worth dictating
    "subcategory",       # finer grouping (e.g. antibiotics, cardiology)
    "aliases",           # other surface forms for the same concept, "|"-joined
    "term_type",         # word | phrase | abbreviation | eponym | brand | ...
    "is_brand_name",     # bool
    "is_abbreviation",   # bool
    "is_phrase",         # bool (multi-word)
    "definition",        # optional enrichment (kept out of Wispr packs)
    "pronunciation",     # optional enrichment (IPA / respelling)
    "source",            # e.g. MeSH, ICD-10-CM, Drugs@FDA
    "source_identifier", # e.g. MeSH UI, ICD code, FDA application no.
    "source_version",    # e.g. 2025, FY2026 -- drives reproducibility
    "license",           # e.g. Public Domain (US Gov)
    "review_status",     # auto | reviewed | flagged
    "created_at",        # source/build version stamp, NOT wall-clock (see build)
]

_BOOL_COLUMNS = {"is_brand_name", "is_abbreviation", "is_phrase"}

# Ordered category buckets -> Wispr pack base name. Order controls the "All"
# pack ordering and the category-pack listing on the download page.
CATEGORIES = [
    ("medications", "Medications"),
    ("diseases", "Diseases & Conditions"),
    ("anatomy", "Anatomy"),
    ("procedures", "Procedures"),
    ("microbiology", "Microbiology"),
    ("laboratory", "Laboratory"),
    ("abbreviations", "Abbreviations"),
    ("eponyms", "Eponyms"),
]
CATEGORY_LABELS = dict(CATEGORIES)


@dataclass
class CanonicalRecord:
    term: str
    category: str
    normalized_term: str = ""
    preferred_term: str = ""
    specialty: list[str] = field(default_factory=list)
    priority: int = 50
    subcategory: str = ""
    aliases: list[str] = field(default_factory=list)
    term_type: str = ""
    is_brand_name: bool = False
    is_abbreviation: bool = False
    is_phrase: bool = False
    definition: str = ""
    pronunciation: str = ""
    source: str = ""
    source_identifier: str = ""
    source_version: str = ""
    license: str = ""
    review_status: str = "auto"
    created_at: str = ""

    def __post_init__(self) -> None:
        if not self.normalized_term:
            self.normalized_term = " ".join(self.term.lower().split())
        if not self.is_phrase:
            self.is_phrase = len(self.term.split()) > 1

    def to_row(self) -> dict[str, str]:
        d = asdict(self)
        d["aliases"] = "|".join(self.aliases)
        d["specialty"] = "|".join(self.specialty)
        for b in _BOOL_COLUMNS:
            d[b] = "true" if d[b] else "false"
        return {c: str(d.get(c, "")) for c in MASTER_COLUMNS}


def write_master_csv(records: Iterable[CanonicalRecord], path: str | Path) -> Path:
    """Write the full rich master CSV (header + all columns, UTF-8, quoted)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=MASTER_COLUMNS, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        for rec in records:
            writer.writerow(rec.to_row())
    return path


def read_master_csv(path: str | Path) -> list[dict[str, str]]:
    """Read the master CSV back into row dicts."""
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))
