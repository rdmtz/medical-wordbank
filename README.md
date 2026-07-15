# Dr. M's Medical Wordbank

An open, regenerable medical vocabulary for speech-to-text and spell-check
custom dictionaries — built primarily for **Wispr Flow**, with clean exports
that also suit Dragon, Talon, and generic spell-check tools.

A Staghorn **Treasure Chest** product. This repo is the **data pipeline**; the
finished CSVs and a download page get published under
`staghorn.ai/treasure/<brand>/`. Keeping the Python pipeline out of the static
site repo is deliberate.

## What it produces

Two artifacts from one canonical dataset (see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)):

1. **Master CSV** — the rich "everything" file: every term with category,
   specialty, priority, provenance, and definitions. One file, with headers.
   Not Wispr-importable (way over the 1,000-row cap) — it's the source of truth.
2. **Wispr packs** — import-ready CSVs in three tiers, because the real cost of
   this product is *how many files you must import*:

   | Tier | What | Files |
   |---|---|---|
   | 1 | `Start Here.csv` — the one file everyone should import | 1 |
   | 2 | `specialty/Cardiology 1 of 3.csv` — **the main event** | 1–3 per specialty |
   | 3 | `universal/` (Abbreviations, Eponyms, Top 250 Drugs) + `complete/` (exhaustive, by type) | 3 + 58 |

   A cardiologist imports Start Here + Cardiology (3) + Abbreviations = **5 files, done.**
   Within every pack, terms are ordered by **priority**, so importing only
   "Cardiology 1 of 3" still gets the most valuable cardiac terms.
   `packs.json` is a machine-readable index of every pack for the download page.

## Quickstart

```sh
# 1. build the canonical master from all source parsers (needs data/raw/* — see sources.yml)
python3 pipeline/build_master.py

# 2. render it into Wispr import packs + a manifest
python3 pipeline/build_packs.py

# 3. run the contract + QA tests (no dependencies needed)
python3 -m unittest discover -s tests -v

ls output/wispr-packs/     # the importable files
cat output/wispr-packs/manifest.csv
```

## Layout

```
src/medical_wordbank/
  wispr_export.py   # THE export contract: sanitize → dedupe → chunk → write. Tested.
  schema.py         # canonical record + master-CSV writer
parsers/            # one parser per source (MeSH, ICD-10-CM, Drugs@FDA, …) — added as sources land
pipeline/
  build_master_demo.py  # seed → master (placeholder until parsers exist)
  build_packs.py        # master → Wispr packs + manifest
data/{raw,staged,canonical}/   # downloads, per-source staging, merged canonical
output/{master,wispr-packs}/   # the shipped artifacts
sources.yml         # source registry (URLs, formats, licenses) — verified via the dossier run
LICENSES/           # per-source license register
tests/              # contract tests
```

## Status

- ✅ Wispr export engine — built, 20 contract tests green (incl. 60-char cap, case-insensitive dedupe).
- ✅ Master ⇄ packs pipeline — runs end-to-end on real data.
- ✅ Verified source dossier — exact URLs + adversarial license review (`sources.yml`, `LICENSES/`).
- ✅ Real parsers: Drugs@FDA, MeSH (streaming), ICD-10-CM, CDC CVX, curated (abbreviations, eponyms, ClinCalc Top 250) + shared extraction/normalize stage.
- ✅ **~53.6k clean terms** → **106 pack files** across 3 tiers, zero cap violations.
- ✅ Specialty mapping (20 specialties) from MeSH tree numbers, ICD chapters, and curated subcategories — see `parsers/specialty.py`.
- ✅ Two adversarial QA-audit passes + a verified generation pass for abbreviations/eponyms.
- ✅ All Top 250 most-prescribed drugs (generics + brands) guaranteed present.
- ⏳ Optional: RxNorm drug enrichment (prescribable subset).
- ⏳ Treasure Chest download page (design in progress — see `docs/DESIGN_BRIEF.md`).

> ICD-10-PCS is intentionally disabled (see `pipeline/build_master.py`): its titles are
> synthetic RootOperation+BodyPart cross-products, not real procedure names.

### To build from a clean checkout

```sh
python3 pipeline/build_master.py   # runs the parsers over data/raw/* -> master CSV
python3 pipeline/build_packs.py    # master -> Wispr packs + manifest
```

Source files land in `data/raw/` (git-ignored). Download URLs are in `sources.yml`.

## Scope

Dictionary vocabulary only. **No Snippets** (those are a separate Wispr JSON
format we are not building). Phase-1 sources are limited to openly
redistributable US-government / public-domain vocabularies; anything with
license conditions (SNOMED CT, LOINC, restricted RxNorm subsets) stays isolated
and out of the open exports.
