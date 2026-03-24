"""
LLM Citation Checker – validates BibTeX metadata via Google Gemini with
web-search grounding.  Saves AI results to a JSON log and optionally
auto-corrects the .bib file.

Usage:
    python llm_citation_checker.py references.bib

Set GEMINI_API_KEY in a .env file or as an environment variable.
"""

import argparse
import io
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import bibtexparser
from dotenv import load_dotenv
from google import genai

from checker.config import REQUEST_DELAY
from checker.corrector import apply_corrections, review_corrections
from checker.llm import query_llm
from checker.report import save_log, write_markdown
from checker.review_gui import run_start_dialog

load_dotenv()


# ── helpers ──────────────────────────────────────────────────────────────────


def _classify(llm: dict) -> str:
    if "error" in llm:
        return "error"
    if not llm.get("found", False):
        return "not_found"
    if llm.get("warnings") or llm.get("corrections") or llm.get("missing_required"):
        return "warnings"
    return "verified"


def _format_result(idx: int, total: int, key: str, status: str, llm: dict) -> str:
    """Build the full output block for one entry as a string."""
    buf = io.StringIO()
    buf.write(f"\n── {idx + 1}/{total}: {key} ──\n")
    buf.write("   Querying Gemini ... done.\n")
    if status == "error":
        buf.write(f"   ERROR – {llm.get('error', '?')[:80]}\n")
    elif status == "not_found":
        buf.write("   NOT FOUND\n")
    elif status == "warnings":
        buf.write(f"   WARNINGS (confidence: {llm.get('confidence', '?')})\n")
        for w in llm.get("warnings", []):
            buf.write(f"      → {w.get('message', w.get('field', '?'))}\n")
        for f, v in llm.get("corrections", {}).items():
            buf.write(f"      ✎ {f} → {str(v)[:60]}\n")
        for m in llm.get("missing_required", []):
            buf.write(f"      + {m.get('field')} = {str(m.get('value', ''))[:60]}\n")
    else:
        buf.write(f"   OK (confidence: {llm.get('confidence', '?')})\n")
    return buf.getvalue()


def _print_summary(total: int, results: list[dict]) -> None:
    counts = {
        s: sum(1 for r in results if r["status"] == s)
        for s in ("verified", "warnings", "not_found", "error")
    }
    print(f"\n{'=' * 50}")
    print(
        f"  Total: {total}  ✓ {counts['verified']}  ⚠ {counts['warnings']}"
        f"  ✗ {counts['not_found']}  ✖ {counts['error']}"
    )
    print(f"{'=' * 50}\n")


# ── main check loop ─────────────────────────────────────────────────────────


def check_bib(
    bib_path: str,
    model: str = "gemini-3-flash-preview",
    lookup: str = "doi",
    workers: int = 1,
) -> list[dict]:
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        sys.exit("Error: GEMINI_API_KEY is not set.")

    path = Path(bib_path)
    if not path.is_file():
        sys.exit(f"Error: file not found – {path}")

    with open(path, encoding="utf-8") as f:
        entries = bibtexparser.load(f).entries
    if not entries:
        sys.exit("No entries found in the BibTeX file.")

    client = genai.Client(api_key=api_key)
    total = len(entries)

    if workers <= 1:
        return _check_sequential(client, model, lookup, entries, total)
    return _check_parallel(client, model, lookup, entries, total, workers)


def _check_sequential(
    client: genai.Client,
    model: str,
    lookup: str,
    entries: list[dict],
    total: int,
) -> list[dict]:
    results: list[dict] = []
    for idx, entry in enumerate(entries):
        key = entry.get("ID", "unknown")

        llm = query_llm(client, model, entry, lookup=lookup)
        status = _classify(llm)

        print(_format_result(idx, total, key, status, llm), end="")
        results.append({"key": key, "status": status, "details": llm})

        if idx < total - 1:
            time.sleep(REQUEST_DELAY)

    _print_summary(total, results)
    return results


def _check_parallel(
    client: genai.Client,
    model: str,
    lookup: str,
    entries: list[dict],
    total: int,
    workers: int,
) -> list[dict]:
    print(f"Processing {total} entries with {workers} parallel workers …\n")

    rate_lock = threading.Lock()
    print_lock = threading.Lock()
    last_call: list[float] = [0.0]  # mutable container for closure

    def _rate_limited_query(idx: int, entry: dict) -> tuple[int, dict, dict]:
        # Enforce minimum delay between API calls across all threads
        with rate_lock:
            now = time.monotonic()
            wait = REQUEST_DELAY - (now - last_call[0])
            if wait > 0:
                time.sleep(wait)
            last_call[0] = time.monotonic()

        llm = query_llm(client, model, entry, lookup=lookup)
        return idx, entry, llm

    # Slot for ordered results
    ordered: list[dict | None] = [None] * total

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_rate_limited_query, idx, entry): idx
            for idx, entry in enumerate(entries)
        }
        for future in as_completed(futures):
            idx, entry, llm = future.result()
            key = entry.get("ID", "unknown")
            status = _classify(llm)
            ordered[idx] = {"key": key, "status": status, "details": llm}
            block = _format_result(idx, total, key, status, llm)
            with print_lock:
                print(block, end="", flush=True)

    results = [r for r in ordered if r is not None]
    _print_summary(total, results)
    return results


# ── CLI ──────────────────────────────────────────────────────────────────────


def main() -> None:
    p = argparse.ArgumentParser(description="Validate BibTeX via LLM + web search.")
    p.add_argument("bibfile", nargs="?", default="", help="Path to the .bib file")
    p.add_argument("--model", default="gemini-3-flash-preview")
    p.add_argument("--output", help="Write a Markdown report")
    p.add_argument("--no-correct", action="store_true", help="Skip auto-correction")
    p.add_argument(
        "--lookup",
        choices=["doi", "title"],
        default="doi",
        help="Primary field to look up papers: 'doi' (default) or 'title'",
    )
    p.add_argument(
        "--workers",
        type=int,
        default=1,
        metavar="N",
        help="Number of parallel API requests (default: 1 = sequential)",
    )
    p.add_argument(
        "--no-gui",
        action="store_true",
        help="Use text-based Y/n prompt instead of the review GUI",
    )
    args = p.parse_args()

    lookup = args.lookup
    workers = args.workers

    # GUI start dialog (unless --no-gui)
    if not args.no_gui:
        cfg = run_start_dialog(
            args.bibfile, default_lookup=lookup, default_workers=workers
        )
        if cfg is None:
            print("Cancelled.")
            return
        bib_path = cfg.bib_path
        lookup = cfg.lookup
        workers = cfg.workers
    else:
        bib_path = args.bibfile
        if not bib_path:
            p.error("bibfile is required when using --no-gui")

    results = check_bib(bib_path, model=args.model, lookup=lookup, workers=workers)
    save_log(results, bib_path)
    if args.output:
        write_markdown(results, args.output)
    if not args.no_correct:
        if args.no_gui:
            apply_corrections(bib_path, results)
        else:
            review_corrections(bib_path, results)


if __name__ == "__main__":
    main()
