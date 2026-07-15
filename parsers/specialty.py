"""Specialty mapping — the axis clinicians actually think in.

Terms are assigned specialties from signals the sources already encode, not from
guesswork:

* **MeSH tree numbers** (verified against desc2026): C14->Cardiology,
  C08->Pulmonology, C17.300->Rheumatology vs C17.800->Dermatology, etc.
* **ICD-10-CM code chapters**: I->circulatory, J->respiratory, K->digestive...
* **Curated subcategories** on abbreviations.
* **ClinCalc Top 250 therapeutic sections** (by entry number range).

A term may belong to SEVERAL specialties (Stroke is both Neurology and
Cardiology; Ovarian Neoplasms is both OB/GYN and Oncology). That's intentional —
each specialty pack should be self-contained, so duplication across packs is a
feature, not a bug.
"""

from __future__ import annotations

import re

# Canonical specialty names (these are the pack names shown on the site).
SPECIALTIES = [
    "Cardiology", "Pulmonology", "Gastroenterology", "Nephrology & Urology",
    "Neurology", "Psychiatry", "Endocrinology", "Infectious Disease",
    "Hematology & Oncology", "Rheumatology", "Dermatology", "OB/GYN",
    "Pediatrics", "Emergency Medicine", "Surgery", "Orthopedics",
    "Ophthalmology", "ENT", "Radiology", "Lab & Pathology",
]

# MeSH tree prefix -> specialty. ORDER MATTERS: longest/most specific first.
# Verified empirically against desc2026.xml (see docs/ARCHITECTURE.md).
TREE_SPECIALTY: list[tuple[str, str]] = [
    # --- urogenital: MeSH 2026 merged C13 into C12, so split by subtree ---
    ("C12.050.703", "OB/GYN"),          # Pregnancy Complications
    ("C12.050.351.500", "OB/GYN"),      # Genital Diseases, Female
    ("C12.050.351.937", "OB/GYN"),      # female genital neoplasms
    ("C12.100.250", "OB/GYN"),          # genital diseases (female)
    ("C12.050.351.968", "Nephrology & Urology"),  # Urologic Diseases
    ("C12.200", "Nephrology & Urology"),          # Male Urogenital Diseases
    ("C12.950", "Nephrology & Urology"),          # Urologic Diseases
    ("C12", "Nephrology & Urology"),              # fallback
    ("A05.360.319", "OB/GYN"),                    # Genitalia, Female (Cervix Uteri, ...)
    ("A05", "Nephrology & Urology"),              # urinary tract + male genitalia
    # --- connective tissue vs skin (both live under C17) ---
    ("C17.300", "Rheumatology"),
    ("C17.800", "Dermatology"),
    ("A17", "Dermatology"),
    # --- sense organs (A09 splits ear/eye) ---
    ("A09.246", "ENT"),                 # Ear
    ("A09.371", "Ophthalmology"),       # Eye
    # --- diagnostics: imaging vs lab ---
    ("E01.370.350", "Radiology"),
    ("E01.370.372", "Radiology"),
    ("E01.370.388", "Radiology"),
    ("E01.370.225", "Lab & Pathology"),
    ("E04", "Surgery"),
    # --- straightforward disease/anatomy trees ---
    ("C01", "Infectious Disease"),
    ("C04", "Hematology & Oncology"),
    ("C15", "Hematology & Oncology"),
    ("A15", "Hematology & Oncology"),
    ("C05", "Orthopedics"),
    ("A02", "Orthopedics"),
    ("C06", "Gastroenterology"),
    ("A03", "Gastroenterology"),
    ("C07", "ENT"),
    ("A14", "ENT"),
    ("C08", "Pulmonology"),
    ("A04", "Pulmonology"),
    ("C09", "ENT"),
    ("C10", "Neurology"),
    ("A08", "Neurology"),
    ("C11", "Ophthalmology"),
    ("C14", "Cardiology"),
    ("A07", "Cardiology"),
    ("C16", "Pediatrics"),
    ("C18", "Endocrinology"),
    ("C19", "Endocrinology"),
    ("A06", "Endocrinology"),
    ("C20", "Rheumatology"),            # Immune System Diseases
    ("C21", "Emergency Medicine"),
    ("C26", "Emergency Medicine"),      # Wounds and Injuries
    ("F03", "Psychiatry"),
    ("B", "Infectious Disease"),        # organisms
]

