"""JSON log and Markdown report generation."""

import json
from datetime import datetime
from pathlib import Path


def save_log(results: list[dict], bib_path: str) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = Path(bib_path).parent / f"{Path(bib_path).stem}_llm_log_{ts}.json"
    log_path.write_text(
        json.dumps(
            {
                "timestamp": datetime.now().isoformat(),
                "source_file": str(Path(bib_path).resolve()),
                "entries": results,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Log saved to {log_path}")
    return str(log_path)


def write_markdown(results: list[dict], out_path: str) -> None:
    by_status: dict[str, list[dict]] = {}
    for r in results:
        by_status.setdefault(r["status"], []).append(r)

    lines = ["# LLM Citation Check Report\n"]
    for label, key in [
        ("Verified", "verified"),
        ("Warnings", "warnings"),
        ("Not found", "not_found"),
        ("Errors", "error"),
    ]:
        lines.append(f"- **{label}**: {len(by_status.get(key, []))}")
    lines.append("")

    for r in by_status.get("verified", []):
        d = r["details"]
        lines.append(f"- ✓ **{r['key']}** — {d.get('source', '?')}")

    for r in by_status.get("warnings", []):
        d = r["details"]
        lines.append(f"\n### {r['key']}")
        lines.append(f"*{d.get('source', '?')} | {d.get('confidence', '?')}*\n")
        for w in d.get("warnings", []):
            lines.append(
                f"- **{w.get('field', '?')}**: `{w.get('local', '?')}` → `{w.get('online', '?')}`"
            )
        for f, v in d.get("corrections", {}).items():
            lines.append(f"- ✎ **{f}** → `{v}`")
        for m in d.get("missing_required", []):
            lines.append(f"- + **{m.get('field', '?')}** = `{m.get('value', '?')}`")
        if d.get("notes"):
            lines.append(f"\n> {d['notes']}")

    for r in by_status.get("not_found", []):
        lines.append(f"- ✗ {r['key']}")
    for r in by_status.get("error", []):
        lines.append(f"- ✖ {r['key']}: {r['details'].get('error', '?')}")

    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"Report written to {out_path}")
