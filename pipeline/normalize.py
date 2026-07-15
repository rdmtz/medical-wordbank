"""Consolidated normalization / QA pass over the assembled canonical records.

Runs once, after every parser, applying the shared rules the QA audit surfaced:
strip parentheticals, reject non-terms/junk, fix safe forced-plurals, and
de-duplicate (both exact and data-driven singular/plural). Centralizing it here
means every source is cleaned identically and the logic is testable in one place.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from parsers.extraction import (  # noqa: E402
    dedupe_key, reject_term, singular_candidates, singularize, strip_parens,
)


def normalize_records(records: list[CanonicalRecord]) -> tuple[list[CanonicalRecord], dict]:
    """Clean, reject, and de-duplicate. Returns (kept_records, stats)."""
    stats = {"in": len(records), "rejected": 0, "plural_dupes": 0, "exact_dupes": 0}

    # Pass 1: clean the surface form, fix safe plurals, reject non-terms.
    # Abbreviations are curated + intentionally short (MI, PE, GI) — they bypass
    # the length/non-term rejection and the singularizer (never turn AIDS->AID).
    cleaned: list[CanonicalRecord] = []
    for r in records:
        if r.category == "abbreviations":
            t = " ".join(strip_parens(r.term).split()).strip()
            if not t:
                stats["rejected"] += 1
                continue
            r.term = t
            r.normalized_term = t.lower()
            cleaned.append(r)
            continue
        t = singularize(strip_parens(r.term).strip())
        if reject_term(t):
            stats["rejected"] += 1
            continue
        r.term = t
        r.normalized_term = dedupe_key(t)
        r.is_phrase = len(t.split()) > 1
        cleaned.append(r)

    keyset = {r.normalized_term for r in cleaned}

    # Pass 2: drop redundant plain plurals whose singular is present, then dedupe
    # on the canonical key.
    #
    # Duplicates are MERGED, not discarded: the first record keeps its surface
    # form and category, but absorbs the others' provenance, specialties, best
    # priority, and any definition. Discarding would silently lose real
    # information — e.g. "metoprolol" arrives from Drugs@FDA first, so without
    # merging we'd throw away the fact that it's also a ClinCalc Top 250 drug
    # (priority 95, Cardiology).
    out: list[CanonicalRecord] = []
    seen: dict[str, CanonicalRecord] = {}
    for r in cleaned:
        if r.category != "abbreviations" and any(
            dedupe_key(c) != r.normalized_term and dedupe_key(c) in keyset
            for c in singular_candidates(r.term)
        ):
            stats["plural_dupes"] += 1
            continue
        existing = seen.get(r.normalized_term)
        if existing is not None:
            existing.priority = max(existing.priority, r.priority)
            for s in r.specialty:
                if s not in existing.specialty:
                    existing.specialty.append(s)
            sources = existing.source.split("|") if existing.source else []
            if r.source and r.source not in sources:
                existing.source = "|".join(sources + [r.source])
            if not existing.definition and r.definition:
                existing.definition = r.definition
            stats["exact_dupes"] += 1
            continue
        seen[r.normalized_term] = r
        out.append(r)

    stats["out"] = len(out)
    return out, stats
