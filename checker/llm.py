"""Prompt building and Gemini API interaction."""

import json
import re

from google import genai
from google.genai import types

from .config import (
    _SKIP_FIELDS,
    RULES_FILE,
    SYSTEM_PROMPT_FILE,
    clean,
    load_file,
)


def get_system_prompt() -> str:
    base = load_file(SYSTEM_PROMPT_FILE, "System prompt file")
    rules = load_file(RULES_FILE, "Rules file")
    if rules:
        base += "\n\n--- FIELD RULES & STRATEGY ---\n\n" + rules
    return base


def build_prompt(entry: dict, lookup: str = "doi") -> str:
    parts = [
        f"{k}: {clean(str(v))}"
        for k, v in entry.items()
        if k not in _SKIP_FIELDS and clean(str(v))
    ]
    etype = entry.get("ENTRYTYPE", "misc")
    key = entry.get("ID", "unknown")

    if lookup == "doi":
        anchor = clean(entry.get("doi", ""))
        instruction = (
            "Use the DOI as the authoritative lookup key. "
            "Resolve the DOI first, then check all other fields against the DOI record."
            if anchor
            else "No DOI present — fall back to title + authors to find the paper online."
        )
    else:
        instruction = (
            "Use the title as the primary lookup key. "
            "Search for the paper by title, then check all other fields "
            "(including DOI) against what you find."
        )

    return f"{instruction}\n\nKEY: {key}\nTYPE: @{etype}\n" + "\n".join(parts)


def query_llm(
    client: genai.Client, model: str, entry: dict, lookup: str = "doi"
) -> dict:
    prompt = build_prompt(entry, lookup=lookup)
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=get_system_prompt(),
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )
        raw = response.text.strip()
    except Exception as exc:
        return {"key": entry.get("ID", "unknown"), "found": False, "error": str(exc)}

    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {
            "key": entry.get("ID", "unknown"),
            "found": False,
            "error": f"Invalid JSON: {raw[:200]}",
        }

    if isinstance(parsed, list):
        parsed = parsed[0] if parsed else {"found": False, "error": "Empty response"}

    # In DOI mode the DOI is the anchor — never allow the LLM to change it.
    if lookup == "doi" and isinstance(parsed.get("corrections"), dict):
        parsed["corrections"].pop("doi", None)
        if not parsed["corrections"]:
            del parsed["corrections"]

    return parsed
