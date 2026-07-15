# Dr. M's Super Duper Medical Wordbank

**A free, open medical vocabulary for dictation.** ~44.7k specialty terms —
drugs, diseases, anatomy, procedures, organisms, labs, abbreviations, eponyms —
packaged as custom dictionaries you import into **Wispr Flow** so speech-to-text
stops mangling clinical words. The plain word lists also suit Dragon, Apple Voice
Control, and Whisper prompts.

**Live: https://staghorn.ai/treasure/medical-wordbank-for-wispr/**
· Licence: **CC BY 4.0** ([LICENSE](LICENSE)) · Sources: US-government public domain

## The one rule that defines this project

**Only ship words the dictation software doesn't already know.**

Your recogniser has ordinary English. Adding *heart*, *pain* or *cancer* to a
custom dictionary does nothing — and stuffing in tens of thousands of words it
already has can actively bias it and make recognition *worse*. So ordinary
English is filtered out and only specialty vocabulary survives. A phrase is
dropped when **every** word in it is ordinary ("heart failure"); it stays when
any word is unfamiliar ("atrial fibrillation").

"Ordinary" is decided by **frequency**, not dictionary membership — that choice
is measured, not assumed. See [Filtering](#filtering-ordinary-english).

## An independent project

This repo owns the wordbank end to end: pipeline, data, packs, the download page,
licence, docs and deploy. It is **not** part of the staghorn.ai repo and none of
its files live there.

It shares exactly one thing with Staghorn — **the domain**. The page is served by
Staghorn's nginx out of its docroot, so `./deploy` writes to a path underneath
it. That path is the entire coupling. See [DEPLOY.md](DEPLOY.md).

## What it produces

Two artifacts from one canonical dataset (see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)):

1. **Master CSV** — the rich "everything" file: every term with category,
   specialty, priority, provenance, and definitions. One file, with headers.
   Not Wispr-importable (way over the 1,000-row cap) — it's the source of truth.
2. **Wispr packs** — import-ready CSVs in three tiers, because the real cost of
   this product is *how many files you must import*:

   | Tier | What | Files |
   |---|---|---|
   | 1 | `starter-core.csv` + `starter-drugs.csv` | 2 |
   | 2 | `specialty/cardiology-1-of-2.csv` — **the main event** | 1–3 per specialty |
   | 3 | `universal/` (Abbreviations, Eponyms, Top 250 Drugs) + `complete/` (exhaustive, by type) | 3 + 47 |

   A cardiologist imports the starter (2) + Cardiology (2) + Abbreviations = **5 files, done.**
   Within every pack, terms are ordered by **priority**, so importing only
   "Cardiology 1 of 3" still gets the most valuable cardiac terms.
   `packs.json` is a machine-readable index of every pack for the download page.

## Filtering ordinary English

The bar is **uniqueness**: does this word teach the recogniser something it
doesn't have? Decided by **frequency** (wordfreq Zipf ≥ 3.0), baked into
[`data/curated/common_english.txt`](data/curated/common_english.txt) so the
pipeline itself stays stdlib-only.

Frequency, *not* dictionary membership — and that's measured, not assumed:

| | Zipf | In Webster's 2nd? | Dictation? |
|---|--:|---|---|
| `thoracentesis` | 1.21 | ✅ listed | ✗ fumbles it |
| `epistaxis` | 1.60 | ✅ listed | ✗ fumbles it |
| `MRI` | 3.56 | ❌ absent | ✓ handles it |
| `ultrasound` | 3.51 | ❌ absent | ✓ handles it |

A dictionary rule would drop the words we exist to fix and keep the ones we
don't need — wrong in *both* directions. (Webster's is from 1934: it catalogues
archaic medical vocabulary and misses modern common words.) Frequency measures
the thing we actually care about.

**Two exemptions, one principle — the capitalisation is the payload:**

- **abbreviations** — `BID` is not the word *bid*. Speech-to-text never emits the
  capitalised form from speech.
- **eponyms** — `Mayo scissors` is not *mayo scissors*; `Chance fracture` is not
  *chance fracture*. Dictation writes the condiment.

