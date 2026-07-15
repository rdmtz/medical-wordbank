"""Parser: MeSH descriptors (desc2026.xml) -> categorized specialty vocabulary.

MeSH names are already concept-level noun phrases, so no sentence-tokenizing is
needed (unlike ICD) -- we take the DescriptorName and its entry-term synonyms
directly, then filter. Category comes from the MeSH tree numbers:

    A -> anatomy   B -> microbiology (organisms)   C / F03 -> diseases
    E01 -> laboratory   other E -> procedures

Tree D (chemicals/drugs) is intentionally skipped here: real drugs come from
Drugs@FDA/RxNorm, and MeSH D is dominated by obscure chemicals that would dilute
the medications pack. Streamed with iterparse so the 300 MB file never loads
whole.
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from parsers.specialty import specialties_for_trees  # noqa: E402

SOURCE = "MeSH"

# A too-long / bracketed / heavily-numeric string is a systematic chemical name
# or an over-specified phrase -- not dictation vocabulary.
_BAD = re.compile(r"[\[\]{}]|\d{3,}")
_MAX_TOKENS = 5


# Medically-relevant organism subtrees (discovered empirically from desc2026):
# bacteria, viruses, fungi, parasites/helminths, protozoa. The rest of tree B
# (B01.050.150 = animals like fishes, B02 = archaea, plants) is NOT vocabulary
# for a clinical dictionary and is dropped.
# B01.050.500 is ALL invertebrates (oysters, jellyfish, insects) — too broad.
# Whitelist only the medically-relevant subtrees: helminths + parasites +
# protozoa, plus fungi (B01.300), bacteria (B03), viruses (B04).
_MICRO_PREFIXES = (
    "B03", "B04", "B01.300",
    "B01.050.500.500",  # Helminths
    "B01.050.500.714",  # Parasites
    "B01.043",          # Apicomplexa / protozoa (Plasmodium, Toxoplasma, ...)
)
# B01.300.179 (Basidiomycota) is mushrooms — Agaricus, Pholiota, Reishi. Not
# clinical vocabulary. The medically-relevant fungi (Candida, Aspergillus,
# Cryptococcus) sit under B01.300.107 / .381 / .930, so excluding .179 costs
# us nothing and drops the edible-mushroom noise.
_MICRO_EXCLUDE = ("B01.300.179",)
# Diagnostic imaging + endoscopy live under these E01 branches -> procedures, not
# laboratory (E01.370.225 = clinical lab techniques stays laboratory).
_IMAGING_PREFIXES = ("E01.370.350", "E01.370.372", "E01.370.388")


def _starts(trees: list[str], prefixes: tuple[str, ...]) -> bool:
    return any(t.startswith(p) for p in prefixes for t in trees)


def _category(trees: list[str]) -> str | None:
    if any(t.startswith("C") for t in trees) or any(t.startswith("F03") for t in trees):
        return "diseases"
    if any(t.startswith("A") for t in trees):
        return "anatomy"
    if _starts(trees, _MICRO_PREFIXES) and not _starts(trees, _MICRO_EXCLUDE):
        return "microbiology"
    if _starts(trees, _IMAGING_PREFIXES):
        return "procedures"           # imaging / endoscopy are procedures
    if any(t.startswith("E01.370.225") for t in trees):
        return "laboratory"           # clinical laboratory techniques
    if any(t.startswith("E01") for t in trees):
        return "laboratory"           # other diagnostic techniques
    if any(t.startswith("E") for t in trees):
        return "procedures"           # E02-E07 surgical/therapeutic procedures
    return None  # drop D (chemicals), other B (animals/plants/archaea), and the rest


def _acceptable(term: str) -> bool:
    if not term or "," in term:            # drop comma-inverted forms ("Infarction, Myocardial")
        return False
    if _BAD.search(term):
        return False
    toks = term.split()
    if not (1 <= len(toks) <= _MAX_TOKENS):
        return False
    # A single monster token is usually a systematic chemical name — but the
    # length guard must not eat legitimate long medical words, which are exactly
    # what dictation butchers ("Pseudopseudohypoparathyroidism", 30 chars). The
    # real chemical-name tells (brackets, 3+ digit locants) are caught by _BAD
    # above, so this is only a backstop and can be generous.
    if max(len(t) for t in toks) > 45:
        return False
    return True


def parse(xml_path: str | Path) -> list[CanonicalRecord]:
    xml_path = Path(xml_path)
    seen: set[str] = set()
    records: list[CanonicalRecord] = []

    for _event, elem in ET.iterparse(xml_path, events=("end",)):
        if elem.tag != "DescriptorRecord":
            continue
        trees = [tn.text or "" for tn in elem.findall("TreeNumberList/TreeNumber")]
        category = _category(trees)
        if category is None:
            elem.clear()
            continue

        specialties = specialties_for_trees(trees)

        # The DescriptorName is the preferred/canonical form; TermList entries are
        # synonyms. Preferred names rank higher — they're what clinicians say.
        names: list[tuple[str, bool]] = []
        dn = elem.find("DescriptorName/String")
        if dn is not None and dn.text:
            names.append((dn.text, True))
        for s in elem.findall("ConceptList/Concept/TermList/Term/String"):
            if s.text:
                names.append((s.text, False))

        for name, preferred in names:
            name = " ".join(name.split())
            if not _acceptable(name):
                continue
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            records.append(CanonicalRecord(
                term=name,
                category=category,
                specialty=list(specialties),
                priority=80 if preferred else 50,
                term_type="preferred" if preferred else "synonym",
                source=SOURCE,
                source_identifier=trees[0] if trees else "",
                source_version="2026",
                license="Public Domain (US NLM)",
                created_at="2026",
            ))
        elem.clear()
    return records


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[1] / "data" / "raw" / "desc2026.xml"
    recs = parse(sys.argv[1] if len(sys.argv) > 1 else default)
    from collections import Counter
    by_cat = Counter(r.category for r in recs)
    print(f"MeSH: {len(recs)} unique terms")
    for cat, n in by_cat.most_common():
        print(f"  {cat:14} {n}")
    for r in recs[:15]:
        print(f"   [{r.category[:5]}] {r.term}")
