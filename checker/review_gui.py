"""Tkinter GUI dialogs for the Citation Checker.

- Start dialog: lets the user choose lookup mode and worker count.
- Review window: displays proposed corrections for accept/decline.

Pure display layer — no BibTeX parsing or file I/O happens here.
"""

from __future__ import annotations

import re
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .changes import Change

# ── start config result ──────────────────────────────────────────────────────


class StartConfig:
    """Returned from run_start_dialog: user-chosen bib file, lookup mode + workers."""

    __slots__ = ("bib_path", "lookup", "workers")

    def __init__(self, bib_path: str, lookup: str, workers: int) -> None:
        self.bib_path = bib_path
        self.lookup = lookup
        self.workers = workers


class DOIStartConfig:
    """Returned from run_doi_start_dialog: user-chosen bib file + rate delay."""

    __slots__ = ("bib_path", "delay")

    def __init__(self, bib_path: str, delay: float) -> None:
        self.bib_path = bib_path
        self.delay = delay


# ── fonts & colours (Catppuccin Mocha-inspired dark theme) ───────────────────

_FNT_HEADING = ("Segoe UI", 14, "bold")
_FNT_SUB = ("Segoe UI", 10)
_FNT_BADGE = ("Segoe UI", 9, "bold")
_FNT_FIELD = ("Consolas", 10, "bold")
_FNT_VAL = ("Consolas", 10)
_FNT_BIB = ("Consolas", 9)
_FNT_SMALL = ("Segoe UI", 9)
_FNT_BTN = ("Segoe UI", 10)

_BG = "#1e1e2e"
_BG_CARD = "#2a2a3c"
_BG_ENTRY = "#33334d"
_BG_ROW_EVEN = "#2f2f44"
_BG_ROW_ODD = "#2a2a3c"
_FG = "#cdd6f4"
_FG_DIM = "#7f849c"
_FG_KEY = "#89b4fa"
_FG_OLD = "#f38ba8"
_FG_NEW = "#a6e3a1"
_FG_ADD = "#f9e2af"
_FG_LINK = "#89dceb"
_ACCENT = "#cba6f7"
_ACCENT_DIM = "#45475a"
_BTN_BG = "#45475a"
_BTN_FG = "#cdd6f4"
_BTN_APPLY_BG = "#a6e3a1"
_BTN_APPLY_FG = "#1e1e2e"
_BTN_CANCEL_BG = "#f38ba8"
_BTN_CANCEL_FG = "#1e1e2e"
_BORDER = "#45475a"

# ── helpers ──────────────────────────────────────────────────────────────────

_DOI_RE = re.compile(r"10\.\d{4,9}/[^\s,)}]+")


def _extract_doi_url(source: str, raw_entry: str) -> str | None:
    """Try to find a DOI in the source string or the raw bib entry."""
    for text in (source, raw_entry):
        m = _DOI_RE.search(text)
        if m:
            return f"https://doi.org/{m.group(0).rstrip('.')}"
    return None


# ── public API ───────────────────────────────────────────────────────────────


class ReviewResult:
    """Returned from run_review: accepted changes + chosen output path."""

    __slots__ = ("changes", "output_path")

    def __init__(self, changes: list[Change], output_path: str) -> None:
        self.changes = changes
        self.output_path = output_path


def run_start_dialog(
    bib_path: str = "",
    default_lookup: str = "doi",
    default_workers: int = 1,
) -> StartConfig | None:
    """Open the start dialog. Returns StartConfig or None if cancelled."""
    dlg = _StartDialog(bib_path, default_lookup, default_workers)
    dlg.mainloop()
    return dlg.result


def run_doi_start_dialog(
    bib_path: str = "",
    default_delay: float = 0.5,
) -> DOIStartConfig | None:
    """Open the DOI API start dialog. Returns DOIStartConfig or None if cancelled."""
    dlg = _DOIStartDialog(bib_path, default_delay)
    dlg.mainloop()
    return dlg.result


def run_review(
    grouped: dict[str, list[Change]],
    metadata: dict[str, dict],
    raw_entries: dict[str, str],
    default_out: str,
) -> ReviewResult | None:
    """Open the review window and block until closed.

    Returns a ReviewResult (accepted changes + output path), or None if cancelled.
    """
    if not grouped:
        return None
    app = _ReviewWindow(grouped, metadata, raw_entries, default_out)
    app.mainloop()
    return app.result


# ── start dialog ─────────────────────────────────────────────────────────────

