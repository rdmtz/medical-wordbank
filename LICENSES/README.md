# License register

Every source that contributes terms to the open exports is recorded here with
its license and redistribution basis, verified 2026-07-14 (live URL + adversarial
license review). A source whose raw term strings cannot be freely redistributed
is **excluded from the open exports** and kept isolated.

We redistribute only **vocabulary strings** (words + short phrases) — never
codes, code↔term mappings, hierarchies, definitions, or database structure.
That narrow scope is what keeps the public-domain sources cleanly shippable.

## Open — ship freely (US-gov public domain / CC0)

| Source | Version | License | Redistribute strings? | Basis |
|---|---|---|---|---|
| Drugs@FDA (Products.txt) | daily | Public Domain (US Gov) | ✅ yes | 17 U.S.C. §105; no click-through |
| ICD-10-CM descriptions | FY2026 | Public Domain (US Gov) | ✅ yes | CDC/NCHS + CMS federal work; UMLS restriction level 0 |
| ICD-10-PCS codes | FY2026 | Public Domain (US Gov) | ✅ yes | CMS federal work; UMLS restriction level 0 |
| CDC CVX / MVX | rolling | Public Domain (US Gov) | ✅ yes | CDC NCIRD federal work; restriction level 0 |
| CMS HCPCS **Level II** | quarterly | Public Domain (US Gov) | ✅ yes | CMS-authored. **Exclude Level I / CPT (AMA © )** |
| MeSH (desc + supp) | 2026 | Public Domain (US NLM) | ✅ yes | Federal work; attribution "Courtesy of the U.S. NLM" requested |
| openFDA (NDC/Drugs@FDA JSON) | weekly | CC0 1.0 | ✅ yes | Explicit CC0 dedication |

Attribution for the public-domain sources is courteous, not legally required
(MeSH asks for a one-line NLM credit). The compilation ships an ACKNOWLEDGEMENTS
note crediting NLM / CDC / CMS / FDA regardless.

## Conditional — ship only if conditions are met

| Source | License | Condition to satisfy | Decision |
|---|---|---|---|
| RxNorm (Prescribable subset) | Public-domain subset + RxNorm ToS | attribution + "keep current or disclaim staleness" | usable later; easy conditions |
| SPECIALIST Lexicon (LVG) | BSD-3-style US-Gov | must ship the SPECIALIST NLP Tools terms text + attribution (release # + date) | usable later; lower priority |

## Excluded — never ship term strings (internal reference only)

| Source | Why | Use |
|---|---|---|
| **LOINC** | License requires every extracted term stay associated with its LOINC identifier; a bare word list is non-compliant | get lab terms from MeSH/ICD instead |
| **SNOMED CT** | Affiliate License forbids extracting a substantial portion into an open list; UTS-login gated | internal gap-analysis only |

## Our own output license

**CC BY 4.0** — see [`../LICENSE`](../LICENSE). The compilation (the word list,
its categories, specialty mapping, curation, and the pipeline code) is licensed
Creative Commons Attribution 4.0: free to share and adapt, including
commercially, with credit to *Dr. M's Super Duper Medical Wordbank* by Staghorn.

This is kept **separate from the per-source bases above**: the underlying US-gov
terminologies remain public domain and are not ours to license. CC BY 4.0 covers
our compilation only, not the underlying facts. The excluded/conditional sources
(LOINC, SNOMED CT) don't touch this decision — their strings never enter the open
exports.
