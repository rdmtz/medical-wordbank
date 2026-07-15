"""Shared term-extraction for machine-assembled clinical strings.

ICD-10-CM descriptions and ICD-10-PCS titles are long sentences built from a
fixed vocabulary ("Type 2 diabetes mellitus with diabetic chronic kidney
disease", "Bypass Cerebral Ventricle to Nasopharynx with Autologous Tissue
Substitute, Open Approach"). Imported whole they are useless (and over Wispr's
60-char cap). This module reduces them to good dictation vocabulary: single
medical words + short phrases (<= ~4 tokens), dropping administrative tails and
connective boilerplate.

Design bias is **precision over recall** -- a clean, trustworthy list beats a
big noisy one. Casing is preserved from the source (ICD/MeSH are already
sentence/proper case), so organisms and eponyms keep their capitals.
"""

from __future__ import annotations

import re

# Connective / preposition boundaries a clinical phrase is split on. Splitting
# here turns "cholera due to Vibrio cholerae" into "cholera" + "Vibrio cholerae".
_CONNECTIVES = re.compile(
    r",|;|:|\(|\)|\[|\]|/|"
    r"\bwith(?:out)?\b|\bdue to\b|\bin\b|\bof\b|\band\b|\bor\b|\bon\b|"
    r"\bfrom\b|\bto\b|\bassociated\b|\bco-occurrent\b|\bfollowing\b|"
    r"\bsecondary\b|\bwithout mention\b|\bunspecified\b",
    re.IGNORECASE,
)

# Function / modifier words stripped from segment edges and used to reject
# all-boilerplate segments. NOT dropped mid-phrase (so "acellular pertussis"
# and "left main coronary artery" survive).
_STOPWORDS = {
    "the", "a", "an", "with", "without", "due", "to", "in", "of", "and", "or",
    "on", "from", "by", "as", "at", "for", "unspecified", "specified", "other",
    "nec", "nos", "not", "elsewhere", "classified", "otherwise", "initial",
    "subsequent", "encounter", "sequela", "sequelae", "type", "stage", "grade",
    "acute", "chronic", "acute", "recurrent", "primary", "secondary", "site",
    "region", "part", "portion", "status", "history", "personal", "family",
    "screening", "examination", "counseling", "observation", "supervision",
    "certain", "conditions", "condition", "unspec", "oth", "mention",
    "following", "associated", "underlying", "current", "old", "healed",
    "involvement", "manifestation", "manifestations", "without mention",
    "mention", "level", "episode", "care", "presence",
}

# Laterality / encounter words removed anywhere in a phrase (they multiply the
# same anatomy/disease into near-duplicates and add no dictation value).
_LATERALITY = {
    "right", "left", "bilateral", "unilateral", "upper", "lower",
}

# Single-token results too generic to be worth a dictionary row on their own
# (they are real English the recognizer already knows). Kept inside phrases.
_DROP_SINGLE = {
    "disease", "diseases", "disorder", "disorders", "syndrome", "syndromes",
    "infection", "infections", "injury", "injuries", "condition", "conditions",
    "finding", "findings", "abnormal", "abnormality", "complication",
    "complications", "poisoning", "adverse", "effect", "effects", "reaction",
    "pain", "acute", "chronic", "disease", "lesion", "lesions", "mass",
    "history", "encounter", "vaccine", "vaccination", "approach", "procedure",
    "device", "substitute", "tissue", "artificial", "opening", "natural",
    "bypass", "drainage", "removal", "insertion",
    # generic non-terms flagged by the QA audit
    "brace", "hygiene", "technique", "techniques", "filtering", "clustering",
    "physiognomy", "milk", "sputum", "testicle", "sprain", "fistula",
    "conjugated", "recombinant", "particle", "nanoparticle", "oligosaccharide",
    "myxedematous", "predominantly", "structurally", "uninfected", "filtration",
}