# ICD-10-CM chapter -> specialty (by code letter; H splits eye/ear numerically).
_ICD_LETTER = {
    "A": "Infectious Disease", "B": "Infectious Disease",
    "C": "Hematology & Oncology", "D": "Hematology & Oncology",
    "E": "Endocrinology", "F": "Psychiatry", "G": "Neurology",
    "I": "Cardiology", "J": "Pulmonology", "K": "Gastroenterology",
    "L": "Dermatology", "M": "Orthopedics", "N": "Nephrology & Urology",
    "O": "OB/GYN", "P": "Pediatrics", "Q": "Pediatrics",
    "S": "Emergency Medicine", "T": "Emergency Medicine",
    "V": "Emergency Medicine", "W": "Emergency Medicine",
    "X": "Emergency Medicine", "Y": "Emergency Medicine",
    # R (symptoms) and Z (factors) are deliberately unmapped -> general
}

# Curated abbreviation subcategory (substring) -> specialty.
_SUBCAT_SPECIALTY = [
    ("cardio", "Cardiology"), ("arrhythmia", "Cardiology"),
    ("pulmon", "Pulmonology"), ("critical care", "Pulmonology"),
    ("respirat", "Pulmonology"),
    ("gi", "Gastroenterology"), ("hepatolog", "Gastroenterology"),
    ("renal", "Nephrology & Urology"), ("gu", "Nephrology & Urology"),
    ("urolog", "Nephrology & Urology"), ("nephro", "Nephrology & Urology"),
    ("neuro", "Neurology"), ("psychiat", "Psychiatry"),
    ("endocrin", "Endocrinology"), ("diabet", "Endocrinology"),
    ("oncolog", "Hematology & Oncology"), ("hematolog", "Hematology & Oncology"),
    ("infect", "Infectious Disease"), ("micro", "Infectious Disease"),
    ("rheum", "Rheumatology"), ("derm", "Dermatology"),
    ("obstetric", "OB/GYN"), ("gynecolog", "OB/GYN"),
    ("neonat", "Pediatrics"), ("pediatric", "Pediatrics"), ("peds", "Pediatrics"),
    ("emergency", "Emergency Medicine"), ("trauma", "Emergency Medicine"),
    ("surg", "Surgery"), ("orthop", "Orthopedics"), ("musculoskel", "Orthopedics"),
    ("ophthal", "Ophthalmology"), ("ent", "ENT"), ("otolar", "ENT"),
    ("imaging", "Radiology"), ("radiolog", "Radiology"),
    ("lab", "Lab & Pathology"), ("chemistry", "Lab & Pathology"),
    ("diagnostic", "Lab & Pathology"), ("patholog", "Lab & Pathology"),
]

# ClinCalc Top 250: entry-number range -> specialty (sections are sequential).
TOP250_RANGES: list[tuple[int, int, tuple[str, ...]]] = [
    (1, 49, ("Cardiology",)),
    (50, 61, ("Pulmonology",)),
    (62, 82, ("Gastroenterology",)),
    (83, 87, ("Nephrology & Urology",)),
    (88, 121, ("Neurology",)),
    (122, 150, ("Psychiatry",)),
    (151, 178, ("Endocrinology",)),
    (179, 190, ("Nephrology & Urology",)),
    (191, 201, ("Rheumatology",)),
    (202, 223, ("Ophthalmology", "ENT")),
    (224, 225, ("Dermatology",)),
    (226, 250, ("Infectious Disease",)),
]


def specialties_for_trees(trees: list[str]) -> list[str]:
    """All specialties implied by a term's MeSH tree numbers."""
    out: list[str] = []
    for tn in trees:
        for prefix, spec in TREE_SPECIALTY:
            if tn.startswith(prefix):
                if spec not in out:
                    out.append(spec)
                break  # first (most specific) match wins for THIS tree number
    return out


def specialty_for_icd(code: str) -> list[str]:
    """Specialty from an ICD-10-CM code's chapter."""
    if not code:
        return []
    letter = code[0].upper()
    if letter == "H":
        m = re.match(r"H(\d{2})", code.upper())
        if m:
            return ["Ophthalmology"] if int(m.group(1)) <= 59 else ["ENT"]
        return []
    spec = _ICD_LETTER.get(letter)
    return [spec] if spec else []


def specialty_for_subcategory(subcat: str) -> list[str]:
    """Specialty from a curated abbreviation's subcategory."""
    s = (subcat or "").lower()
    for needle, spec in _SUBCAT_SPECIALTY:
        if needle in s:
            return [spec]
    return []


def specialty_for_top250(entry_no: int) -> list[str]:
    for lo, hi, specs in TOP250_RANGES:
        if lo <= entry_no <= hi:
            return list(specs)
    return []
