# Design brief — Dr. M's Super Duper Medical Wordbank (download page)

## What this is

A free, open medical vocabulary for clinicians who dictate. ~54,000 terms — drugs,
diseases, anatomy, procedures, organisms, lab terms, abbreviations, eponyms —
compiled from US government sources (NLM MeSH, CDC, CMS, FDA). It ships as CSV
files you upload into **Wispr Flow's Dictionary** so speech-to-text stops
butchering specialty terminology ("pheochromocytoma," "Guillain-Barré,"
"metoprolol succinate").

It's a **Staghorn Treasure Chest** product with its own brand — same as POPper: a
standalone, self-contained static page, no backend, no build step. Playful name,
clinical audience.

**Who it's for:** med students, residents, and physicians who dictate notes. They
have a specialty (or are rotating through them). They are busy and impatient.

---

## The one constraint that drives the entire design

**Wispr Flow imports a maximum of 1,000 words per file.** Our corpus is 54,000
terms. So this can *never* be a single download. It is necessarily many files —
and **the number of files a person has to import is the real cost of this product.**

Importing is genuinely tedious. For each file:

> Wispr Flow desktop app → Settings → Experimental → toggle on **Bulk import** →
> Dictionary tab → Import → choose file → review → Import.

Repeat. Per file.

### So the page has exactly one job

**Get a person to the 2–5 files that are right for them, fast.**

It is not a file directory. It is not a database showcase. If someone lands on
this page and downloads the 4 correct files in under a minute, the design works.
If they land and see 58 files, we've failed.

---

## The organizing principle

Clinicians think in **specialties**, not in "term types." A cardiologist does not
want "Diseases, file 7 of 24" — they want *cardiac* terms.

So packs are organized primarily **by specialty**, and each specialty pack
contains everything for that specialty together: its diseases + drugs + anatomy +
procedures + abbreviations, in one pack.

---

## The three tiers — this IS the page hierarchy

### Tier 1 — "Start Here" · 1 file, ~1,000 terms
The single highest-yield file: the abbreviations, top-prescribed drugs, and common
conditions that dictation reliably gets wrong.

**This should dominate the page.** If a visitor does exactly one thing, it's
download this. Hero treatment — big, obvious, unmissable. Everything else is
secondary.

### Tier 2 — Specialty packs · 1–3 files each — *the main event*
The primary interaction of the page. **20 specialties, every one is 1–3 files.**
Someone finds theirs and is done.

> Cardiology · Pulmonology · Gastroenterology · Nephrology & Urology · Neurology ·
> Psychiatry · Endocrinology · Infectious Disease · Hematology & Oncology ·
> Rheumatology · Dermatology · OB/GYN · Pediatrics · Emergency Medicine ·
> Surgery · Orthopedics · Ophthalmology · ENT · Radiology · Lab & Pathology

