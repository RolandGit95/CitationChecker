# Citation Checker

## Motivation

Reference managers like Zotero or Mendeley often fail to capture correct BibTeX
metadata when importing papers via their browser add-ons — missing fields, wrong
publication dates, garbled author names, or incomplete journal titles are
surprisingly common. If left unchecked, these errors silently propagate into your
manuscript's bibliography. This tool exists to catch and fix those issues: point
it at your project's `.bib` file and let it verify every entry against
authoritative online sources so you can review and correct mistakes before
submitting.

## Overview

Two tools for validating and repairing BibTeX files, both sharing the same review GUI:

1. **DOI API Checker** (`doi_api_caller.py`) — repairs entries by fetching
   authoritative metadata from doi.org.
2. **LLM Citation Checker** (`llm_citation_checker.py`) — validates entries
   with Google Gemini + web-search grounding.

## What They Do

### DOI API Checker

- Parses a `.bib` file and extracts each entry's DOI
- Fetches the authoritative BibTeX record from doi.org for each DOI
- Compares every field between the original and the DOI-fetched entry
- Opens the same interactive review GUI so you can accept or decline changes per field
- Writes a corrected copy — the original is never modified
- Entries without a DOI are skipped

### LLM Citation Checker

- Parses a `.bib` file with `bibtexparser`
- Sends each entry to Gemini (sequentially or in parallel)
- Searches the web for the paper and compares online metadata to the local BibTeX entry
- Returns differences, missing required fields, warnings, and a confidence rating
- Opens the interactive review GUI where you accept or decline corrections per field
- Writes a corrected copy of the BibTeX file — the original is never modified

## GUI Workflow

Both tools share the same tkinter interface.

### Start Dialogs

Each tool has its own start dialog, launched automatically:

- **DOI API Checker** — browse for a `.bib` file, set the request delay
  (seconds between doi.org calls, default 0.5 s).
- **LLM Citation Checker** — browse for a `.bib` file, choose lookup strategy
  (DOI or title), set parallel workers (1–32).

### Review Window (shared)

Opens after checking/fetching finishes. Features:

- **Progress bar** tracking how many entries you've reviewed
- **Split-pane layout**: original BibTeX entry on the left, proposed changes on the right
- **Per-field checkboxes** to accept or decline individual corrections
- **Select All / Deselect All** per entry
- **Confidence badge** and **source info** with clickable DOI links
- **Output file selector** with Browse button — makes clear your original file is untouched
- **"Apply Selected" is disabled** until every entry has been visited at least once
- **Keyboard shortcuts**: Left/Right to navigate, Enter to accept & advance, Escape to cancel, Ctrl+A/D to select/deselect all

## Project Structure

```text
CitationChecker/
├── doi_api_caller.py             # DOI API checker CLI entry point
├── llm_citation_checker.py       # LLM checker CLI entry point
├── checker/
│   ├── config.py                 # constants, field aliases, helpers
│   ├── llm.py                    # prompt building + Gemini interaction
│   ├── changes.py                # Change data model, diff collection, apply logic
│   ├── corrector.py              # orchestration (GUI and CLI fallback)
│   ├── review_gui.py             # tkinter start dialogs + review window
│   └── report.py                 # JSON log + Markdown report
├── prompts/
│   ├── bibtex_rules.md           # field rules per entry type
│   └── system_prompt.md          # LLM system instructions
├── examples/
│   └── references_test.bib       # sample .bib for testing
├── .env.example                  # template for API key
├── requirements.txt
└── README.md
```

## Requirements

- Python 3.10+
- A Google Gemini API key (only for the LLM checker)

Install dependencies:

```bash
pip install -r requirements.txt
```

## API Key Setup

The **LLM Citation Checker** requires `GEMINI_API_KEY` set either as an
environment variable or in a local `.env` file. The DOI API Checker does not
need an API key.

Example `.env` (see `.env.example`):

