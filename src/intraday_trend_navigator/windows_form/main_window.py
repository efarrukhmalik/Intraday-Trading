from __future__ import annotations

import os
import shutil
import sys
import threading
import traceback
from pathlib import Path
import tkinter as tk

from intraday_trend_navigator.config.chapter_presets import chapter_choices, parse_chapter_choice
from intraday_trend_navigator.config.notices import (
    DATA_SOURCE_NOTICE_BODY,
    DATA_SOURCE_NOTICE_TITLE,
    TRADING_DISCLAIMER_BODY,
    TRADING_DISCLAIMER_TITLE,
)
from intraday_trend_navigator.config.symbols import DEFAULT_SYMBOLS


APP_TITLE = "AI Intraday Trend Navigator"
APP_SUBTITLE = "Trend lifecycle, Fibonacci confluence, exhaustion, replay, and educational forecasting"
ttk = None


class TradingForecastApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__(useTk=False)
        tk_dir = Path(sys.prefix) / "tcl" / "tk8.6"
        if tk_dir.exists():
            self.tk.call("lappend", "auto_path", str(tk_dir))
        self.loadtk()
        global ttk
        from tkinter import ttk as ttk_module

        ttk = ttk_module
        self.title(APP_TITLE)
        self.geometry("1180x780")
        self.minsize(980, 660)
        self.configure(bg="#f5f7fb")
        self.last_result = None
        self._text_tabs: dict[str, tk.Text] = {}
        self._build_style()
        self._build_menu()
        self._build_layout()

    def _build_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f5f7fb")
        style.configure("Header.TLabel", background="#f5f7fb", foreground="#0b2545", font=("Segoe UI", 18, "bold"))
        style.configure("Subheader.TLabel", background="#f5f7fb", foreground="#475569", font=("Segoe UI", 10))
        style.configure("TLabel", background="#f5f7fb", foreground="#172033", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 8))
        style.configure("Accent.TButton", background="#0b5cad", foreground="white")
        style.map("Accent.TButton", background=[("active", "#084b8e")])
        style.configure("TNotebook", background="#f5f7fb", borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10), padding=(12, 6))

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="About", command=self._show_about)
        menu.add_cascade(label="Help", menu=help_menu)
        self.config(menu=menu)

    def _build_layout(self) -> None:
        container = ttk.Frame(self, padding=18)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(container, text=APP_TITLE, style="Header.TLabel").pack(anchor=tk.W)
        ttk.Label(container, text=APP_SUBTITLE, style="Subheader.TLabel").pack(anchor=tk.W, pady=(2, 14))

        controls = ttk.Frame(container)
        controls.pack(fill=tk.X, pady=(0, 12))

        ttk.Label(controls, text="Chapter").pack(side=tk.LEFT, padx=(0, 6))
        self.chapter_var = tk.StringVar(value="16 - The Complete Adaptive Trading System")
        self.chapter_combo = ttk.Combobox(controls, textvariable=self.chapter_var, values=chapter_choices(), width=44, state="readonly")
        self.chapter_combo.pack(side=tk.LEFT, padx=(0, 14))

        ttk.Label(controls, text="Symbol").pack(side=tk.LEFT, padx=(0, 6))
        self.symbol_var = tk.StringVar(value=DEFAULT_SYMBOLS[0])
        self.symbol_combo = ttk.Combobox(controls, textvariable=self.symbol_var, values=DEFAULT_SYMBOLS, width=14, state="readonly")
        self.symbol_combo.pack(side=tk.LEFT, padx=(0, 14))

        ttk.Label(controls, text="Custom").pack(side=tk.LEFT, padx=(0, 6))
        self.custom_symbol_var = tk.StringVar()
        custom_entry = ttk.Entry(controls, textvariable=self.custom_symbol_var, width=18)
        custom_entry.pack(side=tk.LEFT, padx=(0, 14))

        self.run_button = ttk.Button(controls, text="Run Analysis", style="Accent.TButton", command=self._run_analysis)
        self.run_button.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(controls, text="Open Folder", command=self._open_output_folder).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(controls, text="Export Report", command=self._export_report).pack(side=tk.LEFT)

        status_frame = ttk.Frame(container)
        status_frame.pack(fill=tk.X, pady=(0, 12))
        self.progress = ttk.Progressbar(status_frame, mode="indeterminate")
        self.progress.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.status_var = tk.StringVar(value="Ready. Choose a chapter and symbol.")
        ttk.Label(status_frame, textvariable=self.status_var).pack(side=tk.RIGHT)

        self.notebook = ttk.Notebook(container)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        for tab_name in [
            "Trend Map",
            "Active Setup",
            "Execution",
            "Decision",
            "Model",
            "Indicators",
            "Ledger",
            "Journal",
            "Files",
        ]:
            self._add_text_tab(tab_name)

        footer = ttk.Label(container, text="Educational research and paper-planning tool only. No broker connection or live order placement.", style="Subheader.TLabel")
        footer.pack(anchor=tk.W, pady=(10, 0))

    def _add_text_tab(self, name: str) -> None:
        frame = ttk.Frame(self.notebook, padding=8)
        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL)
        text = tk.Text(frame, wrap="word", font=("Consolas", 10), relief="flat", bg="#ffffff", fg="#111827", yscrollcommand=scrollbar.set)
        scrollbar.configure(command=text.yview)
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text.insert(tk.END, "Run an analysis to populate this panel.")
        text.configure(state="disabled")
        self._text_tabs[name] = text
        self.notebook.add(frame, text=name)

    def _selected_symbol(self) -> str:
        custom = self.custom_symbol_var.get().strip()
        return custom if custom else self.symbol_var.get().strip()

    def _selected_chapter(self) -> int:
        return parse_chapter_choice(self.chapter_var.get())

    def _run_analysis(self) -> None:
        symbol = self._selected_symbol()
        chapter = self._selected_chapter()
        if not symbol:
            from tkinter import messagebox
            messagebox.showwarning(APP_TITLE, "Please choose or type a symbol.")
            return
        self.run_button.configure(state="disabled")
        self.progress.start(10)
        self.status_var.set(f"Running chapter {chapter} analysis for {symbol}...")
        self._set_all_tabs("Analysis is running. The app is loading each timeframe independently and generating charts, tables, and reports.")
        thread = threading.Thread(target=self._run_worker, args=(symbol, chapter), daemon=True)
        thread.start()

    def _run_worker(self, symbol: str, chapter: int) -> None:
        try:
            self._prepare_analysis_runtime()
            from intraday_trend_navigator.analysis.engine import run_full_analysis

            result = run_full_analysis(symbol, chapter=chapter)
            self.after(0, self._analysis_complete, result)
        except Exception as exc:
            error_text = f"{exc}\n\n{traceback.format_exc()}"
            self.after(0, self._analysis_failed, error_text)

    def _prepare_analysis_runtime(self) -> None:
        cache_dir = Path("outputs") / "_matplotlib_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("MPLCONFIGDIR", str(cache_dir))

    def _analysis_complete(self, result) -> None:
        self.last_result = result
        self.progress.stop()
        self.run_button.configure(state="normal")
        self.status_var.set(f"Completed {result.symbol}. Output: {result.output_dir}")
        self._populate_tabs(result)

    def _analysis_failed(self, error_text: str) -> None:
        from tkinter import messagebox

        self.progress.stop()
        self.run_button.configure(state="normal")
        self.status_var.set("Analysis failed. See details in the active tab.")
        self._set_tab("Trend Map", error_text)
        messagebox.showerror(APP_TITLE, "Analysis failed. Check the Trend Map tab for details.")

    def _populate_tabs(self, result) -> None:
        profile_sections = {row["profile"]: row for row in result.profile_rows}
        self._set_tab("Trend Map", self._format_profile(profile_sections.get("Trend Map"), result))
        self._set_tab("Active Setup", self._format_profile(profile_sections.get("Active Setup"), result))
        self._set_tab("Execution", self._format_profile(profile_sections.get("Trade Execution"), result))
        self._set_tab("Decision", self._format_dict(result.decision_summary.get("decision_panel", {})))
        self._set_tab("Model", self._format_dict(result.decision_summary.get("model_result", {})))
        self._set_tab("Indicators", self._format_rows(result.indicator_rows))
        self._set_tab("Ledger", self._format_generated_table(result, "trend_ledger.csv"))
        self._set_tab("Journal", self._format_generated_table(result, "journal_rows.csv"))
        self._set_tab("Files", "\n".join(result.generated_files))

    def _format_profile(self, row, result) -> str:
        if not row:
            return "Profile was not generated."
        lines = [f"Symbol: {result.symbol}", f"Asset class: {result.asset_class}", f"Final action: {result.final_decision}"]
        lines.extend(f"{key}: {value}" for key, value in row.items())
        if result.warnings:
            lines.append("\nWarnings:")
            lines.extend(f"- {warning}" for warning in result.warnings)
        return "\n".join(lines)

    def _format_rows(self, rows) -> str:
        if not rows:
            return "No rows generated."
        blocks = []
        for idx, row in enumerate(rows, 1):
            blocks.append(f"Row {idx}")
            blocks.extend(f"  {key}: {value}" for key, value in row.items())
        return "\n".join(blocks)

    def _format_dict(self, payload) -> str:
        if not payload:
            return "No data generated."
        lines = []
        for key, value in payload.items():
            if isinstance(value, (list, dict)):
                lines.append(f"{key}: {value}")
            else:
                lines.append(f"{key}: {value}")
        return "\n".join(lines)

    def _format_generated_table(self, result, filename: str) -> str:
        for item in result.generated_files:
            if item.endswith(filename):
                path = Path(result.output_dir) / item
                if path.exists():
                    return path.read_text(encoding="utf-8")
        return "Table file was not generated."

    def _set_all_tabs(self, content: str) -> None:
        for tab in self._text_tabs:
            self._set_tab(tab, content)

    def _set_tab(self, tab: str, content: str) -> None:
        text = self._text_tabs[tab]
        text.configure(state="normal")
        text.delete("1.0", tk.END)
        text.insert(tk.END, content)
        text.configure(state="disabled")

    def _open_output_folder(self) -> None:
        folder = Path(self.last_result.output_dir) if self.last_result else Path("outputs")
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)

    def _export_report(self) -> None:
        from tkinter import filedialog, messagebox

        if not self.last_result:
            messagebox.showinfo(APP_TITLE, "Run an analysis before exporting a report.")
            return
        source = Path(self.last_result.docx_report_path or self.last_result.report_path)
        default_extension = ".docx" if source.suffix.lower() == ".docx" else ".md"
        filetypes = [("Word documents", "*.docx"), ("Markdown files", "*.md"), ("All files", "*.*")]
        target = filedialog.asksaveasfilename(title="Export Report", defaultextension=default_extension, filetypes=filetypes, initialfile=source.name)
        if not target:
            return
        shutil.copy2(source, target)
        messagebox.showinfo(APP_TITLE, f"Report exported to:\n{target}")

    def _show_about(self) -> None:
        from tkinter import messagebox

        messagebox.showinfo(
            APP_TITLE,
            f"{APP_TITLE}\n\n{APP_SUBTITLE}\n\n"
            "This app generates educational analysis, scenarios, charts, CSV files, JSON summaries, and Word reports. "
            "It does not include broker login, live order submission, or automated live trading. Users can extend it with custom model adapters.\n\n"
            f"{TRADING_DISCLAIMER_TITLE}\n\n{TRADING_DISCLAIMER_BODY}\n\n"
            f"{DATA_SOURCE_NOTICE_TITLE}\n\n{DATA_SOURCE_NOTICE_BODY}",
        )
