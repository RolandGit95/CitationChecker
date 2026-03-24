"""
DOI API Checker – repairs BibTeX metadata by fetching authoritative
entries from doi.org.  Shows a GUI for file selection and interactive
review of proposed corrections before writing the output file.

Usage:
    python doi_api_caller.py [references.bib] [--no-gui]
"""

import argparse
import time

import bibtexparser
import requests
from bibtexparser.bparser import BibTexParser

from checker.changes import (
    Change,
    apply_changes,
    default_output_path,
    get_raw_entries,
    group_by_entry,
)
from checker.config import _PROTECTED_FIELDS
from checker.review_gui import run_doi_start_dialog, run_review

# ── DOI fetch ────────────────────────────────────────────────────────────────


def fetch_bibtex_by_doi(doi: str) -> str | None:
    """Fetch clean BibTeX from doi.org."""
    url = f"https://doi.org/{doi}"
    headers = {"Accept": "application/x-bibtex"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            return response.text
        print(f"  [!] Failed to fetch DOI {doi}: HTTP {response.status_code}")
        return None
    except Exception as e:
        print(f"  [!] Error fetching DOI {doi}: {e}")
        return None


# ── comparison logic ─────────────────────────────────────────────────────────

_SKIP_FIELDS = _PROTECTED_FIELDS | {
    "file",
    "abstract",
    "keywords",
    "langid",
    "annotation",
    "addendum",
    "comment",
    "owner",
    "timestamp",
    "groups",
    "author+an",
}


def _compare_entries(original: dict, clean: dict, entry_key: str) -> list[Change]:
    """Compare an original entry with a DOI-fetched clean entry and return changes."""
    changes: list[Change] = []
    for field, new_val in clean.items():
        if field.upper() in {f.upper() for f in _SKIP_FIELDS}:
            continue
        new_val = str(new_val).strip()
        if not new_val:
            continue
        old_val = original.get(field) or original.get(field.lower())
        if old_val is not None:
            old_val = str(old_val).strip()
            if old_val != new_val:
                changes.append(Change(entry_key, field, old_val, new_val, False))
        else:
            changes.append(Change(entry_key, field, None, new_val, True))
    return changes


# ── main repair logic ────────────────────────────────────────────────────────


def repair_bib(
    bib_path: str, delay: float = 0.5
) -> tuple[list[Change], dict[str, dict]]:
    """Fetch DOI data for all entries and return (changes, metadata)."""
    print(f"Loading: {bib_path} …")
    with open(bib_path, encoding="utf-8") as f:
        parser = BibTexParser(common_strings=True)
        bib_database = bibtexparser.load(f, parser=parser)

    entries = bib_database.entries
    total = len(entries)
    all_changes: list[Change] = []
    metadata: dict[str, dict] = {}

    for idx, entry in enumerate(entries):
        entry_key = entry.get("ID", "unknown")
        doi = entry.get("doi")

        if not doi:
            print(f"  [{idx + 1}/{total}] {entry_key}: no DOI — skipped")
            continue

        print(f"  [{idx + 1}/{total}] {entry_key} (DOI: {doi}) …", end=" ")
        clean_bibtex_str = fetch_bibtex_by_doi(doi)

        if clean_bibtex_str:
            clean_db = bibtexparser.loads(clean_bibtex_str)
            if clean_db.entries:
                clean_entry = clean_db.entries[0]
                changes = _compare_entries(entry, clean_entry, entry_key)
                all_changes.extend(changes)
                metadata[entry_key] = {
                    "confidence": "high",
                    "source": f"doi.org ({doi})",
                    "notes": f"{len(changes)} field(s) differ" if changes else "",
                }
                print(f"{len(changes)} change(s)")
            else:
                metadata[entry_key] = {
                    "confidence": "",
                    "source": f"doi.org ({doi})",
                    "notes": "API returned empty data",
                }
                print("empty response")
        else:
            metadata[entry_key] = {
                "confidence": "",
                "source": f"doi.org ({doi})",
                "notes": "fetch failed",
            }
            print("failed")

        if idx < total - 1:
            time.sleep(delay)

    print(
        f"\nDone. {len(all_changes)} change(s) across "
        f"{len({c.key for c in all_changes})} entry/entries.\n"
    )
    return all_changes, metadata


# ── CLI ──────────────────────────────────────────────────────────────────────


def main() -> None:
    p = argparse.ArgumentParser(description="Repair BibTeX via DOI API lookups.")
    p.add_argument("bibfile", nargs="?", default="", help="Path to the .bib file")
    p.add_argument(
        "--delay",
        type=float,
        default=0.5,
        help="Seconds between API requests (default: 0.5)",
    )
    p.add_argument(
        "--no-gui",
        action="store_true",
        help="Use text-based Y/n prompt instead of the review GUI",
    )
    args = p.parse_args()

    delay = args.delay

    # GUI start dialog (unless --no-gui)
    if not args.no_gui:
        cfg = run_doi_start_dialog(args.bibfile, default_delay=delay)
        if cfg is None:
            print("Cancelled.")
            return
        bib_path = cfg.bib_path
        delay = cfg.delay
    else:
        bib_path = args.bibfile
        if not bib_path:
            p.error("bibfile is required when using --no-gui")

    all_changes, metadata = repair_bib(bib_path, delay=delay)

    if not all_changes:
        print("No corrections to apply.")
        return

    if args.no_gui:
        # CLI fallback
        print(f"\n{'=' * 50}\nPROPOSED CHANGES\n{'=' * 50}")
        for c in all_changes:
            if c.is_add:
                print(f'  [{c.key}]  + {c.field} = "{c.new[:70]}"')
            else:
                print(
                    f'  [{c.key}]  {c.field}: "{(c.old or "")[:50]}"  →  "{c.new[:50]}"'
                )
        print(f"{'=' * 50}")
        answer = input("\n  Apply? [Y/n] ").strip().lower()
        if answer not in ("", "y", "yes"):
            print("  Skipped.")
            return
        apply_changes(bib_path, all_changes)
    else:
        # GUI review
        grouped = group_by_entry(all_changes)
        raw_entries = get_raw_entries(bib_path)
        default_out = default_output_path(bib_path)

        review = run_review(grouped, metadata, raw_entries, default_out)
        if not review:
            print("  Review cancelled.")
            return
        apply_changes(bib_path, review.changes, review.output_path)


if __name__ == "__main__":
    main()
