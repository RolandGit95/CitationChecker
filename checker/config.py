"""Constants, field definitions, and small shared helpers."""

import re
import sys
from pathlib import Path

REQUEST_DELAY = 0.001  # seconds between API requests

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
RULES_FILE = _PROJECT_ROOT / "prompts" / "bibtex_rules.md"
SYSTEM_PROMPT_FILE = _PROJECT_ROOT / "prompts" / "system_prompt.md"

_SKIP_FIELDS = {
    "ID",
    "ENTRYTYPE",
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

_FIELD_ALIASES = {
    "journal": ["journal", "journaltitle"],
    "journaltitle": ["journaltitle", "journal"],
    "year": ["year", "date"],
    "date": ["date", "year"],
    "venue": ["booktitle", "journaltitle", "journal"],
}

_PROTECTED_FIELDS = {"ID", "ENTRYTYPE", "key", "id"}


# ── small helpers ────────────────────────────────────────────────────────────


def load_file(path: Path, label: str) -> str:
    if path.is_file():
        return path.read_text(encoding="utf-8")
    print(f"  ⚠ {label} not found: {path}", file=sys.stderr)
    return ""


def clean(text: str) -> str:
    return re.sub(r"[{}]", "", text).strip()


def resolve_field(entry: dict, field: str) -> str | None:
    """Look up a field value in an entry, trying aliases."""
    for candidate in _FIELD_ALIASES.get(field, [field]):
        val = entry.get(candidate) or entry.get(candidate.lower())
        if val is not None:
            return str(val).strip()
    return None
