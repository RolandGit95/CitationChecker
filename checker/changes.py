"""Change data model, collection, and BibTeX apply logic.

Pure data / logic layer — no GUI, no user prompts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import bibtexparser

from .config import _FIELD_ALIASES, _PROTECTED_FIELDS, resolve_field

# ── data model ───────────────────────────────────────────────────────────────


@dataclass
class Change:
    key: str
    field: str
    old: str | None
    new: str
    is_add: bool


# ── collection ───────────────────────────────────────────────────────────────


def collect_changes(bib_path: str, results: list[dict]) -> list[Change]:
    """Extract all proposed changes from LLM results for a .bib file."""
    path = Path(bib_path)
    with open(path, encoding="utf-8") as f:
        entries_by_key = {e["ID"]: e for e in bibtexparser.load(f).entries}

    changes: list[Change] = []
    for r in results:
        key, details = r["key"], r.get("details", {})
        entry = entries_by_key.get(key, {})

        for field, new_val in details.get("corrections", {}).items():
            if field in _PROTECTED_FIELDS:
                continue
            old = resolve_field(entry, field)
            if old and old != str(new_val).strip():
                changes.append(Change(key, field, old, str(new_val).strip(), False))

        for m in details.get("missing_required", []):
            field = m.get("field", "")
            if field in _PROTECTED_FIELDS or not field:
                continue
            if resolve_field(entry, field) is None:
                changes.append(
                    Change(key, field, None, str(m.get("value", "")).strip(), True)
                )

    return changes


def group_by_entry(changes: list[Change]) -> dict[str, list[Change]]:
    """Group a flat change list by entry key, preserving order."""
    grouped: dict[str, list[Change]] = {}
    for c in changes:
        grouped.setdefault(c.key, []).append(c)
    return grouped


def extract_metadata(results: list[dict]) -> dict[str, dict]:
    """Pull confidence, source, and notes from results for each key."""
    meta: dict[str, dict] = {}
    for r in results:
        d = r.get("details", {})
        meta[r["key"]] = {
            "confidence": d.get("confidence", ""),
            "source": d.get("source", ""),
            "notes": d.get("notes", ""),
        }
    return meta


def get_raw_entries(bib_path: str) -> dict[str, str]:
    """Return a dict mapping entry key → raw BibTeX text block."""
    path = Path(bib_path)
    bib_text = path.read_text(encoding="utf-8")
    raw: dict[str, str] = {}
    for m in re.finditer(r"@\w+\{", bib_text):
        start = m.start()
        end = _find_entry_end(bib_text, start)
        if end is not None:
            block = bib_text[start : end + 1]
            # extract key from header
            km = re.match(r"@\w+\{\s*([^,\s]+)", block)
            if km:
                raw[km.group(1)] = block
    return raw


def default_output_path(bib_path: str) -> str:
    """Return the default *_corrected.bib path for a given input."""
    p = Path(bib_path)
    return str(p.with_name(f"{p.stem}_corrected{p.suffix}"))


# ── BibTeX text manipulation ────────────────────────────────────────────────


def _find_entry(bib_text: str, entry_key: str):
    return re.search(rf"@\w+\{{\s*{re.escape(entry_key)}\s*,", bib_text)


def _find_entry_end(bib_text: str, start: int) -> int | None:
    depth = 0
    for i in range(start, len(bib_text)):
        if bib_text[i] == "{":
            depth += 1
        elif bib_text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return None


def _replace_field_value(
    bib_text: str, entry_key: str, field: str, new_val: str
) -> str | None:
    header = _find_entry(bib_text, entry_key)
    if not header:
        return None

    m = re.search(
        rf"\b{re.escape(field)}\s*=\s*", bib_text[header.end() :], re.IGNORECASE
    )
    if not m:
        return None

    abs_pos = header.end() + m.start()
    if re.search(r"\n@\w+\{", bib_text[header.end() : abs_pos]):
        return None

    val_start = header.end() + m.end()
    if val_start < len(bib_text) and bib_text[val_start] == "{":
        depth, end = 0, val_start
        for i in range(val_start, len(bib_text)):
            if bib_text[i] == "{":
                depth += 1
            elif bib_text[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        return bib_text[: val_start + 1] + new_val + bib_text[end - 1 :]
    else:
        bare = re.search(r"[,\n}]", bib_text[val_start:])
        if not bare:
            return None
        return (
            bib_text[:val_start]
            + "{"
            + new_val
            + "}"
            + bib_text[val_start + bare.start() :]
        )


def _add_field(bib_text: str, entry_key: str, field: str, value: str) -> str | None:
    header = _find_entry(bib_text, entry_key)
    if not header:
        return None
    entry_end = _find_entry_end(bib_text, header.start())
    if entry_end is None:
        return None

    indent = "  "
    im = re.search(r"\n(\s+)\w+\s*=", bib_text[header.start() : entry_end])
    if im:
        indent = im.group(1)

    # Ensure the last field before the closing brace has a trailing comma.
    # Look backwards from entry_end for the last non-whitespace character.
    pre = bib_text[header.end() : entry_end]
    last_non_ws = pre.rstrip()
    if last_non_ws and last_non_ws[-1] not in (",", "{"):
        # Insert a comma after the last non-whitespace char before closing }
        insert_pos = header.end() + len(last_non_ws)
        bib_text = bib_text[:insert_pos] + "," + bib_text[insert_pos:]
        entry_end += 1  # shift because we added one character

    line = f"{indent}{field} = {{{value}}},\n"
    return bib_text[:entry_end] + line + bib_text[entry_end:]


# ── apply accepted changes ──────────────────────────────────────────────────


def apply_changes(
    bib_path: str, changes: list[Change], output_path: str | None = None
) -> str | None:
    """Apply a list of accepted changes to the .bib file.

    *output_path* overrides the default ``*_corrected.bib`` destination.
    """
    if not changes:
        return None

    path = Path(bib_path)
    bib_text = path.read_text(encoding="utf-8")
    applied = 0

    for c in changes:
        if c.is_add:
            result = _add_field(bib_text, c.key, c.field, c.new)
        else:
            result = None
            for candidate in _FIELD_ALIASES.get(c.field, [c.field]):
                result = _replace_field_value(bib_text, c.key, candidate, c.new)
                if result:
                    break
        if result:
            bib_text = result
            applied += 1
        else:
            tag = "add" if c.is_add else "update"
            print(f"  ⚠ Could not {tag} '{c.field}' in '{c.key}'")

    if not applied:
        print("  No changes could be applied.")
        return None

    out = (
        Path(output_path)
        if output_path
        else path.with_name(f"{path.stem}_corrected{path.suffix}")
    )
    out.write_text(bib_text, encoding="utf-8")
    print(f"\n✓ {applied} change(s) applied → {out}")
    return str(out)
