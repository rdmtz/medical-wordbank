"""Parser: Drugs@FDA `Products.txt` -> medication CanonicalRecords.

`Products.txt` is tab-delimited with a header. Only two columns carry
vocabulary: col 6 `DrugName` (brand/trade name) and col 7 `ActiveIngredient`
(generic / active-ingredient name, often a combination). Everything else
(strength, dosage form, route, IDs) is dosage/admin noise and is dropped.

Combination products pack several ingredients into one field with inconsistent
delimiters — semicolon, ` || `, and `, X AND Y`. We split them into one term
each. Values arrive ALL-CAPS: generics are lowercased (medical convention),
brands are title-cased (preserving short all-caps tokens like HFA/XR/ER). Salt
forms also emit the base drug ("heparin sodium" -> also "heparin") since
clinicians dictate both.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path
from typing import Iterator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402

SOURCE = "Drugs@FDA"

# Trailing salt / hydrate qualifiers whose removal yields the base drug name.
_SALTS = {
    "sodium", "potassium", "calcium", "magnesium", "zinc", "lithium",
    "hydrochloride", "hcl", "hydrobromide", "hydroiodide", "sulfate", "sulphate",
    "bisulfate", "phosphate", "diphosphate", "acetate", "diacetate", "citrate",
    "dihydrochloride", "mesylate", "besylate", "tosylate", "maleate", "tartrate",
    "bitartrate", "succinate", "fumarate", "malate", "gluconate", "lactate",
    "nitrate", "chloride", "bromide", "iodide", "carbonate", "bicarbonate",
    "hydroxide", "oxide", "pamoate", "palmitate", "propionate", "valerate",
    "dipropionate", "furoate", "xinafoate", "hemihydrate", "monohydrate",
    "dihydrate", "trihydrate", "hydrate", "anhydrous", "base", "salt",
}

# Real drug-form / route abbreviations that should stay uppercase inside an
# otherwise title-cased brand (an allowlist — not "any short all-caps token",
# which would wrongly preserve words like FREE or LOCK).
_KEEP_UPPER = {
    "HFA", "XR", "ER", "DR", "SR", "CR", "LA", "XL", "EC", "IR", "ODT", "PM",
    "IV", "IM", "SL", "MDI", "DPI", "XT", "XC", "SA", "CD", "TR",
}

# Embedded chemistry abbreviations naive title-casing would corrupt
# (Verapamil Hcl -> Verapamil HCl).
_RECASE = {
    "hcl": "HCl", "hct": "HCT", "aq": "AQ", "asa": "ASA", "tpn": "TPN",
    "hbr": "HBr", "hcv": "HCV", "hiv": "HIV", "dha": "DHA", "epa": "EPA",
}

# Formulation / packaging tails that are noise on a drug name.
_FORMULATION = re.compile(
    r"\b(in|w/|with|and)\b.*?(plastic container|dextrose|sodium chloride|"
    r"electrolytes?|sulfite[\s-]free|preservative[\s-]free|sterile water|water)"
    r".*$",
    re.IGNORECASE,
)
_TRAILING_STRENGTH = re.compile(r"\s+\d+(\.\d+)?\s*(%|meq|mg|ml|units?|mcg|g)\b.*$", re.IGNORECASE)


def _strip_formulation(name: str) -> str:
    name = _FORMULATION.sub("", name)
    name = _TRAILING_STRENGTH.sub("", name)
    return " ".join(name.split()).strip(" -/")

# Split points for combination ActiveIngredient fields.
_COMBO_SPLIT = re.compile(r"\s*\|\|\s*|\s*;\s*|\s*,\s*(?=\S)|\s+\bAND\b\s+", re.IGNORECASE)

# Junk / placeholder values seen in the data.
_JUNK = {"", "n/a", "na", "none", "unknown", "not applicable"}


def _titlecase_brand(name: str) -> str:
    out = []
    for tok in name.split():
        low = tok.lower()
        if low in _RECASE:
            out.append(_RECASE[low])
        elif tok.upper() in _KEEP_UPPER:
            out.append(tok.upper())
        else:
            out.append(tok[:1].upper() + tok[1:].lower())
    return " ".join(out)


def _strip_salt(generic: str) -> str | None:
    """Return the base drug (salt suffix removed) if one applies, else None."""
    toks = generic.split()
    while toks and toks[-1].lower().strip(".") in _SALTS:
        toks.pop()
    base = " ".join(toks)
    return base if base and base != generic and len(base) >= 3 else None


def _clean(value: str) -> str:
    return " ".join(value.replace("﻿", "").split()).strip()


def parse(products_path: str | Path) -> list[CanonicalRecord]:
    """Parse Products.txt into deduped medication records (brands + generics)."""
    products_path = Path(products_path)
    seen: set[str] = set()  # case-insensitive dedupe key
    records: list[CanonicalRecord] = []

    def add(surface: str, *, term_type: str, is_brand: bool) -> None:
        surface = _clean(surface)
        if not surface or surface.lower() in _JUNK:
            return
        key = surface.lower()
        if key in seen:
            return
        seen.add(key)
        records.append(CanonicalRecord(
            term=surface,
            category="medications",
            subcategory=term_type,
            priority=65 if is_brand else 70,  # generics edge out brands
            term_type=term_type,
            is_brand_name=is_brand,
            source=SOURCE,
            source_version="datdaf",
            license="Public Domain (US Gov)",
            created_at="datdaf",
        ))

    with open(products_path, newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh, delimiter="\t")
        header = next(reader, None)  # skip header row
        for row in reader:
            if len(row) < 7:
                continue
            drug_name = row[5]
            active = row[6]

            # Brand / trade name (formulation/packaging tail stripped first).
            add(_titlecase_brand(_strip_formulation(_clean(drug_name))), term_type="brand", is_brand=True)

            # Active ingredient(s): split combinations, lowercase, + base forms.
            for part in _COMBO_SPLIT.split(active):
                part = _clean(part)
                if not part:
                    continue
                generic = part.lower()
                add(generic, term_type="generic", is_brand=False)
                base = _strip_salt(generic)
                if base:
                    add(base, term_type="generic", is_brand=False)

    return records


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[1] / "data" / "raw" / "Products.txt"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    recs = parse(path)
    brands = sum(1 for r in recs if r.is_brand_name)
    print(f"parsed {len(recs)} unique medication terms from {path.name}")
    print(f"  brands:   {brands}")
    print(f"  generics: {len(recs) - brands}")
    for r in recs[:12]:
        print(f"  [{r.term_type:7}] {r.term}")