# Whole-term junk (lowercased) the audit flagged: research/admin/anthropometry
# phrases with no dictation value.
_REJECT_EXACT = {
    "physical exam", "hearing test", "vision test", "pain intensity",
    "genetic screening", "physical fitness testing", "normal value",
    "preliminary data", "treatment delay", "lost to follow-up",
    "time-to-treatment", "theoretical models", "positive surgical margin",
    "atypical squamous cell", "pregnancy related", "postprocedural states",
    "body shapes", "body fat patterning", "waist circumference",
    "pinch strength", "sagittal abdominal diameter", "quetelet index",
    "medical air", "caregiver admin", "in plastic container",
    "preservative free", "sulfite free",
    # over-generic organism umbrella terms (recognizer already knows these)
    "bacteria", "bacterium", "virus", "viruses", "dna virus", "rna virus",
    "tumor virus", "frog virus", "coryneform group", "group", "single", "third",
    "incompetence", "tetralogy", "mixed infection",
}

# Research / study-design tails -> not clinical dictation vocabulary. Deliberately
# excludes Score/Scale/Index/Test (those are real clinical instruments doctors say).
_RESEARCH_SUFFIX = re.compile(
    r"\b(analysis|analyses|curve|curves|study|studies|method|methods|"
    r"model|models|matrix|automata|algorithm|statistics|theorem)$",
    re.IGNORECASE,
)

_HAS_LETTER = re.compile(r"[A-Za-z]")


def _strip_edges(tokens: list[str]) -> list[str]:
    lo, hi = 0, len(tokens)
    while lo < hi and tokens[lo].lower().strip(".") in _STOPWORDS:
        lo += 1
    while hi > lo and tokens[hi - 1].lower().strip(".") in _STOPWORDS:
        hi -= 1
    return tokens[lo:hi]


def extract_terms(
    description: str,
    *,
    max_tokens: int = 4,
    drop_laterality: bool = True,
) -> list[str]:
    """Extract dictation-quality terms from one clinical description.

    Returns short phrases (1..max_tokens tokens) with boilerplate stripped and
    over-generic single words removed. Order-preserving, may repeat across
    calls (dedupe happens downstream).
    """
    if not description:
        return []
    out: list[str] = []
    for raw_seg in _CONNECTIVES.split(description):
        if not raw_seg or not raw_seg.strip():
            continue
        tokens = raw_seg.split()
        if drop_laterality:
            tokens = [t for t in tokens if t.lower() not in _LATERALITY]
        tokens = _strip_edges(tokens)
        if not (1 <= len(tokens) <= max_tokens):
            continue
        # reject segments that are entirely stop/numeric/no-letter tokens
        if all(t.lower().strip(".") in _STOPWORDS for t in tokens):
            continue
        if not any(_HAS_LETTER.search(t) for t in tokens):
            continue
        phrase = " ".join(tokens).strip(" -")
        if not phrase:
            continue
        # drop a bare over-generic single word, but keep it inside a phrase
        if len(tokens) == 1 and phrase.lower().strip(".") in _DROP_SINGLE:
            continue
        # require a "medical-looking" token: length >= 4 letters or has a capital
        # past position 0 (organism/eponym) -- filters stray 1-3 letter cruft
        if len(tokens) == 1 and len(phrase) < 4 and phrase.islower():
            continue
        out.append(phrase)
    return out


# ---------------------------------------------------------------------------
# Shared normalization primitives (consumed by pipeline/normalize.py after all
# parsers run). Kept here so every source is cleaned by one consistent set of
# rules. Precision-first: when unsure, keep the term.
# ---------------------------------------------------------------------------

_PARENS = re.compile(r"\s*\([^)]*\)")
_LEADING_PUNCT = re.compile(r"^[\s\-–—•|]+")
_GLUED_UPPER = re.compile(r"^[A-Z]{1,3}\s+[A-Z]{1,3}$")
_DOSE_ONLY = re.compile(r"^\d*\.?\d+\s*(ml|mcg|mg|meq|g|kg|iu|units?|%)?$", re.IGNORECASE)
_SEROTYPE = re.compile(r"^[A-Z]?\d{3,4}$")  # 3-4 digits (D614); spares B12/T12
_SEROGROUP = re.compile(r"^(W-\d+|H\d|D\d{3})$")