The carve-out is **by category, never by capitalisation**: MeSH ships Title Case
("Heart Failure"), so a capitalisation rule would gut the filter.

Tuning: `THRESHOLD` in [`pipeline/gen_common_english.py`](pipeline/gen_common_english.py).

## Known gaps

- **MeSH is concept-level**, so single words a clinician says — *borborygmi*,
  *tenesmus*, *odynophagia* — are not descriptors. The **SPECIALIST Lexicon**
  is the systematic fix; `data/curated/clinical_core.json` currently patches
  ~640 instances found by [`pipeline/audit_coverage.py`](pipeline/audit_coverage.py).
- **MeSH tree D (chemicals) is excluded** to keep obscure chemicals out of the
  medications packs — which silently dropped every lab analyte (troponin,
  creatinine, bilirubin) until the coverage audit caught it. Now patched via the
  curated clinical core; re-including targeted D subtrees is the fuller fix.
- **ICD-10-PCS is disabled** — its titles are synthetic RootOperation+BodyPart
  cross-products ("Release Brain"), not real procedure names.
- A handful of verified terms still fall to the filter because every word is
  ordinary and nothing is capitalised (*clue cells*, *India ink stain*).

## Documentation

| Doc | What's in it |
|---|---|
| [DEPLOY.md](DEPLOY.md) | `./deploy`, the server path, why `--delete` is safe here |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | the two artifacts, the three tiers, specialty mapping, normalization policy |
| [docs/DESIGN_BRIEF.md](docs/DESIGN_BRIEF.md) | the download page's design brief (IA, pack inventory) |
| [LICENSE](LICENSE) | CC BY 4.0 + the per-source public-domain basis |
| [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md) | NLM / CDC / CMS / FDA credits |
| [LICENSES/README.md](LICENSES/README.md) | per-source register: what ships, what's excluded (LOINC, SNOMED) and why |
| [sources.yml](sources.yml) | every source: exact download URL, format, licence, cadence |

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
parsers/            # one parser per source + the shared extraction/specialty logic
pipeline/
  build_master.py       # parsers → canonical master CSV
  build_packs.py        # master → Wispr packs (3 tiers) + packs.json
  build_exports.py      # txt / json / all-packs.zip
  build_site.py         # → site/  (the download page; data injected from packs.json)
  audit_coverage.py     # find high-yield vocabulary we're missing
  gen_common_english.py # regenerate the ordinary-English token list (needs wordfreq)
data/curated/       # hand-editable sources: abbreviations, eponyms, top-250, clinical core
data/raw/           # source downloads (git-ignored; see sources.yml)
output/             # master CSV + wispr-packs/ — the shipped artifacts
site/               # BUILD OUTPUT: the deployable page (see site_README.md)
deploy              # one-command publish  →  DEPLOY.md
tests/              # contract + QA tests (stdlib unittest, no deps)
```

## Status

**Shipped and live.** ~44.7k terms · 93 packs across 3 tiers · zero cap
violations · 36 tests green.

Sources wired: Drugs@FDA, MeSH (streamed), ICD-10-CM, CDC CVX, and four curated
lists (abbreviations, eponyms, ClinCalc Top 250, clinical core). Every source's
exact download URL, format and licence was verified — including an adversarial
review of whether we may redistribute the strings at all (`sources.yml`,
`LICENSES/`). Specialty mapping for 20 specialties is derived from MeSH tree
numbers and ICD chapters, not guessed (`parsers/specialty.py`).

Wanted next: **SPECIALIST Lexicon** (the systematic fix for the word-level gap
above) and optionally **RxNorm** prescribable-subset drug enrichment.

## Scope

Dictionary vocabulary only. **No Snippets** — that's a separate Wispr JSON
format we don't build.

Sources are limited to openly redistributable US-government / public-domain
vocabularies. Anything with licence conditions stays isolated and out of the open
exports — **LOINC** (its licence requires every extracted term keep its LOINC
code, so a bare word list is non-compliant) and **SNOMED CT** (the Affiliate
Licence forbids extracting a substantial portion into an open list). Details in
[LICENSES/README.md](LICENSES/README.md).
