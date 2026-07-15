"""Build the canonical master CSV from the real source parsers.

Currently wired: Drugs@FDA (medications). As each parser lands (ICD-10-CM,
ICD-10-PCS, MeSH, CVX), add it to SOURCES below — the rest of the pipeline
(dedupe, master CSV, Wispr packs) is unchanged.

    python3 pipeline/build_master.py

Cross-source dedupe is by normalized_term (case-insensitive); the first source
to contribute a term keeps it, and its provenance is recorded.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord, write_master_csv  # noqa: E402

MASTER = ROOT / "output" / "master" / "medical-wordbank-master.csv"
RAW = ROOT / "data" / "raw"
CURATED = ROOT / "data" / "curated"

# (parser module, callable, argument) — each returns list[CanonicalRecord].
# Order matters: the first source to contribute a term keeps it (and its
# provenance + category). Curated abbreviations/eponyms go first so those terms
# claim their categories; MeSH is early so its clean, correctly-categorized
# concept names win the remaining overlaps (organisms -> microbiology, etc.).
SOURCES = [
    ("parsers.curated", "parse_abbreviations", CURATED / "abbreviations.json"),
    ("parsers.curated", "parse_eponyms", CURATED / "eponyms.json"),
    # High-yield clinical vocabulary the automated sources structurally miss:
    # MeSH is concept-level (no "borborygmi"/"tenesmus") and its tree D is
    # excluded here, which had silently dropped every lab analyte (troponin,
    # creatinine, bilirubin). Found by pipeline/audit_coverage.py, then verified.
    ("parsers.clinical_core", "parse", CURATED / "clinical_core.json"),
    ("parsers.drugsatfda", "parse", RAW / "Products.txt"),
    # after Drugs@FDA: existing drugs keep FDA provenance; only the Top-250 drugs
    # missing from FDA's file (bare bases like 'olmesartan', common brands) are added.
    ("parsers.curated", "parse_top250_drugs", CURATED / "top250_drugs.json"),
    ("parsers.mesh",       "parse", RAW / "desc2026.xml"),
    ("parsers.icd10cm",    "parse", RAW / "icd10cm-codes-2026.txt"),
    ("parsers.cvx",        "parse", RAW / "cvx.txt"),
    # ICD-10-PCS disabled: its titles are synthetic RootOperation+BodyPart
    # cross-products ("Release Brain", "Repair Acoustic Nerve") — mostly noise.
    # Real procedure names come from MeSH tree E. Re-add with device/anatomy-only
    # extraction if procedure-device vocabulary is wanted later.
    # ("parsers.icd10pcs", "parse", RAW / "icd10pcs_codes_2026.txt"),
]


def build() -> tuple[Path, list[CanonicalRecord]]:
    from normalize import normalize_records  # local import: pipeline/ on sys.path

    all_records: list[CanonicalRecord] = []
    for module_name, func_name, arg in SOURCES:
        if not Path(arg).exists():
            print(f"  skip {module_name}: missing {arg}")
            continue
        mod = importlib.import_module(module_name)
        recs = getattr(mod, func_name)(arg)
        all_records.extend(recs)
        print(f"  {module_name}: {len(recs)} raw terms")

    # Single consolidated clean + dedupe pass over everything.
    kept, stats = normalize_records(all_records)
    print(f"  normalize: {stats['in']} -> {stats['out']} "
          f"(rejected {stats['rejected']}, ordinary-English {stats['ordinary_english']}, plural-dupes {stats['plural_dupes']}, "
          f"exact-dupes {stats['exact_dupes']})")

    # Pull eponymous terms already in the corpus into the eponyms category.
    from parsers.curated import reassign_eponyms
    moved = reassign_eponyms(kept)
    print(f"  eponym reassign: moved {moved} terms into 'eponyms'")

    write_master_csv(kept, MASTER)
    return MASTER, kept


if __name__ == "__main__":
    path, records = build()
    print(f"wrote master: {len(records)} terms -> {path}")