_LOOKUP_HELP = {
    "doi": "Use the DOI as the authoritative lookup key. Fastest and most accurate when DOIs are present.",
    "title": "Search by title + authors. Use this when many entries lack a DOI.",
}
_WORKERS_HELP = (
    "Number of parallel API requests. Higher = faster but uses more API quota. "
    "Use 1 for sequential (safest)."
)


class _StartDialog(tk.Tk):
    def __init__(
        self, bib_path: str, default_lookup: str, default_workers: int
    ) -> None:
        super().__init__()
        self.title("Citation Checker — Start")
        self.configure(bg=_BG)
        self.resizable(False, False)
        self.result: StartConfig | None = None

        self._lookup_var = tk.StringVar(value=default_lookup)
        self._workers_var = tk.IntVar(value=default_workers)
        self._bib_var = tk.StringVar(value=bib_path)

        self._build_styles()
        self._build_ui(bib_path)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.bind("<Escape>", lambda _: self._cancel())
        self.bind("<Return>", lambda _: self._start())

        # centre on screen
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"+{x}+{y}")

    def _build_styles(self) -> None:
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(
            ".",
            background=_BG,
            foreground=_FG,
            fieldbackground=_BG_ENTRY,
            bordercolor=_BORDER,
            darkcolor=_BG,
            lightcolor=_BG,
        )
        s.configure("TFrame", background=_BG)
        s.configure("TLabel", background=_BG, foreground=_FG)
        s.configure("Dim.TLabel", background=_BG, foreground=_FG_DIM)
        s.configure("TRadiobutton", background=_BG, foreground=_FG, font=_FNT_SUB)
        s.map("TRadiobutton", background=[("active", _BG)])
        s.configure(
            "TButton",
            font=_FNT_BTN,
            padding=(12, 6),
            background=_BTN_BG,
            foreground=_BTN_FG,
        )
        s.map("TButton", background=[("active", _ACCENT_DIM)])
        s.configure(
            "Start.TButton",
            background=_BTN_APPLY_BG,
            foreground=_BTN_APPLY_FG,
            font=(_FNT_BTN[0], _FNT_BTN[1], "bold"),
        )
        s.map("Start.TButton", background=[("active", "#77d4a0")])
        s.configure(
            "Cancel.TButton", background=_BTN_CANCEL_BG, foreground=_BTN_CANCEL_FG
        )
        s.map("Cancel.TButton", background=[("active", "#d07088")])
        s.configure(
            "TEntry", fieldbackground=_BG_ENTRY, foreground=_FG, insertcolor=_FG
        )
        s.configure(
            "TSpinbox",
            fieldbackground=_BG_ENTRY,
            foreground=_FG,
            insertcolor=_FG,
            arrowcolor=_FG,
        )

    def _build_ui(self, bib_path: str) -> None:
        # title
        ttk.Label(
            self,
            text="Citation Checker",
            font=("Segoe UI", 18, "bold"),
            foreground=_FG_KEY,
        ).pack(padx=24, pady=(20, 2))

        # ── bib file selector ────────────────────────────────────────────
        ttk.Label(self, text="BibTeX file", font=_FNT_HEADING).pack(
            anchor="w", padx=24, pady=(12, 4)
        )
        ttk.Label(
            self,
            text="Select the .bib file to check.",
            font=_FNT_SMALL,
            style="Dim.TLabel",
        ).pack(anchor="w", padx=24, pady=(0, 4))

        bib_row = ttk.Frame(self)
        bib_row.pack(fill="x", padx=24, pady=(0, 12))
        self._bib_entry = ttk.Entry(
            bib_row,
            textvariable=self._bib_var,
            font=_FNT_BIB,
        )
        self._bib_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(bib_row, text="Browse\u2026", command=self._browse_bib).pack(
            side="right"
        )

        # ── lookup mode ──────────────────────────────────────────────────────
        ttk.Label(self, text="Lookup strategy", font=_FNT_HEADING).pack(
            anchor="w", padx=24, pady=(0, 4)
        )
        ttk.Label(
            self,
            text="How should the LLM search for each entry?",
            font=_FNT_SMALL,
            style="Dim.TLabel",
        ).pack(anchor="w", padx=24, pady=(0, 4))

        for value, label in [("doi", "DOI lookup"), ("title", "Title lookup")]:
            rb = ttk.Radiobutton(
                self, text=label, variable=self._lookup_var, value=value
            )
            rb.pack(anchor="w", padx=32, pady=2)

        self._lbl_lookup_hint = ttk.Label(
            self,
            text=_LOOKUP_HELP[self._lookup_var.get()],
            font=_FNT_SMALL,
            style="Dim.TLabel",
            wraplength=380,
            justify="left",
        )
        self._lbl_lookup_hint.pack(anchor="w", padx=32, pady=(2, 12))
        self._lookup_var.trace_add("write", self._on_lookup_change)

        # ── workers ──────────────────────────────────────────────────────
        ttk.Label(self, text="Parallel workers", font=_FNT_HEADING).pack(
            anchor="w", padx=24, pady=(0, 4)
        )
        ttk.Label(
            self,
            text=_WORKERS_HELP,
            font=_FNT_SMALL,
            style="Dim.TLabel",
            wraplength=380,
            justify="left",
        ).pack(anchor="w", padx=24, pady=(0, 6))

        spin_frame = ttk.Frame(self)
        spin_frame.pack(anchor="w", padx=24, pady=(0, 20))
        self._spin = tk.Spinbox(
            spin_frame,
            from_=1,
            to=32,
            textvariable=self._workers_var,
            width=5,
            font=_FNT_SUB,
            bg=_BG_ENTRY,
            fg=_FG,
            insertbackground=_FG,
            buttonbackground=_BTN_BG,
            highlightthickness=0,
            relief="flat",
        )
        self._spin.pack(side="left")
        ttk.Label(
            spin_frame,
            text="  concurrent requests",
            font=_FNT_SMALL,
            style="Dim.TLabel",
        ).pack(side="left")

        # ── buttons ──────────────────────────────────────────────────────
        ttk.Separator(self).pack(fill="x", padx=16, pady=(0, 12))
        btn_bar = ttk.Frame(self)
        btn_bar.pack(fill="x", padx=24, pady=(0, 20))
        ttk.Button(
            btn_bar, text="Cancel", style="Cancel.TButton", command=self._cancel
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            btn_bar,
            text="\u25b6  Start Checking",
            style="Start.TButton",
            command=self._start,
        ).pack(side="right")

    def _browse_bib(self) -> None:
        current = self._bib_var.get()
        init_dir = str(Path(current).parent) if current else "."
        path = filedialog.askopenfilename(
            initialdir=init_dir,
            defaultextension=".bib",
            filetypes=[("BibTeX files", "*.bib"), ("All files", "*.*")],
            title="Select BibTeX file",
        )
        if path:
            self._bib_var.set(path)

    def _on_lookup_change(self, *_: object) -> None:
        mode = self._lookup_var.get()
        self._lbl_lookup_hint.config(text=_LOOKUP_HELP.get(mode, ""))

    def _start(self) -> None:
        bib = self._bib_var.get().strip()
        if not bib:
            messagebox.showwarning("No file", "Please select a BibTeX file.")
            return
        if not Path(bib).is_file():
            messagebox.showerror("File not found", f"Cannot find:\n{bib}")
            return
        workers = self._workers_var.get()
        if workers < 1:
            workers = 1
        self.result = StartConfig(bib, self._lookup_var.get(), workers)
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


