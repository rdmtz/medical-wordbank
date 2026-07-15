# /treasure/medical-wordbank-for-wispr — Dr. M's Super Duper Medical Wordbank

A **standalone, static** micro-site for Dr. M's Super Duper Medical Wordbank — a
free, open medical vocabulary (~44.7k specialty terms) you upload into **Wispr
Flow's** Dictionary so speech-to-text stops mangling clinical words. Live at
**https://staghorn.ai/treasure/medical-wordbank-for-wispr/**.

Its own brand (built from a Claude Design handoff), no backend, no build step, no
framework, no tracking — HTML + inline CSS + a little vanilla JS (the word
shuffler and the specialty picker). Google Fonts is the only external dependency.

This is an **independent project**. It shares exactly one thing with Staghorn:
the domain it is served on. Source, pipeline, licence and deploy all live in
**https://github.com/rdmtz/medical-wordbank**.

## ⚠️ This folder is GENERATED — do not hand-edit it

`index.html`, `packs/`, `master/` and `assets/` are all build output from
`pipeline/build_site.py`. Editing them works until the next build, which silently
overwrites your change. To change the page, edit the generator and re-run it — or
just `./deploy`, which rebuilds, gates and publishes in one step:

```sh
python3 pipeline/build_site.py   # regenerates this folder
./deploy                         # rebuild + sanity-gate + publish
```

The page's specialty list, filenames, term counts and hero stats are **injected
from `packs.json`**, not typed — so the page cannot drift out of sync with the
files it links to. That's the whole reason it's generated.

## Files

- `index.html` — the whole page (inline CSS + one inline script).
- `assets/` — 12 illustrations from the design handoff (Dr. M, the dogs, etc.).
- `packs/` — the downloadable Wispr dictionaries, in three tiers:
  - `starter-core.csv`, `starter-drugs.csv` — what everyone imports first
  - `specialty/<name>-N-of-M.csv` — 20 specialties, 1–3 files each (the main event)
  - `universal/` — Abbreviations, Eponyms, Top 250 Drugs
  - `complete/` — the exhaustive per-type packs
  - `wordbank-all-packs.zip` — all of the above
- `master/` — the "one big file" exports (`.txt`, `.json`, master `.csv`).
  **Not** Wispr-importable: far over the 1,000-row cap. For builders.
- `favicon.svg` — the Staghorn antler mark.

Every CSV obeys Wispr's import limits: **≤1,000 rows, ≤3 MB, ≤60 chars per term**,
single column, no header, UTF-8. Terms inside each pack are ordered by priority,
so importing only part 1 still gets the most valuable terms.

## No nginx config needed

Unlike `/treasure/POPper/` (which needs a case-insensitivity block in
`deploy/default.conf`), this slug is **all-lowercase**, so stock `location /` plus
the `index` directive serve it. Nothing to add.

## Licensing

The compilation is **CC BY 4.0**; the underlying terminologies (NLM MeSH, CDC,
CMS, FDA) are US-government public domain. Attribution, no-endorsement and
not-medical-advice notices live in the page footer. Full register:
[LICENSE](https://github.com/rdmtz/medical-wordbank/blob/main/LICENSE).
