from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from threading import Lock

from flask import Flask, abort, redirect, render_template, request, send_file, url_for

from intraday_trend_navigator.config import notices
from intraday_trend_navigator.config.chapter_presets import CHAPTER_BY_NUMBER
from intraday_trend_navigator.config.profiles import TIMEFRAME_PROFILES
from intraday_trend_navigator.config.symbols import DEFAULT_SYMBOLS, normalize_symbol


PROFILE_CHARTS = {
    "trend_map": "figures/figure_1_trend_map.png",
    "active_setup": "figures/figure_2_active_setup.png",
    "trade_execution": "figures/figure_3_execution.png",
}
TABLES = {
    "indicators": "tables/indicator_summary.csv",
    "ledger": "tables/trend_ledger.csv",
    "journal": "tables/journal_rows.csv",
}
VIEWS = {
    **{key: profile.label for key, profile in TIMEFRAME_PROFILES.items()},
    "decision": "Decision",
    "scenario": "Scenario",
    "indicators": "Indicators",
    "ledger": "Ledger",
    "journal": "Journal",
    "files": "Files",
}


def create_app(output_root: str | Path = "outputs") -> Flask:
    app = Flask(__name__)
    app.config.update(TRUSTED_HOSTS=["127.0.0.1", "localhost"], MAX_CONTENT_LENGTH=4096)
    root = Path(output_root).resolve()
    form_token = token_urlsafe(32)
    analysis_lock = Lock()

    def page(**context):
        return render_template(
            "dashboard.html",
            chapters=CHAPTER_BY_NUMBER.values(),
            symbols=DEFAULT_SYMBOLS,
            profiles=TIMEFRAME_PROFILES,
            views=VIEWS,
            form_token=form_token,
            notices=notices,
            **context,
        )

    def load_run(run_id: str):
        folder = (root / run_id).resolve()
        if folder.parent != root or folder.name != run_id:
            abort(404)
        # The engine writes the log after all artifacts and the final summary.
        if not (folder / "logs/run_log.json").is_file():
            abort(404)
        try:
            summary = json.loads((folder / "json/decision_summary.json").read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            abort(404)
        return folder, summary

    def artifact(folder: Path, summary: dict, name: str) -> Path:
        if name not in summary["generated_files"]:
            abort(404)
        path = (folder / name).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            abort(404)
        return path

    @app.get("/")
    def home():
        return page(chapter=16, symbol=DEFAULT_SYMBOLS[0], custom_symbol="")

    @app.post("/analyze")
    def analyze():
        if not compare_digest(request.form.get("form_token", "").encode(), form_token.encode()):
            abort(403)
        chapter = request.form.get("chapter", type=int)
        symbol = request.form.get("symbol", "")
        custom_symbol = request.form.get("custom_symbol", "").strip()
        selected_symbol = normalize_symbol(custom_symbol or symbol)
        form = dict(chapter=chapter, symbol=symbol, custom_symbol=custom_symbol)
        if chapter not in CHAPTER_BY_NUMBER:
            return page(**form, error="Choose a valid chapter."), 400
        if not re.fullmatch(r"[A-Z0-9^][A-Z0-9._=^/:-]{0,31}", selected_symbol):
            return page(**form, error="Enter a valid market symbol, such as SPY, ES=F, or BTC-USD."), 400

        try:
            # The analysis engine uses pyplot and shared data caches.
            with analysis_lock:
                cache = root / "_matplotlib_cache"
                cache.mkdir(parents=True, exist_ok=True)
                os.environ.setdefault("MPLCONFIGDIR", str(cache))
                from intraday_trend_navigator.analysis.engine import run_full_analysis

                result = run_full_analysis(selected_symbol, chapter=chapter, output_root=root)
        except Exception:
            app.logger.exception("Analysis failed for %s (chapter %d)", selected_symbol, chapter)
            return page(**form, error="Analysis failed. Check the terminal for details and try again."), 500
        return redirect(url_for("run", run_id=Path(result.output_dir).name), code=303)

    @app.get("/runs/<run_id>")
    def run(run_id: str):
        folder, summary = load_run(run_id)
        view = request.args.get("view", "trend_map")
        if view not in VIEWS:
            abort(404)
        files = summary["generated_files"]
        reports = [name for name in files if name.startswith("reports/")]
        chart = PROFILE_CHARTS.get(view)
        table = TABLES.get(view)
        if view == "scenario":
            chart = "figures/figure_4_forecast.png"
        if view in PROFILE_CHARTS:
            table = "tables/timeframe_profile_summary.csv"
        columns, rows = [], []
        if table in files:
            with artifact(folder, summary, table).open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                columns = reader.fieldnames or []
                rows = list(reader)
        if view in PROFILE_CHARTS:
            rows = [row for row in rows if row["profile"] == TIMEFRAME_PROFILES[view].label]
        symbol = summary["symbol"]
        return page(
            result=summary,
            run_id=run_id,
            view=view,
            chapter=summary["chapter"]["chapter"],
            symbol=symbol if symbol in DEFAULT_SYMBOLS else DEFAULT_SYMBOLS[0],
            custom_symbol="" if symbol in DEFAULT_SYMBOLS else symbol,
            columns=columns,
            rows=rows,
            chart=chart if chart in files else None,
            reports=reports,
        )

    @app.get("/runs/<run_id>/files/<path:name>")
    def download(run_id: str, name: str):
        folder, summary = load_run(run_id)
        path = artifact(folder, summary, name)
        inline = request.args.get("inline") == "1" and name in (*PROFILE_CHARTS.values(), "figures/figure_4_forecast.png")
        response = send_file(path, as_attachment=not inline)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    return app
