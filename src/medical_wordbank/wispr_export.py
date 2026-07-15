"""Wispr Flow dictionary-pack exporter.

Wispr Flow's *Dictionary* bulk import accepts a CSV that is deliberately
minimal: **one column, no header row, one term per line, UTF-8**. Its import
has two hard caps we must never exceed:

* ``MAX_ROWS`` -- 1,000 items per file
* ``MAX_BYTES`` -- 3 MB per file

Because a real specialty corpus is tens of thousands of terms, a category never
fits in one file. This module turns any list of terms into a set of
import-ready "packs" -- ``Medications 1.csv``, ``Medications 2.csv`` -- each
within both caps, so a user can import a whole category (or jump straight to the
slice they want) file by file.

This is intentionally dependency-free (Python stdlib only): the export contract
is the load-bearing part of the product, so it stays small, pure, and trivially
testable. Snippets (which Wispr imports as JSON) are explicitly out of scope.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Iterable

# Wispr Flow Dictionary bulk-import limits.
#
# MAX_ROWS / MAX_BYTES are enforced per output file; whichever binds first
# starts a new file. MAX_TERM_CHARS is a per-term limit: Wispr's importer
# *silently skips* any word/phrase longer than 60 characters, so an over-length
# term is dropped from the pack (and reported, never silently) rather than
# written into a file where it would vanish on import.
#
# Verified against Wispr's official docs (docs.wisprflow.ai) 2026-07: 1,000
# rows/file, 3 MB/file, no header, RFC 4180 quoting, case-insensitive de-dupe
# keeping the first occurrence, column 1 (word/phrase) capped at 60 chars. Wispr
# also supports an optional 2nd "correction" column (misheard → replacement);
# we emit single-column packs only.
MAX_ROWS = 1000
MAX_BYTES = 3 * 1024 * 1024  # 3 MB
MAX_TERM_CHARS = 60

# Control characters (except none -- terms are single-line) get a term dropped
# rather than silently corrupting a CSV cell.
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_term(term: str) -> str | None:
    """Normalize one term for a dictionary pack, or ``None`` to drop it.

    Deliberately gentle -- medically meaningful capitalization, hyphens, Greek
    letters, and punctuation are preserved (see the project's normalization
    policy). We only:

    * coerce to ``str`` and strip leading/trailing whitespace,
    * collapse internal whitespace runs to single spaces (a stray tab/newline
      from a source file would otherwise split or break the CSV row),
    * drop empties and anything containing control characters.
    """
    if term is None:
        return None
    s = str(term).replace("\r", " ").replace("\n", " ").replace("\t", " ")
    s = re.sub(r" {2,}", " ", s).strip()
    if not s:
        return None
    if _CONTROL_RE.search(s):
        return None
    return s


def dedupe(terms: Iterable[str], *, case_insensitive: bool = False) -> list[str]:
    """Order-preserving de-duplication.

    Default is exact-string dedupe so that medically distinct casings survive
    (e.g. ``pН`` styling, ``mmHg``). ``case_insensitive`` collapses casings,
    keeping the first spelling seen.
    """
    seen: set[str] = set()
    out: list[str] = []
    for t in terms:
        key = t.lower() if case_insensitive else t
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
    return out


def normalize_terms(
    terms: Iterable[str],
    *,
    case_insensitive_dedupe: bool = True,
    max_term_chars: int = MAX_TERM_CHARS,
) -> tuple[list[str], list[str]]:
    """Prepare terms for a Wispr pack: sanitize, dedupe, split off over-length.

    Returns ``(kept, dropped_over_length)``. ``kept`` is the import-ready list;
    ``dropped_over_length`` are terms longer than ``max_term_chars`` that Wispr
    would silently skip -- returned so callers can report them instead of losing
    them quietly. De-dupe defaults to case-insensitive to match Wispr's own
    importer (keep first), so the 1,000-row budget isn't spent on casing dupes.
    """
    cleaned = [s for s in (sanitize_term(t) for t in terms) if s is not None]
    cleaned = dedupe(cleaned, case_insensitive=case_insensitive_dedupe)
    kept = [t for t in cleaned if len(t) <= max_term_chars]
    dropped = [t for t in cleaned if len(t) > max_term_chars]
    return kept, dropped


def _csv_line_bytes(term: str) -> int:
    """Exact UTF-8 byte length of the CSV line this term produces.

    Uses the same writer/quoting rules as the real output so the byte budget is
    accurate to the last character (quotes, escaped quotes, CRLF and all).
    """
    buf = io.StringIO()
    csv.writer(buf, quoting=csv.QUOTE_MINIMAL).writerow([term])
    return len(buf.getvalue().encode("utf-8"))


def chunk(
    terms: Iterable[str],
    *,
    max_rows: int = MAX_ROWS,
    max_bytes: int = MAX_BYTES,
) -> list[list[str]]:
    """Split terms into pack-sized batches honouring *both* caps.

    A new batch starts whenever adding the next term would exceed ``max_rows``
    or ``max_bytes`` for the current file. Terms are assumed pre-sanitized and
    de-duplicated.
    """
    batches: list[list[str]] = []
    current: list[str] = []
    current_bytes = 0
    for t in terms:
        line_bytes = _csv_line_bytes(t)
        would_overflow = (
            len(current) >= max_rows or current_bytes + line_bytes > max_bytes
        )
        if current and would_overflow:
            batches.append(current)
            current = []
            current_bytes = 0
        current.append(t)
        current_bytes += line_bytes
    if current:
        batches.append(current)
    return batches


def _pack_filename(base_name: str, index: int, total: int, *, always_number: bool) -> str:
    """``Medications 1.csv`` when multiple parts; ``Medications.csv`` for one.

    Numbering the parts is what lets someone jump to just the slice they want.
    Set ``always_number`` to force ``Base 1.csv`` even for a single part.
    """
    if total > 1 or always_number:
        return f"{base_name} {index}.csv"
    return f"{base_name}.csv"


def write_wispr_packs(
    terms: Iterable[str],
    base_name: str,
    out_dir: str | Path,
    *,
    max_rows: int = MAX_ROWS,
    max_bytes: int = MAX_BYTES,
    max_term_chars: int = MAX_TERM_CHARS,
    case_insensitive_dedupe: bool = True,
    always_number: bool = False,
) -> list[Path]:
    """Write import-ready Wispr dictionary CSVs for one category.

    Full flow: sanitize -> dedupe -> drop over-length -> chunk -> write. Each
    file is a single column, no header, UTF-8, one term per line, RFC 4180
    quoted (so terms containing commas or quotes stay in one cell), within both
    per-file caps, and free of terms Wispr would skip for exceeding
    ``max_term_chars``.

    Returns the list of written file paths in order. To also see which terms
    were dropped for length, call :func:`normalize_terms` directly.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    kept, _dropped = normalize_terms(
        terms,
        case_insensitive_dedupe=case_insensitive_dedupe,
        max_term_chars=max_term_chars,
    )
    batches = chunk(kept, max_rows=max_rows, max_bytes=max_bytes)

    written: list[Path] = []
    total = len(batches)
    for i, batch in enumerate(batches, start=1):
        fname = _pack_filename(base_name, i, total, always_number=always_number)
        fpath = out_dir / fname
        # newline="" per the csv module contract; utf-8 with no BOM (Wispr wants
        # plain UTF-8, and a BOM can leak into the first imported term).
        with open(fpath, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh, quoting=csv.QUOTE_MINIMAL)
            for term in batch:
                writer.writerow([term])
        written.append(fpath)
    return written


def write_pack_file(terms: Iterable[str], path: str | Path) -> Path:
    """Write ONE pack file verbatim (caller owns chunking + naming).

    Used when the filename encodes position ("Cardiology 2 of 3.csv"), which the
    caller can only know after chunking. Terms must already be normalized.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, quoting=csv.QUOTE_MINIMAL)
        for term in terms:
            writer.writerow([term])
    return path


def read_pack(path: str | Path) -> list[str]:
    """Read a written pack back to its list of terms (round-trip helper/tests)."""
    with open(path, newline="", encoding="utf-8") as fh:
        return [row[0] for row in csv.reader(fh) if row]
