# Architecture & key decisions

## The product is two artifacts, not one

There is one canonical dataset and two things we ship from it. Keeping them
separate resolves the tension between "one super CSV with everything" and
"a CSV you just upload to Wispr" — those are different files with different
schemas, because **Wispr caps an import at 1,000 rows.** A full corpus is tens
of thousands of terms, so it *cannot* be a single import file.

| | Master CSV | Wispr packs |
|---|---|---|
| File(s) | `medical-wordbank-master.csv` (one file) | many `Category N.csv` + an `All NNN.csv` set |
| Header | yes | **no** |
| Columns | ~18 (term, category, provenance, definition, pronunciation…) | **1** (the term only) |
| Audience | humans, power users, other tools, and *the generator of the packs* | Wispr Flow import |
| Row cap | none | **≤ 1,000** |
| Size cap | none | **≤ 3 MB** |
| Enrichment (definitions, pronunciation) | lives here | intentionally dropped |

The master is the source of truth. The packs are a **lossy rendering** of it.
`pipeline/build_packs.py` is the only thing that turns one into the other, so
the two never drift.

## Wispr Flow import contract (enforced in `wispr_export.py`)

Verified against Wispr's official docs (docs.wisprflow.ai), 2026-07:

- Dictionary import = **CSV**. Snippets = JSON. *We only do Dictionary; no snippets.*
- **≤ 1,000 rows** per file, **≤ 3 MB** per file — both enforced; whichever binds first splits the file.
- **No header row**, one term per line.
- **≤ 60 characters** per word/phrase — Wispr **silently skips** longer rows, so
  we drop over-length terms from the pack and record them in
  `_dropped-over-60-chars.txt` (never silent). *This is why long ICD/PCS titles
  and IUPAC chemical names must be tokenized, not imported whole.*
- **Case-insensitive de-dupe, keep-first** (Wispr's own behavior) — packs dedupe
  the same way so the 1,000-row budget isn't spent on casing duplicates.
- **UTF-8**, no BOM. (Encoding isn't explicitly documented by Wispr, but RFC 4180
  quoting, whitespace trimming, and both line endings are — UTF-8 is the safe choice.)
- RFC 4180 quoting so a term with a comma/quote stays in one cell and round-trips exactly.

**Two-column option (not used in MVP):** the Dictionary CSV also accepts an
optional 2nd column — `misheard phrase, correct replacement` — for corrections
(col 1 ≤ 60 chars, col 2 ≤ 4,000). A future "corrections" pack could map common
mis-recognitions to the right specialty term. The engine emits single-column
packs today; adding a 2nd column is a localized change.

**How a user imports (worth putting on the download page):** Wispr **desktop**
app → Settings → Experimental → toggle **Bulk import** on → Dictionary tab →
Import → drop the CSV → review (skipped rows are shown) → Import. Items sync
across devices. The constants live only in `wispr_export.py`; change them there
if the spec ever moves.

## The three tiers — organized by specialty, not by term type

The 1,000-row cap means the corpus can never be one download, so **the number of
files someone must import is the real cost of the product.** Clinicians think in
*specialties*, not term types — "Diseases file 7 of 24" is meaningless to a
cardiologist. So packs are cut three ways:

| Tier | Pack | Why |
|---|---|---|
| 1 | `Start Here.csv` | The one file worth importing if you do nothing else: every universal abbreviation + every Top-250 drug + famous eponyms. Diseases don't earn a slot — "pneumonia" dictates fine; what dictation butchers is abbreviations, drug names, and eponyms. |
| 2 | `specialty/<Name> N of M.csv` | The main event. 20 specialties, each capped at **3 files** so the "pick your specialty, import 1–3 files, done" promise holds. |
| 3 | `universal/`, `complete/` | Cross-cutting packs (Abbreviations, Eponyms, Top 250 Drugs) and the exhaustive type-based packs for completists. |

**Priority ordering.** Every pack is sorted by a `priority` score (curated
abbreviations 100 → Top-250 drugs 95 → eponyms 90 → MeSH preferred names 80 →
drugs 70/65 → ICD 60 → MeSH synonyms 50). This does real work: it decides *which*
3,000 of Neurology's 8,400 terms make the cap (the answer: preferred names and
drugs, not long-tail synonyms), and it means importing only part 1 still gets you
the best terms.