```env
GEMINI_API_KEY=your_api_key_here
```

## Usage

### DOI API Checker

#### GUI mode (default)

```bash
python doi_api_caller.py
```

Opens a start dialog to browse for a `.bib` file and set the request delay.

```bash
python doi_api_caller.py references.bib
```

#### CLI-only mode

```bash
python doi_api_caller.py references.bib --no-gui
```

#### Additional options

```bash
python doi_api_caller.py references.bib --delay 1.0   # 1 s between requests
```

### LLM Citation Checker

#### GUI mode (default)

```bash
python experimental_llm_citation_checker.py
```

Opens the start dialog where you can browse for a `.bib` file and configure options.
You can also pre-fill the file path:

```bash
python experimental_llm_citation_checker.py references.bib
```

#### CLI-only mode

```bash
python experimental_llm_citation_checker.py references.bib --no-gui
```

Skips both GUI dialogs and uses a text-based Y/n prompt for corrections instead.

#### Additional options

```bash
python experimental_llm_citation_checker.py references.bib --output report.md   # write Markdown report
python experimental_llm_citation_checker.py references.bib --no-correct          # skip correction step
python experimental_llm_citation_checker.py references.bib --lookup title        # search by title
python experimental_llm_citation_checker.py references.bib --workers 4           # parallel requests
python experimental_llm_citation_checker.py references.bib --model gemini-3-flash-preview
```

## Command Line Options

### DOI API Checker

```text
python doi_api_caller.py [bibfile] [options]

positional arguments:
  bibfile                 path to the .bib file (optional in GUI mode)

options:
  --delay SECONDS         seconds between DOI API requests (default: 0.5)
  --no-gui                use text-based Y/n prompt instead of the GUI
```

### LLM Citation Checker

```text
python llm_citation_checker.py [bibfile] [options]

positional arguments:
  bibfile                 path to the .bib file (optional in GUI mode)

options:
  --model MODEL           Gemini model to use (default: gemini-3-flash-preview)
  --output PATH           write a Markdown report
  --no-correct            skip the interactive correction step entirely
  --lookup {doi,title}    primary lookup field (default: doi)
  --workers N             number of parallel API requests (default: 1)
  --no-gui                use text-based Y/n prompt instead of the GUI
```

## Lookup Modes

The `--lookup` option (or radio button in the start dialog) controls which field is treated as the primary anchor.

- **doi**: resolve the DOI first and verify all other fields against that record (fastest, most accurate)
- **title**: search by title and authors, then verify all fields including the DOI

If DOI mode is selected but an entry has no DOI, the checker automatically falls back to title + authors.

## Parallel Processing

By default entries are checked one at a time. Use `--workers` (or the spinbox in the start dialog) to run multiple API requests in parallel:

```bash
python llm_citation_checker.py references.bib --workers 4
```

A rate limiter still spaces API calls by 2 seconds to avoid hitting Gemini quota limits; the speed-up comes from overlapping network round-trips.

## Output Files

Running the checker can produce up to three outputs:

1. **Console summary** — counts of verified, warnings, not found, and errors
2. **JSON log** — `references_llm_log_YYYYMMDD_HHMMSS.json`
3. **Corrected BibTeX** — `references_corrected.bib` (path configurable in the GUI)

If you pass `--output report.md`, a Markdown report is also written.

## Correction Behavior

The checker is intentionally conservative:

- It does not rewrite entries wholesale
- It only proposes field replacements it considers wrong
- It can add missing required fields if they can be verified online
- It does not modify protected fields like `ID` or `ENTRYTYPE`
- Applied changes are always written to a **new file** — the original `.bib` is never touched

## Notes

- The tool waits briefly between API requests (even in parallel mode) to respect rate limits
- It depends on the Gemini API and web search availability
- If Gemini returns invalid JSON or a request fails, the entry is marked as an error
- Fields such as local notes, file paths, abstracts, and keywords are intentionally skipped