# ── DOI API start dialog ────────────────────────────────────────────────────

_DELAY_HELP = (
    "Seconds to wait between DOI API requests. "
    "Lower = faster, but may trigger rate-limiting by doi.org."
)


class _DOIStartDialog(tk.Tk):
    def __init__(self, bib_path: str, default_delay: float) -> None:
        super().__init__()
        self.title("DOI API Checker — Start")
        self.configure(bg=_BG)
        self.resizable(False, False)
        self.result: DOIStartConfig | None = None

        self._bib_var = tk.StringVar(value=bib_path)
        self._delay_var = tk.DoubleVar(value=default_delay)

        self._build_styles()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.bind("<Escape>", lambda _: self._cancel())
        self.bind("<Return>", lambda _: self._start())

        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"+{x}+{y}")

    def _build_styles(self) -> None:
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(
            ".",
            background=_BG,
            foreground=_FG,
            fieldbackground=_BG_ENTRY,
            bordercolor=_BORDER,
            darkcolor=_BG,
            lightcolor=_BG,
        )
        s.configure("TFrame", background=_BG)
        s.configure("TLabel", background=_BG, foreground=_FG)
        s.configure("Dim.TLabel", background=_BG, foreground=_FG_DIM)
        s.configure(
            "TButton",
            font=_FNT_BTN,
            padding=(12, 6),
            background=_BTN_BG,
            foreground=_BTN_FG,
        )
        s.map("TButton", background=[("active", _ACCENT_DIM)])
        s.configure(
            "Start.TButton",
            background=_BTN_APPLY_BG,
            foreground=_BTN_APPLY_FG,
            font=(_FNT_BTN[0], _FNT_BTN[1], "bold"),
        )
        s.map("Start.TButton", background=[("active", "#77d4a0")])
        s.configure(
            "Cancel.TButton", background=_BTN_CANCEL_BG, foreground=_BTN_CANCEL_FG
        )
        s.map("Cancel.TButton", background=[("active", "#d07088")])
        s.configure(
            "TEntry", fieldbackground=_BG_ENTRY, foreground=_FG, insertcolor=_FG
        )
        s.configure(
            "TSpinbox",
            fieldbackground=_BG_ENTRY,
            foreground=_FG,
            insertcolor=_FG,
            arrowcolor=_FG,
        )

    def _build_ui(self) -> None:
        # title
        ttk.Label(
            self,
            text="DOI API Checker",
            font=("Segoe UI", 18, "bold"),
            foreground=_FG_KEY,
        ).pack(padx=24, pady=(20, 2))

        # ── bib file selector ────────────────────────────────────────────
        ttk.Label(self, text="BibTeX file", font=_FNT_HEADING).pack(
            anchor="w", padx=24, pady=(12, 4)
        )
        ttk.Label(
            self,
            text="Select the .bib file to repair via DOI lookups.",
            font=_FNT_SMALL,
            style="Dim.TLabel",
        ).pack(anchor="w", padx=24, pady=(0, 4))

        bib_row = ttk.Frame(self)
        bib_row.pack(fill="x", padx=24, pady=(0, 12))
        self._bib_entry = ttk.Entry(bib_row, textvariable=self._bib_var, font=_FNT_BIB)
        self._bib_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(bib_row, text="Browse\u2026", command=self._browse_bib).pack(
            side="right"
        )

        # ── rate delay ───────────────────────────────────────────────────
        ttk.Label(self, text="Request delay (seconds)", font=_FNT_HEADING).pack(
            anchor="w", padx=24, pady=(0, 4)
        )
        ttk.Label(
            self,
            text=_DELAY_HELP,
            font=_FNT_SMALL,
            style="Dim.TLabel",
            wraplength=380,
            justify="left",
        ).pack(anchor="w", padx=24, pady=(0, 6))

        delay_frame = ttk.Frame(self)
        delay_frame.pack(anchor="w", padx=24, pady=(0, 20))
        self._spin = tk.Spinbox(
            delay_frame,
            from_=0.0,
            to=10.0,
            increment=0.1,
            textvariable=self._delay_var,
            width=6,
            font=_FNT_SUB,
            bg=_BG_ENTRY,
            fg=_FG,
            insertbackground=_FG,
            buttonbackground=_BTN_BG,
            highlightthickness=0,
            relief="flat",
            format="%.1f",
        )
        self._spin.pack(side="left")
        ttk.Label(
            delay_frame,
            text="  seconds between requests",
            font=_FNT_SMALL,
            style="Dim.TLabel",
        ).pack(side="left")

        # ── buttons ──────────────────────────────────────────────────────
        ttk.Separator(self).pack(fill="x", padx=16, pady=(0, 12))
        btn_bar = ttk.Frame(self)
        btn_bar.pack(fill="x", padx=24, pady=(0, 20))
        ttk.Button(
            btn_bar, text="Cancel", style="Cancel.TButton", command=self._cancel
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            btn_bar,
            text="\u25b6  Start Repair",
            style="Start.TButton",
            command=self._start,
        ).pack(side="right")

    def _browse_bib(self) -> None:
        current = self._bib_var.get()
        init_dir = str(Path(current).parent) if current else "."
        path = filedialog.askopenfilename(
            initialdir=init_dir,
            defaultextension=".bib",
            filetypes=[("BibTeX files", "*.bib"), ("All files", "*.*")],
            title="Select BibTeX file",
        )
        if path:
            self._bib_var.set(path)

    def _start(self) -> None:
        bib = self._bib_var.get().strip()
        if not bib:
            messagebox.showwarning("No file", "Please select a BibTeX file.")
            return
        if not Path(bib).is_file():
            messagebox.showerror("File not found", f"Cannot find:\n{bib}")
            return
        delay = self._delay_var.get()
        if delay < 0:
            delay = 0.0
        self.result = DOIStartConfig(bib, delay)
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