## Specialty mapping is derived, not guessed

`parsers/specialty.py` maps terms to specialties from signals the sources already
encode — all tree numbers verified empirically against `desc2026.xml`:

- **MeSH tree numbers** — `C14`→Cardiology, `C08`→Pulmonology, `F03`→Psychiatry.
  Non-obvious splits that had to be checked, not assumed:
  - MeSH 2026 **merged C13 into C12**, so urogenital splits by subtree:
    `C12.050.703`/`C12.050.351.500`→OB/GYN vs `C12.050.351.968`/`C12.200`/`C12.950`→Nephrology & Urology.
  - `C17.300`→Rheumatology (connective tissue) vs `C17.800`→Dermatology (skin).
  - `A09.246`→ENT (ear) vs `A09.371`→Ophthalmology (eye); `A05.360.319`→OB/GYN (female genitalia).
  - `E01.370.350`→Radiology (imaging) vs `E01.370.225`→Lab & Pathology.
- **ICD-10-CM chapters** — code letter → specialty (`I`→Cardiology, `J`→Pulmonology).
  Chapters **V–Y are dropped entirely**: they're external causes (places,
  activities — "mess hall", "on a golf course"), not clinical vocabulary. Z (admin
  encounters) likewise.
- **Curated subcategories** on abbreviations; **ClinCalc Top 250** therapeutic sections.

A term may carry **several** specialties (Stroke is Neurology *and* Cardiology).
That's deliberate — each specialty pack must be self-contained, so duplication
across packs is a feature.

## Pack naming = the navigation model

Because a category spans multiple files, **file names are the UI.** A user
jumps to the slice they want by filename:

```
Medications 1.csv      Diseases & Conditions 1.csv     Dr M Wordbank - All 001.csv
Medications 2.csv      Diseases & Conditions 2.csv     Dr M Wordbank - All 002.csv
Medications 3.csv      ...                              ...
```

- A category that fits in one file is unnumbered (`Anatomy.csv`); multi-file categories are numbered from 1.
- The `All` set is always zero-padded (`001`) so it sorts correctly.
- Future: **specialty** packs (Pediatrics, Cardiology…) in addition to term-type categories — this needs a term→specialty mapping (MeSH tree numbers are the likely path) and is not in the MVP.

## The step that decides whether this is useful: term extraction

Raw sources are different granularities. Drugs@FDA gives clean drug names.
**ICD-10-CM gives long diagnostic sentences** ("Type 2 diabetes mellitus with
diabetic chronic kidney disease") that are *not* good dictation vocabulary. The
value of the product depends on an extraction pass that turns raw records into
**single words + short specialty phrases** and drops sentence-length noise.

Current status: the demo keeps phrases whole (visible in the Diseases pack).
The extraction policy (max phrase length, tokenization, stop-phrase removal,
keeping medically-meaningful multiword terms like *myocardial infarction* while
dropping *…with diabetic chronic kidney disease*) is the next design task and
will live in `pipeline/` as a normalization stage between parsers and the master.

## Normalization policy (gentle by design)

Preserve medically meaningful capitalization, hyphens, Greek letters, and
punctuation. `sanitize_term` only strips/collapses whitespace and drops
empties/control chars. When uncertain, keep information rather than discard it.

## Reproducibility

`created_at` is stamped with the **source/build version**, never wall-clock
time, so a clean rebuild is byte-identical. Provenance (source, identifier,
version, license) rides on every master record and is never discarded.