Two notes vs. the earlier draft: **Nephrology and Urology are one pack** (the
source data merges them, and they're clinically adjacent), and
**Anesthesia/Critical Care is not its own pack** (its vocabulary lives in
Pulmonology/Emergency). So it's 20, not 22.

**Design need:** a fast way to find your specialty — a grid of cards, or a
filter/search. Each specialty needs to show:
- specialty name
- term count
- **how many files it is** ← this is the honest effort signal; don't hide it

### Tier 3 — Universal + Complete · quiet, further down
- **Universal packs** (useful to everyone regardless of specialty), 1 file each:
  Abbreviations · Eponyms · Top 250 Drugs
- **Complete type-based packs** for completists: Diseases (24 files),
  Medications (11), Procedures (8), Anatomy (6), Microbiology (5), Laboratory (2)
- **The master CSV** — one file, all ~54,341 terms *with* category, definitions,
  and provenance columns. This is the "everything" reference file for power users
  and other tools. **It is NOT Wispr-importable** (way over the 1,000 cap) — label
  that clearly so nobody tries.

These must be **findable but must not compete** with Tiers 1–2.

---

## The journey to design for

> Cardiologist lands → grabs **Start Here** (1 file) → finds **Cardiology**
> (2 files) → adds **Abbreviations** (1 file) → **4 files, done.**

Under a minute of decisions. That's the whole product.

---

## Content inventory — FINAL, real numbers

Corpus total: **53,573 terms → 106 pack files.** These packs are **built and
validated** — every file is ≤1,000 rows, ≤3 MB, single-column, no header.
**These counts are firm.** Design against them.

### Tier 1
| Pack | Terms | Files |
|---|--:|--:|
| **Start Here** | 1,000 | **1** |

### Tier 2 — specialty (every one is 1–3 files)
| Pack | Terms | Files | | Pack | Terms | Files |
|---|--:|--:|---|---|--:|--:|
| Neurology | 3,000 | 3 | | Dermatology | 1,525 | 2 |
| Endocrinology | 3,000 | 3 | | Emergency Medicine | 1,421 | 2 |
| Infectious Disease | 3,000 | 3 | | Nephrology & Urology | 1,395 | 2 |
| Hematology & Oncology | 3,000 | 3 | | Psychiatry | 1,153 | 2 |
| Pediatrics | 3,000 | 3 | | Pulmonology | 1,075 | 2 |
| Orthopedics | 2,615 | 3 | | OB/GYN | 885 | 1 |
| Cardiology | 2,274 | 3 | | Radiology | 779 | 1 |
| Surgery | 1,701 | 2 | | Lab & Pathology | 754 | 1 |
| Rheumatology | 1,633 | 2 | | | | |
| Ophthalmology | 1,633 | 2 | | | | |
| ENT | 1,621 | 2 | | | | |
| Gastroenterology | 1,555 | 2 | | | | |

### Tier 3 — universal (1 file each)
| Pack | Terms | Files |
|---|--:|--:|
| Eponyms | 766 | 1 |
| Abbreviations | 762 | 1 |
| Top 250 Drugs | 526 | 1 |

### Tier 3 — complete (the completist path; de-emphasize)
| Pack | Terms | Files |
|---|--:|--:|
| Diseases & Conditions | 23,099 | 24 |
| Medications | 10,384 | 11 |
| Procedures | 7,181 | 8 |
| Anatomy | 5,647 | 6 |
| Microbiology | 4,255 | 5 |
| Laboratory | 1,435 | 2 |

Plus the **master CSV** (53,573 terms, ~6.5 MB, with definitions + provenance) —
reference only, **not Wispr-importable**.

### Sample terms (real, for pack cards / previews)

> **Start Here** — NaCl, Elavil, Lunesta, Accutane, BID, PRN, HEENT, Bell palsy
> **Cardiology** — Tricor, benazepril, Aorta, Endocarditis, Gastric Artery
> **Neurology** — morphine, Aphonia, Dysphonia, Hyperacusis, Down syndrome
> **Infectious Disease** — azithromycin, Exophiala, Candida albicans, Cryptococcus
> **Gastroenterology** — Bentyl, Meckel diverticulum, Cholangitis, Biliary Dyskinesia
> **Ophthalmology** — Meibomian gland, Scleritis, Vitreous Body, Stargardt Disease
> **Psychiatry** — Seroquel, ECT, MDD, Sleep Deprivation, Masochism
> **Radiology** — ERCP, Lymphography, Diffusion Magnetic Resonance Imaging

### File naming & layout (what the links point at)

Files are self-describing, so the count is obvious before you start:

```
Start Here.csv
specialty/Cardiology 1 of 3.csv     specialty/OB-GYN.csv      ← single-file packs are unnumbered
universal/Abbreviations.csv
complete/Diseases & Conditions 7 of 24.csv
packs.json                          ← machine-readable index of every pack + file
```

**`packs.json`** ships alongside the CSVs and lists every tier → pack → files
(with term counts and hrefs). If the page wants to render the download lists from
data instead of hardcoded markup, use that.

---

## Things the page must also do

1. **Import instructions — first-class, not a footnote.** Bulk import is hidden
   behind Settings → Experimental → "Bulk import," and it's **desktop-only**.
   People will absolutely fail without being told. Needs clear numbered steps.
2. **Answer "what's actually in this?"** Each pack needs a peek — a handful of
   sample terms — so people trust it before spending effort importing.
3. **Trust / provenance.** Say where the data comes from (NLM MeSH, CDC, CMS,
   FDA) and that it's free and openly licensed. This is the credibility of the
   whole product.
4. **Set expectations honestly.** For dictation, *more is not better* — importing
   everything can actually degrade recognition. The page should gently steer
   people to the curated tiers rather than brag about the full 58 files.

---

## Tone & constraints

- **Its own brand**, like POPper — does not need to follow the main Staghorn
  green. "Super Duper" is playful; the design can have real personality.
- **But** the audience is clinical and busy. Personality lives in the framing and
  the chrome; the actual download UX should be ruthlessly clear. Clarity beats
  cleverness at the buttons.
- **Static HTML, no backend, no build step.** Files are plain CSVs served from
  the same folder — downloads are just links.
- **Desktop-first** is fine here (Wispr bulk import is desktop-only), but the page
  will still get opened on phones — don't break there.

---

## What NOT to do

- ❌ Don't lead with the Complete/All packs. 55+ files is the least useful and most
  intimidating thing we have.
- ❌ Don't present a flat list of 58 files.
- ❌ Don't bury the specialty picker in a dropdown below the fold — it's the main event.
- ❌ Don't hide the import instructions.
- ❌ Don't imply the master CSV can be imported into Wispr.

---

## Optional, worth considering

Given how tedious multi-file importing is, a client-side **"✓ imported" checklist**
(remembered in localStorage) would let someone track which packs they've already
done. Genuinely useful here — but only if it doesn't complicate the page. Your call.
