from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from intraday_trend_navigator.config.notices import REPORT_DATA_SOURCE_NOTE, REPORT_TRADING_DISCLAIMER
from intraday_trend_navigator.utils.files import ensure_dir


def to_plain(value: Any) -> Any:
    if is_dataclass(value):
        return {k: to_plain(v) for k, v in asdict(value).items()}
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_plain(v) for v in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return value
    return value


def write_json(path: str | Path, payload: Any) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    target.write_text(json.dumps(to_plain(payload), indent=2), encoding="utf-8")
    return target


def write_csv(path: str | Path, data: pd.DataFrame | list[dict[str, Any]] | dict[str, Any]) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    if isinstance(data, pd.DataFrame):
        frame = data
    elif isinstance(data, dict):
        frame = pd.DataFrame([to_plain(data)])
    else:
        frame = pd.DataFrame(to_plain(data))
    frame.to_csv(target, index=True if frame.index.name else False)
    return target


def markdown_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "_No rows generated._"
    headers = list(rows[0].keys())
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(header, "")) for header in headers) + " |")
    return "\n".join(lines)


def build_markdown_report(payload: dict[str, Any]) -> str:
    return f"""# Intraday Trend Navigator Report

**Data source** · {payload.get('data_source', 'Unavailable')}

## Profiles

{markdown_table(payload['profile_rows'])}

## Decision

{markdown_table(payload.get('decision_rows', []))}

## Setup

{markdown_table(payload.get('setup_risk_rows', []))}

## Scenario

{markdown_table(payload.get('scenario_rows', []))}

## Lifecycle

{markdown_table(payload.get('lifecycle_rows', []))}

## Exhaustion

{markdown_table(payload.get('exhaustion_rows', []))}

## Levels

{markdown_table(payload.get('level_rows', []))}

## Fibonacci

{markdown_table(payload.get('fib_rows', []))}

## Explain

{payload['structure_summary']}

{payload['setup_summary']}

{payload['risk_summary']}

{payload['forecast_summary']}

{REPORT_TRADING_DISCLAIMER}

{REPORT_DATA_SOURCE_NOTE}
"""

def write_markdown(path: str | Path, content: str) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    target.write_text(content.strip() + "\n", encoding="utf-8")
    return target


def _set_cell_shading(cell: Any, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def _style_docx_table(table: Any) -> None:
    table.style = "Table Grid"
    table.autofit = True
    for row_index, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(1)
                for run in paragraph.runs:
                    run.font.name = "Calibri"
                    run.font.size = Pt(8)
            if row_index == 0:
                _set_cell_shading(cell, "E8EEF5")
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.bold = True


def _add_docx_table(doc: Document, rows: list[dict[str, Any]], columns: list[str] | None = None) -> None:
    if not rows:
        doc.add_paragraph("No rows generated.")
        return
    columns = columns or list(rows[0].keys())
    table = doc.add_table(rows=1, cols=len(columns))
    for idx, column in enumerate(columns):
        table.rows[0].cells[idx].text = str(column).replace("_", " ").title()
    for row in rows:
        cells = table.add_row().cells
        for idx, column in enumerate(columns):
            value = row.get(column, "")
            text = "" if value is None else str(value)
            if len(text) > 90:
                text = text[:87].rstrip() + "..."
            cells[idx].text = text
    _style_docx_table(table)


def _configure_docx(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.55)
    section.right_margin = Inches(0.55)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(9)
    normal.paragraph_format.space_after = Pt(4)
    for style_name, size, color in [("Heading 1", 13, "0B2545"), ("Heading 2", 10, "2E74B5")]:
        style = styles[style_name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(7)
        style.paragraph_format.space_after = Pt(3)


def write_docx_report(path: str | Path, payload: dict[str, Any]) -> Path:
    target = Path(path)
    ensure_dir(target.parent)
    doc = Document()
    _configure_docx(doc)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = title.add_run("Intraday Trend Navigator")
    run.font.name = "Calibri"
    run.font.size = Pt(17)
    run.font.bold = True
    run.font.color.rgb = RGBColor.from_string("0B2545")
    subtitle = doc.add_paragraph(f"{payload['symbol']} | Chapter {payload.get('chapter')} | {payload['generated_at']}")
    subtitle.runs[0].font.size = Pt(9)
    subtitle.runs[0].font.color.rgb = RGBColor.from_string("555555")
    doc.add_paragraph(f"Data source · {payload.get('data_source', 'Unavailable')}")

    figure_paths = payload.get("figure_paths", [])
    if figure_paths:
        doc.add_heading("Charts", level=1)
        for figure_path in figure_paths:
            path_obj = Path(figure_path)
            if not path_obj.exists():
                continue
            caption = path_obj.stem.replace("figure_", "").replace("_", " ").title()
            caption_paragraph = doc.add_paragraph(caption)
            caption_paragraph.paragraph_format.keep_with_next = True
            doc.add_picture(str(path_obj), width=Inches(6.35))

    sections = [
        ("Profiles", payload.get("profile_rows", []), ["symbol", "chapter", "profile", "interval", "lookback", "rows", "last_close", "status", "lifecycle", "channel"]),
        ("Decision", payload.get("decision_rows", []), ["field", "value"]),
        ("Setup", payload.get("setup_risk_rows", []), None),
        ("Scenario", payload.get("scenario_rows", []), None),
        ("Lifecycle", payload.get("lifecycle_rows", []), None),
        ("Exhaustion", payload.get("exhaustion_rows", []), None),
        ("Levels", payload.get("level_rows", []), None),
        ("Fibonacci", payload.get("fib_rows", []), None),
    ]
    for heading, rows, columns in sections:
        doc.add_heading(heading, level=1)
        _add_docx_table(doc, rows, columns=columns)

    doc.add_heading("Explain", level=1)
    for key in ["structure_summary", "setup_summary", "risk_summary", "forecast_summary"]:
        doc.add_paragraph(payload.get(key, ""))
    doc.add_paragraph(REPORT_TRADING_DISCLAIMER)
    doc.add_paragraph(REPORT_DATA_SOURCE_NOTE)

    footer = doc.sections[0].footer.paragraphs[0]
    footer.text = "Intraday Trend Navigator - educational research and paper planning"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.save(target)
    return target


