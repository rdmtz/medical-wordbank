"""Curated sources: medical abbreviations + eponyms (verified, human-reviewable).

The lists live as JSON in data/curated/ (generated + adversarially verified by a
workflow, then editable by hand). This parser turns them into records and also
provides eponym-surname reassignment so eponymous terms already in the corpus
(from MeSH/ICD) are moved out of diseases/anatomy into the eponyms category.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from parsers.specialty import specialty_for_subcategory, specialty_for_top250  # noqa: E402


def parse_abbreviations(path: str | Path) -> list[CanonicalRecord]:
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for it in items:
        term = (it.get("abbrev") or "").strip()
        if not term:
            continue
        subcat = it.get("subcategory", "")
        out.append(CanonicalRecord(
            term=term, category="abbreviations", subcategory=subcat,
            specialty=specialty_for_subcategory(subcat),
            priority=100,  # highest: recognizers butcher these and they're everywhere
            term_type="abbreviation", is_abbreviation=True,
            definition=it.get("expansion", ""), source="Curated", source_version="v1",
            license="CC-BY-4.0 (compiled)", created_at="v1",
        ))
    return out


def parse_top250_drugs(path: str | Path) -> list[CanonicalRecord]:
    """ClinCalc Top 250 most-prescribed drugs (generics + brand names).

    Guarantees these high-frequency drugs are present even when Drugs@FDA only
    carried a salt/ester form (e.g. 'olmesartan medoxomil' but not 'olmesartan').
    """
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for it in items:
        term = (it.get("name") or "").strip()
        if not term:
            continue
        is_brand = bool(it.get("is_brand"))
        out.append(CanonicalRecord(
            term=term, category="medications",
            subcategory="brand" if is_brand else "generic",
            specialty=specialty_for_top250(int(it.get("num") or 0)),
            priority=95,  # the most-prescribed drugs in the country
            term_type="brand" if is_brand else "generic", is_brand_name=is_brand,
            source="ClinCalc Top 250", source_version="v1",
            license="CC-BY-4.0 (compiled)", created_at="v1",
        ))
    return out


def parse_eponyms(path: str | Path) -> list[CanonicalRecord]:
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for it in items:
        term = (it.get("term") or "").strip()
        if not term:
            continue
        out.append(CanonicalRecord(
            term=term, category="eponyms", subcategory=it.get("subcategory", ""),
            priority=90,  # famous eponyms are high-frequency and badly recognized
            term_type="eponym", definition=it.get("description", ""),
            source="Curated", source_version="v1", license="CC-BY-4.0 (compiled)", created_at="v1",
        ))
    return out


# Distinctive eponym surnames used to reassign existing corpus terms to the
# eponyms category. Deliberately excludes common words (Bell, Down, Smith) that
# would false-match; those eponyms still enter via the curated list.
_SUPPLEMENT_SURNAMES = {
    "Crohn", "Hodgkin", "Kawasaki", "Cushing", "Addison", "Graves", "Parkinson",
    "Alzheimer", "Whipple", "Marfan", "Sjögren", "Sjogren", "Wegener", "Raynaud",
    "Paget", "Barrett", "Wilms", "Wernicke", "Korsakoff", "Guillain", "Charcot",
    "Ehlers", "Danlos", "Hirschsprung", "Meckel", "Peutz", "Jeghers", "Zollinger",
    "Ellison", "Budd", "Chiari", "Klinefelter", "Fanconi", "Gaucher", "Niemann",
    "Pompe", "Hurler", "Ewing", "Burkitt", "Kaposi", "Langerhans", "Willis",
    "Henle", "Ranvier", "Purkinje", "Bowman", "Kupffer", "Leydig", "Sertoli",
    "Brunner", "Peyer", "Auerbach", "Meissner", "Broca", "Babinski", "Romberg",
    "Kernig", "Brudzinski", "Chvostek", "Trousseau", "McBurney", "Nissen",
    "Billroth", "Gleason", "Duchenne", "Becker", "Huntington", "Horner", "Osler",
    "Goodpasture", "Alport", "Fabry", "Colles", "Dupuytren", "Klumpke", "Erb",
    "Pott", "Bruton", "DiGeorge", "Tay", "Sachs", "Reye", "Reiter", "Behcet",
    "Takayasu", "Buerger", "Churg", "Strauss", "Wilson", "Menetrier", "Ménétrier",
}


def build_surname_set(records) -> set[str]:
    """Surnames for reassignment = supplement + the leading token of curated
    eponyms ONLY when it's a real surname (Surname + medical noun), never the
    'X of Surname' anatomical forms whose first word (Foramen, Fossa, Cornu) is
    generic and would false-match."""
    surnames = set(_SUPPLEMENT_SURNAMES)
    _noun = {"disease", "syndrome", "lymphoma", "tumor", "sign", "sarcoma",
             "phenomenon", "granulomatosis", "arteritis", "palsy", "anemia"}
    for r in records:
        if r.category != "eponyms":
            continue
        toks = r.term.split()
        if len(toks) == 2 and toks[0][:1].isupper() and toks[1].lower() in _noun:
            surnames.add(toks[0].strip(",'s"))
    return surnames


def reassign_eponyms(records) -> int:
    """Move corpus terms containing a known eponym surname into 'eponyms'."""
    surnames = {s for s in build_surname_set(records) if len(s) > 3}
    pattern = re.compile(r"\b(" + "|".join(re.escape(s) for s in sorted(surnames)) + r")('s|s')?\b")
    movable = {"diseases", "anatomy", "procedures", "microbiology"}
    moved = 0
    for r in records:
        if r.category in movable and pattern.search(r.term):
            r.category = "eponyms"
            r.term_type = r.term_type or "eponym"
            moved += 1
    return moved