# ── main window ──────────────────────────────────────────────────────────────


class _ReviewWindow(tk.Tk):
    def __init__(
        self,
        grouped: dict[str, list[Change]],
        metadata: dict[str, dict],
        raw_entries: dict[str, str],
        default_out: str,
    ) -> None:
        super().__init__()
        self.title("Citation Checker \u2014 Review Corrections")
        self.minsize(920, 640)
        self.configure(bg=_BG)

        self._grouped = grouped
        self._keys = list(grouped.keys())
        self._meta = metadata
        self._raw = raw_entries
        self._idx = 0

        # accepted state: (key, field) -> BooleanVar (default True)
        self._vars: dict[tuple[str, str], tk.BooleanVar] = {}
        for key, changes in grouped.items():
            for c in changes:
                self._vars[(key, c.field)] = tk.BooleanVar(value=True)

        self._out_var = tk.StringVar(value=default_out)
        self.result: ReviewResult | None = None
        self._visited: set[int] = set()

        self._build_styles()
        self._build_ui()
        self._show_entry()
        self._bind_keys()

    # ── ttk styles ───────────────────────────────────────────────────────

    def _build_styles(self) -> None:
        s = ttk.Style(self)
        s.theme_use("clam")

        s.configure(
            ".",
            background=_BG,
            foreground=_FG,
            fieldbackground=_BG_ENTRY,
            bordercolor=_BORDER,
            darkcolor=_BG,
            lightcolor=_BG,
        )
        s.configure("TFrame", background=_BG)
        s.configure("Card.TFrame", background=_BG_CARD)
        s.configure("TLabel", background=_BG, foreground=_FG)
        s.configure("Card.TLabel", background=_BG_CARD, foreground=_FG)
        s.configure("Dim.TLabel", background=_BG, foreground=_FG_DIM)
        s.configure("Key.TLabel", background=_BG, foreground=_FG_KEY, font=_FNT_HEADING)
        s.configure(
            "Link.TLabel", background=_BG_CARD, foreground=_FG_LINK, font=_FNT_SMALL
        )
        s.configure(
            "Badge.TLabel",
            background=_ACCENT,
            foreground=_BG,
            font=_FNT_BADGE,
            padding=(6, 2),
        )
        s.configure(
            "BadgeLow.TLabel",
            background=_ACCENT_DIM,
            foreground=_FG_DIM,
            font=_FNT_BADGE,
            padding=(6, 2),
        )

        s.configure(
            "TButton",
            font=_FNT_BTN,
            padding=(12, 6),
            background=_BTN_BG,
            foreground=_BTN_FG,
        )
        s.map("TButton", background=[("active", _ACCENT_DIM), ("pressed", _ACCENT_DIM)])

        s.configure(
            "Apply.TButton",
            background=_BTN_APPLY_BG,
            foreground=_BTN_APPLY_FG,
            font=(_FNT_BTN[0], _FNT_BTN[1], "bold"),
        )
        s.map(
            "Apply.TButton", background=[("active", "#77d4a0"), ("pressed", "#77d4a0")]
        )

        s.configure(
            "Cancel.TButton",
            background=_BTN_CANCEL_BG,
            foreground=_BTN_CANCEL_FG,
            font=_FNT_BTN,
        )
        s.map(
            "Cancel.TButton", background=[("active", "#d07088"), ("pressed", "#d07088")]
        )

        s.configure(
            "Nav.TButton",
            font=_FNT_BTN,
            padding=(14, 6),
            background=_BTN_BG,
            foreground=_BTN_FG,
        )

        s.configure("TCheckbutton", background=_BG_CARD, foreground=_FG)
        s.map("TCheckbutton", background=[("active", _BG_CARD)])

        s.configure("TSeparator", background=_BORDER)
        s.configure(
            "TEntry", fieldbackground=_BG_ENTRY, foreground=_FG, insertcolor=_FG
        )
        s.configure(
            "TProgressbar",
            troughcolor=_BG_ENTRY,
            background=_ACCENT,
            bordercolor=_BORDER,
            lightcolor=_ACCENT,
            darkcolor=_ACCENT,
        )
        s.configure(
            "ApplyDisabled.TButton",
            background=_ACCENT_DIM,
            foreground=_FG_DIM,
            font=(_FNT_BTN[0], _FNT_BTN[1], "bold"),
        )
        s.map(
            "ApplyDisabled.TButton",
            background=[("active", _ACCENT_DIM), ("pressed", _ACCENT_DIM)],
        )

    # ── layout ───────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        # -- top: counter + progress -------------------------------------------
        top = ttk.Frame(self)
        top.pack(fill="x", padx=16, pady=(14, 6))

        self._lbl_counter = ttk.Label(top, font=_FNT_SUB, style="Dim.TLabel")
        self._lbl_counter.pack(side="left")

        self._lbl_progress = ttk.Label(top, font=_FNT_SMALL, style="Dim.TLabel")
        self._lbl_progress.pack(side="right")

        self._progress = ttk.Progressbar(
            top,
            length=180,
            mode="determinate",
            maximum=len(self._keys),
        )
        self._progress.pack(side="right", padx=(0, 8))

        # -- entry key + confidence badge --------------------------------------
        hdr = ttk.Frame(self)
        hdr.pack(fill="x", padx=16, pady=(2, 4))
        self._lbl_key = ttk.Label(hdr, style="Key.TLabel")
        self._lbl_key.pack(side="left")
        self._lbl_badge = ttk.Label(hdr, style="Badge.TLabel")
        self._lbl_badge.pack(side="left", padx=(10, 0))

        # -- source + DOI link -------------------------------------------------
        src_frame = ttk.Frame(self)
        src_frame.pack(fill="x", padx=16, pady=(0, 2))
        self._lbl_source = ttk.Label(
            src_frame,
            font=_FNT_SMALL,
            style="Dim.TLabel",
            wraplength=700,
            justify="left",
        )
        self._lbl_source.pack(side="left")
        self._lbl_link = ttk.Label(src_frame, text="", style="Link.TLabel")
        self._lbl_link.pack(side="left", padx=(8, 0))
        self._lbl_link.bind("<Button-1>", self._open_link)
        self._link_url: str | None = None

        # -- notes (optional) --------------------------------------------------
        self._lbl_notes = ttk.Label(
            self,
            font=_FNT_SMALL,
            foreground=_FG_ADD,
            background=_BG,
            wraplength=800,
            justify="left",
        )

        ttk.Separator(self).pack(fill="x", padx=16, pady=6)

        # -- body: left = bibtex context, right = changes ----------------------
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=16)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=1)

        # left card: raw BibTeX entry
        bib_card = ttk.Frame(body, style="Card.TFrame")
        bib_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        ttk.Label(
            bib_card,
            text="  Original BibTeX Entry",
            font=_FNT_BADGE,
            style="Card.TLabel",
        ).pack(anchor="w", padx=6, pady=(8, 4))

        self._bib_text = tk.Text(
            bib_card,
            wrap="word",
            font=_FNT_BIB,
            bg=_BG_ENTRY,
            fg=_FG,
            insertbackground=_FG,
            relief="flat",
            padx=8,
            pady=6,
            state="disabled",
            highlightthickness=0,
            borderwidth=0,
        )
        self._bib_text.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # right card: proposed changes
        chg_card = ttk.Frame(body, style="Card.TFrame")
        chg_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        chg_top = ttk.Frame(chg_card, style="Card.TFrame")
        chg_top.pack(fill="x", padx=10, pady=(8, 4))
        ttk.Label(
            chg_top, text="  Proposed Changes", font=_FNT_BADGE, style="Card.TLabel"
        ).pack(side="left")
        ttk.Button(chg_top, text="Select All", command=self._select_all).pack(
            side="right", padx=(4, 0)
        )
        ttk.Button(chg_top, text="Deselect All", command=self._deselect_all).pack(
            side="right", padx=(4, 0)
        )

        # scrollable changes list
        chg_container = ttk.Frame(chg_card, style="Card.TFrame")
        chg_container.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self._canvas = tk.Canvas(
            chg_container, bg=_BG_CARD, highlightthickness=0, borderwidth=0
        )
        vscroll = ttk.Scrollbar(
            chg_container, orient="vertical", command=self._canvas.yview
        )
        self._changes_frame = ttk.Frame(self._canvas, style="Card.TFrame")
        self._changes_frame.bind(
            "<Configure>",
            lambda _: self._canvas.configure(scrollregion=self._canvas.bbox("all")),
        )
        self._canvas_win = self._canvas.create_window(
            (0, 0), window=self._changes_frame, anchor="nw"
        )
        self._canvas.configure(yscrollcommand=vscroll.set)
        self._canvas.pack(side="left", fill="both", expand=True)
        vscroll.pack(side="right", fill="y")

        self._canvas.bind("<Configure>", self._on_canvas_resize)
        self._canvas.bind(
            "<Enter>",
            lambda _: self._canvas.bind_all("<MouseWheel>", self._on_mousewheel),
        )
        self._canvas.bind("<Leave>", lambda _: self._canvas.unbind_all("<MouseWheel>"))

        ttk.Separator(self).pack(fill="x", padx=16, pady=6)

        # -- output file selector ----------------------------------------------
        out_label = ttk.Frame(self)
        out_label.pack(fill="x", padx=16, pady=(0, 2))
        ttk.Label(out_label, text="Output file:", font=_FNT_SMALL).pack(side="left")
        ttk.Label(
            out_label,
            text="  \u26a0  Your original .bib file will NOT be modified",
            font=(_FNT_SMALL[0], _FNT_SMALL[1], "bold"),
            foreground=_FG_ADD,
            background=_BG,
        ).pack(side="left", padx=(4, 0))

        out_row = ttk.Frame(self)
        out_row.pack(fill="x", padx=16, pady=(0, 8))
        self._out_entry = ttk.Entry(out_row, textvariable=self._out_var, font=_FNT_BIB)
        self._out_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(out_row, text="Browse\u2026", command=self._browse_output).pack(
            side="right"
        )

        # -- bottom action bar -------------------------------------------------
        btn_bar = ttk.Frame(self)
        btn_bar.pack(fill="x", padx=16, pady=(0, 14))

        # navigation (left side)
        ttk.Button(
            btn_bar, text="\u25c0  Prev", command=self._prev, style="Nav.TButton"
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            btn_bar, text="Next  \u25b6", command=self._next, style="Nav.TButton"
        ).pack(side="left")

        self._lbl_count = ttk.Label(btn_bar, font=_FNT_SMALL, style="Dim.TLabel")
        self._lbl_count.pack(side="left", padx=(16, 0))

        # action buttons (right side)
        ttk.Button(
            btn_bar, text="Cancel", style="Cancel.TButton", command=self._cancel
        ).pack(side="right", padx=(8, 0))
        self._btn_apply = ttk.Button(
            btn_bar,
            text="\u2713  Apply Selected",
            style="ApplyDisabled.TButton",
            command=self._apply,
            state="disabled",
        )
        self._btn_apply.pack(side="right")

    # ── display current entry ────────────────────────────────────────────

    def _show_entry(self) -> None:
        key = self._keys[self._idx]
        total = len(self._keys)
        changes = self._grouped[key]
        meta = self._meta.get(key, {})

        # mark visited & update progress
        self._visited.add(self._idx)
        visited = len(self._visited)
        self._progress["value"] = visited
        self._lbl_progress.config(text=f"{visited}/{total} reviewed")
        if visited >= total:
            self._btn_apply.config(state="normal", style="Apply.TButton")

        # header
        self._lbl_counter.config(text=f"Entry  {self._idx + 1}  of  {total}")
        self._lbl_key.config(text=key)

        # confidence badge
        conf = meta.get("confidence", "")
        if conf:
            style = "Badge.TLabel" if conf == "high" else "BadgeLow.TLabel"
            self._lbl_badge.config(text=conf.upper(), style=style)
            self._lbl_badge.pack(side="left", padx=(10, 0))
        else:
            self._lbl_badge.pack_forget()

        # source
        source = meta.get("source", "")
        self._lbl_source.config(text=f"Source: {source}" if source else "")

        # DOI link
        raw_text = self._raw.get(key, "")
        doi_url = _extract_doi_url(source, raw_text)
        if doi_url:
            self._link_url = doi_url
            self._lbl_link.config(text="\U0001f517 Open DOI")
            self._lbl_link.pack(side="left", padx=(8, 0))
        else:
            self._link_url = None
            self._lbl_link.pack_forget()

        # notes
        notes = meta.get("notes", "")
        if notes:
            self._lbl_notes.config(text=f"\u2139  {notes}")
            self._lbl_notes.pack(fill="x", padx=16, pady=(0, 2))
        else:
            self._lbl_notes.pack_forget()

        # raw BibTeX context (left pane)
        self._bib_text.config(state="normal")
        self._bib_text.delete("1.0", "end")
        self._bib_text.insert("1.0", raw_text or "(entry not found)")
        self._bib_text.config(state="disabled")

        # changes (right pane)
        for w in self._changes_frame.winfo_children():
            w.destroy()

        for i, c in enumerate(changes):
            bg = _BG_ROW_EVEN if i % 2 == 0 else _BG_ROW_ODD
            row = tk.Frame(self._changes_frame, bg=bg, padx=8, pady=6)
            row.pack(fill="x")

            var = self._vars[(key, c.field)]
            cb = ttk.Checkbutton(row, variable=var, command=self._update_count)
            cb.pack(side="left")

            tk.Label(
                row,
                text=c.field,
                font=_FNT_FIELD,
                fg=_ACCENT,
                bg=bg,
                width=16,
                anchor="w",
            ).pack(side="left", padx=(6, 10))

            val_frame = tk.Frame(row, bg=bg)
            val_frame.pack(side="left", fill="x", expand=True)

            if c.is_add:
                tk.Label(
                    val_frame, text="[missing]", font=_FNT_VAL, fg=_FG_DIM, bg=bg
                ).pack(anchor="w")
                tk.Label(
                    val_frame,
                    text=f"+ {c.new}",
                    font=_FNT_VAL,
                    fg=_FG_ADD,
                    bg=bg,
                    wraplength=380,
                    justify="left",
                ).pack(anchor="w")
            else:
                tk.Label(
                    val_frame,
                    text=f"\u2212 {c.old}",
                    font=_FNT_VAL,
                    fg=_FG_OLD,
                    bg=bg,
                    wraplength=380,
                    justify="left",
                ).pack(anchor="w")
                tk.Label(
                    val_frame,
                    text=f"+ {c.new}",
                    font=_FNT_VAL,
                    fg=_FG_NEW,
                    bg=bg,
                    wraplength=380,
                    justify="left",
                ).pack(anchor="w")

            tag_text = "ADD" if c.is_add else "FIX"
            tag_fg = _FG_ADD if c.is_add else _FG_NEW
            tk.Label(row, text=tag_text, font=_FNT_BADGE, fg=tag_fg, bg=bg).pack(
                side="right", padx=(8, 0)
            )

        self._update_count()

    def _update_count(self) -> None:
        accepted = sum(1 for v in self._vars.values() if v.get())
        total = len(self._vars)
        self._lbl_count.config(text=f"{accepted} / {total} changes selected")

    # ── navigation ───────────────────────────────────────────────────────

    def _prev(self) -> None:
        if self._idx > 0:
            self._idx -= 1
            self._show_entry()

    def _next(self) -> None:
        if self._idx < len(self._keys) - 1:
            self._idx += 1
            self._show_entry()

    # ── entry-level toggles ──────────────────────────────────────────────

    def _select_all(self) -> None:
        self._set_current(True)

    def _deselect_all(self) -> None:
        self._set_current(False)

    def _set_current(self, state: bool) -> None:
        key = self._keys[self._idx]
        for c in self._grouped[key]:
            self._vars[(key, c.field)].set(state)
        self._update_count()

    # ── actions ──────────────────────────────────────────────────────────

    def _apply(self) -> None:
        accepted = self._accepted_changes()
        if not accepted:
            messagebox.showinfo("Nothing selected", "No changes are selected.")
            return
        out_path = self._out_var.get().strip()
        if not out_path:
            messagebox.showwarning(
                "No output file", "Please specify an output file path."
            )
            return
        if not messagebox.askyesno(
            "Confirm",
            f"Apply {len(accepted)} change(s) across "
            f"{len({c.key for c in accepted})} entry/entries?\n\n"
            f"Output \u2192 {out_path}\n\n"
            f"Your original .bib file will NOT be modified.",
        ):
            return
        self.result = ReviewResult(accepted, out_path)
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()

    def _accepted_changes(self) -> list[Change]:
        out: list[Change] = []
        for key in self._keys:
            for c in self._grouped[key]:
                if self._vars[(key, c.field)].get():
                    out.append(c)
        return out

    def _browse_output(self) -> None:
        current = self._out_var.get()
        init_dir = str(Path(current).parent) if current else "."
        path = filedialog.asksaveasfilename(
            initialdir=init_dir,
            initialfile=Path(current).name if current else "corrected.bib",
            defaultextension=".bib",
            filetypes=[("BibTeX files", "*.bib"), ("All files", "*.*")],
            title="Choose output file for corrected entries",
        )
        if path:
            self._out_var.set(path)

    def _open_link(self, _event: tk.Event) -> None:  # type: ignore[type-arg]
        if self._link_url:
            webbrowser.open(self._link_url)

    # ── keyboard shortcuts ───────────────────────────────────────────────

    def _bind_keys(self) -> None:
        self.bind("<Left>", lambda _: self._prev())
        self.bind("<Right>", lambda _: self._next())
        self.bind("<Escape>", lambda _: self._cancel())
        self.bind("<Return>", lambda _: self._accept_and_advance())
        self.bind("<Control-a>", lambda _: self._select_all())
        self.bind("<Control-d>", lambda _: self._deselect_all())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

    def _accept_and_advance(self) -> None:
        self._select_all()
        self._next()

    def _on_mousewheel(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._canvas.yview_scroll(-1 * (event.delta // 120), "units")

    def _on_canvas_resize(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._canvas.itemconfig(self._canvas_win, width=event.width)