# Safe plural->singular suffix maps (no false positives on medical terms).
# Plain trailing -s is handled data-drivenly (only collapsed when the singular
# already exists), never blindly -- so Measles/Herpes/Mumps/Ascites survive.
_PLURAL_MAP = (
    ("itides", "itis"), ("oses", "osis"), ("mata", "ma"),
    ("graphies", "graphy"), ("oscopies", "oscopy"), ("itis", "itis"),
)


def strip_parens(term: str) -> str:
    return " ".join(_PARENS.sub("", term).split()).strip()


def reject_term(term: str) -> bool:
    """True if this string is not a real dictation term worth shipping."""
    t = term.strip()
    if not t:
        return True
    if not re.search(r"[A-Za-z]", t):          # no letters at all
        return True
    if re.fullmatch(r"[A-Za-z]{1,2}", t):      # 1-2 bare letters (OH, DT, IG)
        return True
    if _DOSE_ONLY.fullmatch(t):                # "5 mcg", "0.8 mL", "21"
        return True
    if _SEROTYPE.fullmatch(t) or _SEROGROUP.fullmatch(t):  # D614, W-135, H5
        return True
    if _LEADING_PUNCT.match(t):                # "- IM", leading bullet/dash
        return True
    if _GLUED_UPPER.fullmatch(t):              # "IG IM"
        return True
    if t.lower() in _REJECT_EXACT:
        return True
    if _RESEARCH_SUFFIX.search(t):             # "... Analysis", "... Model"
        return True
    return False


def singularize(term: str) -> str:
    """Apply only the safe suffix maps to the head/last token."""
    toks = term.split()
    if not toks:
        return term
    last = toks[-1]
    low = last.lower()
    for a, b in _PLURAL_MAP:
        if a != b and low.endswith(a) and len(low) > len(a) + 1:
            toks[-1] = last[: -len(a)] + b
            return " ".join(toks)
    if low.endswith("ies") and len(low) > 4:   # atrophies -> atrophy
        toks[-1] = last[:-3] + "y"
        return " ".join(toks)
    return term


def dedupe_key(term: str) -> str:
    """Canonical key: lowercase, parens/hyphens/space-normalized, safe-singular."""
    t = strip_parens(term).lower().replace("-", " ")
    t = " ".join(t.split())
    return singularize(t)


# Scientific-name suffixes whose trailing 's' is part of the SINGULAR (genus,
# order, family names). MeSH ships variants like both "Ctenomyces" and
# "Ctenomyce"; treating the -s form as a plural wrongly drops the correct genus.
_TAXONOMIC = re.compile(r"(yces|oides|ales|aceae|ineae|[a-rt-z]eae|viridae|virales)$", re.IGNORECASE)


def singular_candidates(term: str) -> set[str]:
    """Possible singular surfaces of a plural, for data-driven plural dedupe.

    Generates several candidates rather than guessing one; the caller only drops
    the plural if a candidate ACTUALLY EXISTS elsewhere in the corpus, so
    over-generation is harmless. That self-protection is why we don't special-
    case Latin/Greek singulars (pancreas, herpes, ascites) — their fabricated
    "singulars" simply never match, so they're never dropped.
    """
    b = strip_parens(term).strip()
    low = b.lower()
    last = low.split()[-1] if low.split() else low
    if _TAXONOMIC.search(last):     # never plural-dedupe a genus/order/family name
        return set()
    cands: set[str] = set()
    if low.endswith("ies") and len(b) > 4:
        cands.add(b[:-3] + "y")        # atrophies -> atrophy
    if low.endswith("es") and len(b) > 4:
        cands.add(b[:-2])              # abscesses -> abscess, boxes -> box
    if low.endswith("s") and not low.endswith("ss") and len(b) > 3:
        cands.add(b[:-1])              # syndromes -> syndrome, leukemias -> leukemia
    return cands
