"""Orchestration layer for BibTeX auto-correction.

Provides two entry points:
- apply_corrections()   – headless CLI prompt (Y/n)
- review_corrections()  – interactive tkinter review GUI
"""

from .changes import (
    apply_changes,
    collect_changes,
    default_output_path,
    extract_metadata,
    get_raw_entries,
    group_by_entry,
)
from .review_gui import run_review


def apply_corrections(bib_path: str, results: list[dict]) -> str | None:
    """CLI fallback: print proposed changes and prompt Y/n."""
    changes = collect_changes(bib_path, results)
    if not changes:
        print("\nNo corrections to apply.")
        return None

    print(f"\n{'=' * 50}\nPROPOSED CHANGES\n{'=' * 50}")
    for c in changes:
        if c.is_add:
            print(f'  [{c.key}]  + {c.field} = "{c.new[:70]}"')
        else:
            print(f'  [{c.key}]  {c.field}: "{(c.old or "")[:50]}"  →  "{c.new[:50]}"')
    print(f"{'=' * 50}")
    print(
        f"  {len(changes)} change(s) across "
        f"{len({c.key for c in changes})} entry/entries."
    )

    answer = input("\n  Apply? [Y/n] ").strip().lower()
    if answer not in ("", "y", "yes"):
        print("  Skipped.")
        return None

    return apply_changes(bib_path, changes)


def review_corrections(bib_path: str, results: list[dict]) -> str | None:
    """Open interactive tkinter review window and apply accepted changes."""
    changes = collect_changes(bib_path, results)
    if not changes:
        print("\nNo corrections to apply.")
        return None

    grouped = group_by_entry(changes)
    metadata = extract_metadata(results)
    raw_entries = get_raw_entries(bib_path)
    default_out = default_output_path(bib_path)

    review = run_review(grouped, metadata, raw_entries, default_out)
    if not review:
        print("  Review cancelled.")
        return None

    return apply_changes(bib_path, review.changes, review.output_path)
