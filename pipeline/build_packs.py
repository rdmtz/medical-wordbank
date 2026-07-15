"""Render the canonical master CSV into the three tiers of Wispr import packs.

    python3 pipeline/build_packs.py [MASTER_CSV] [OUT_DIR]

Tier 1  Start Here.csv                 — the one file everybody should import
Tier 2  specialty/<Name> N of M.csv    — the main event; how clinicians actually pick
Tier 3  universal/…                    — Abbreviations, Eponyms, Top 250 Drugs
        complete/…                     — the exhaustive type-based packs

Every file: single column, no header, UTF-8, <=1000 rows, <=3 MB, <=60 chars per
term. Within every pack, terms are ordered by PRIORITY (best first) so someone
who imports only "Cardiology 1 of 3" still gets the most valuable cardiac terms.

Also writes manifest.csv and packs.json — the latter is what the download page
consumes to build its UI.
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from medical_wordbank import wispr_export as wx  # noqa: E402
from medical_wordbank.schema import CATEGORIES, read_master_csv  # noqa: E402
from parsers.specialty import SPECIALTIES  # noqa: E402

DEFAULT_MASTER = ROOT / "output" / "master" / "medical-wordbank-master.csv"
DEFAULT_OUT = ROOT / "output" / "wispr-packs"

# A specialty pack is capped so the promise holds: pick your specialty, import
# 1-3 files, done. The long tail stays available in the Complete packs.
SPECIALTY_MAX_FILES = 3

# Start Here = the highest-yield cross-specialty essentials, in priority order:
#   1. every universal abbreviation (specialty-specific ones live in their pack)
#   2. every ClinCalc Top 250 drug (the most-prescribed in the country)
#   3. famous eponyms to fill the rest
# Diseases don't earn a slot: "pneumonia" dictates fine, and the rare ones are
# specialty-specific. What dictation actually butchers is abbreviations, drug
# names, and eponyms.
def _fill(pools: list[list[dict]], limit: int) -> list[str]:
    picks: list[str] = []
    seen: set[str] = set()
    for pool in pools:
        for r in pool:
            if len(picks) >= limit:
                return picks
            k = r["term"].lower()
            if k in seen:
                continue
            seen.add(k)
            picks.append(r["term"])
    return picks[:limit]


def select_starter_core(recs: list[dict], limit: int = wx.MAX_ROWS) -> list[str]:
    """Clinical half of the starter: universal abbreviations, famous eponyms,
    then the highest-priority non-drug clinical terms."""
    return _fill([
        _by_priority([r for r in recs if r["category"] == "abbreviations" and not r["specialty"]]),
        _by_priority([r for r in recs if r["category"] == "eponyms"]),
        _by_priority([r for r in recs if r["category"] in ("diseases", "anatomy", "procedures",
                                                           "microbiology", "laboratory")]),
    ], limit)


def select_starter_drugs(recs: list[dict], limit: int = wx.MAX_ROWS) -> list[str]:
    """Drug half of the starter: every Top-250 drug, then the best of the rest."""
    return _fill([
        _by_priority([r for r in recs if "ClinCalc Top 250" in r["source"]]),
        _by_priority([r for r in recs if r["category"] == "medications"]),
    ], limit)


def slug(name: str) -> str:
    """URL-safe pack slug: 'Diseases & Conditions' -> 'diseases-conditions'."""
    s = name.lower().replace("&", " ").replace("/", " ")
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s)).strip("-")


def _rows_to_recs(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        out.append({
            "term": r["term"],
            "category": r["category"],
            "specialty": [s for s in (r.get("specialty") or "").split("|") if s],
            "priority": int(r.get("priority") or 50),
            "source": r.get("source", ""),
        })
    return out


def _by_priority(recs: list[dict]) -> list[dict]:
    # priority desc, then shortest-first (short terms tend to be the common ones),
    # then alphabetical for a stable, reproducible build.
    return sorted(recs, key=lambda r: (-r["priority"], len(r["term"]), r["term"].lower()))


def _emit(terms: list[str], base: str, out_dir: Path, tier: str, manifest: list[dict],
          rel_root: Path, max_files: int | None = None) -> None:
    """Normalize -> chunk -> write '<base> N of M.csv' (or '<base>.csv' if one file).

    Manifest paths are always relative to ``rel_root`` (the packs root) so the
    download page can use them as href values directly.
    """
    if not terms:
        return
    kept, _dropped = wx.normalize_terms(terms)
    batches = wx.chunk(kept)
    if max_files:
        batches = batches[:max_files]
    total = len(batches)
    base_slug = slug(base)
    for i, batch in enumerate(batches, start=1):
        name = f"{base_slug}-{i}-of-{total}.csv" if total > 1 else f"{base_slug}.csv"
        path = wx.write_pack_file(batch, out_dir / name)
        manifest.append({
            "tier": tier,
            "pack": base,          # display name, e.g. "Diseases & Conditions"
            "file": str(path.relative_to(rel_root)),  # url-safe path
            "part": i,
            "of": total,
            "terms": len(batch),
            "bytes": path.stat().st_size,
        })


def build(master_csv: Path, out_dir: Path) -> list[dict]:
    recs = _rows_to_recs(read_master_csv(master_csv))
    manifest: list[dict] = []

    # Clean prior output so a rebuild is deterministic.
    for sub in ("specialty", "universal", "complete"):
        shutil.rmtree(out_dir / sub, ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale in list(out_dir.glob("*.csv")) + list(out_dir.glob("*.json")) + list(out_dir.glob("_dropped*.txt")):
        stale.unlink()

    # ---- Tier 1: the starter (two files: clinical + drugs) ------------------
    _emit(select_starter_core(recs), "Starter Core", out_dir, "start", manifest, out_dir)
    _emit(select_starter_drugs(recs), "Starter Drugs", out_dir, "start", manifest, out_dir)

    # ---- Tier 2: specialty packs -------------------------------------------
    for spec in SPECIALTIES:
        pool = _by_priority([r for r in recs if spec in r["specialty"]])
        _emit([r["term"] for r in pool], spec, out_dir / "specialty", "specialty",
              manifest, out_dir, max_files=SPECIALTY_MAX_FILES)

    # ---- Tier 3a: universal packs ------------------------------------------
    _emit([r["term"] for r in _by_priority([r for r in recs if r["category"] == "abbreviations"])],
          "Abbreviations", out_dir / "universal", "universal", manifest, out_dir)
    _emit([r["term"] for r in _by_priority([r for r in recs if r["category"] == "eponyms"])],
          "Eponyms", out_dir / "universal", "universal", manifest, out_dir)
    # source is "|"-joined after merge (e.g. "Drugs@FDA|ClinCalc Top 250")
    _emit([r["term"] for r in _by_priority([r for r in recs if "ClinCalc Top 250" in r["source"]])],
          "Top 250 Drugs", out_dir / "universal", "universal", manifest, out_dir)

    # ---- Tier 3b: complete type-based packs --------------------------------
    for key, label in CATEGORIES:
        pool = _by_priority([r for r in recs if r["category"] == key])
        _emit([r["term"] for r in pool], label, out_dir / "complete", "complete", manifest, out_dir)

    _write_manifests(out_dir, manifest)
    return manifest


def _write_manifests(out_dir: Path, manifest: list[dict]) -> None:
    with open(out_dir / "manifest.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["tier", "pack", "file", "part", "of", "terms", "bytes"])
        w.writeheader()
        w.writerows(manifest)

    # packs.json — grouped, ready for the download page to render.
    grouped: dict[str, dict] = {}
    for m in manifest:
        g = grouped.setdefault(f"{m['tier']}|{m['pack']}", {
            "tier": m["tier"], "pack": m["pack"], "files": [], "terms": 0,
        })
        g["files"].append({"file": m["file"], "part": m["part"], "of": m["of"], "terms": m["terms"]})
        g["terms"] += m["terms"]
    out = {"tiers": {t: [g for g in grouped.values() if g["tier"] == t]
                     for t in ("start", "specialty", "universal", "complete")}}
    (out_dir / "packs.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


def main() -> None:
    master = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MASTER
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    if not master.exists():
        sys.exit(f"master CSV not found: {master}\nRun pipeline/build_master.py first.")
    manifest = build(master, out)
    for tier in ("start", "specialty", "universal", "complete"):
        rows = [m for m in manifest if m["tier"] == tier]
        packs = len({m["pack"] for m in rows})
        print(f"  {tier:10} {packs:3} packs / {len(rows):3} files / {sum(m['terms'] for m in rows):6} terms")
    print(f"  largest file: {max(m['bytes'] for m in manifest)} bytes (cap {wx.MAX_BYTES})")


if __name__ == "__main__":
    main()
