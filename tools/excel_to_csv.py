#!/usr/bin/env python3
"""Erzeugt daten/parameter/lcoe.csv aus der Excel-Stammdatei excel/lcoe_parameter.xlsx.

Die Excel ist die einzige Stelle, an der LCOE-Werte gepflegt werden. Dieses Skript
liest das Blatt "LCOE", prüft die Werte und schreibt die CSV, die Home Assistant
(homeassistant/scripts/read_lcoe.py) und die Python-Module einlesen.

Aufruf:
    python3 tools/excel_to_csv.py [excel_datei] [csv_datei]

Läuft auch automatisch als GitHub-Aktion, sobald die Excel-Datei geändert wird
(.github/workflows/lcoe-csv.yml).

Abhängigkeit: openpyxl
"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_XLSX = ROOT / "excel" / "lcoe_parameter.xlsx"
DEFAULT_CSV = ROOT / "daten" / "parameter" / "lcoe.csv"
SHEET = "LCOE"
COLUMNS = ["energy_charts_name", "kategorie", "lcoe_min_ct_kwh", "lcoe_max_ct_kwh",
           "lcoe_ansatz_ct_kwh", "quelle", "anmerkung"]
NUMERIC = {"lcoe_min_ct_kwh", "lcoe_max_ct_kwh", "lcoe_ansatz_ct_kwh"}


def _num(value) -> float | None:
    """Zahl aus Excel-Zelle; leer -> None. Akzeptiert auch Text wie '9,25'."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return float(str(value).strip().replace(",", "."))


def _fmt(value: float | None) -> str:
    """Deutsches Zahlenformat mit 2 Nachkommastellen (wie bisher in der CSV)."""
    return "" if value is None else f"{value:.2f}".replace(".", ",")


def read_excel(path: Path) -> tuple[list[dict], list[str]]:
    """Liest die Excel und gibt (Zeilen, Fehlerliste) zurück."""
    values = load_workbook(path, data_only=True)[SHEET]   # berechnete Werte
    formulas = load_workbook(path)[SHEET]                  # um nicht berechnete Formeln zu erkennen

    # Kopfzeile mit den technischen Spaltennamen suchen
    header_row, col = None, {}
    for row in values.iter_rows(min_row=1, max_row=20):
        names = [str(c.value).strip() if c.value is not None else "" for c in row]
        if "energy_charts_name" in names:
            header_row = row[0].row
            col = {n: i + 1 for i, n in enumerate(names) if n in COLUMNS}
            break
    if header_row is None or set(COLUMNS) - set(col):
        return [], [f"Kopfzeile mit den Spalten {COLUMNS} im Blatt '{SHEET}' nicht gefunden"]

    rows, errors, seen = [], [], set()
    for r in range(header_row + 1, values.max_row + 1):
        name = values.cell(r, col["energy_charts_name"]).value
        if name is None or str(name).strip() == "":
            continue
        name = str(name).strip()
        if name.startswith("Energy-Charts-Name"):   # zweite, lesbare Kopfzeile überspringen
            continue
        if name.lower().startswith("legende") or name.lower().startswith("beispiel"):
            break
        if name in seen:
            errors.append(f"Zeile {r}: '{name}' doppelt")
            continue
        seen.add(name)
        rec = {}
        for key in COLUMNS:
            v = values.cell(r, col[key]).value
            if key in NUMERIC:
                try:
                    rec[key] = _num(v)
                except ValueError:
                    errors.append(f"Zeile {r} ({name}): '{key}' ist keine Zahl: {v!r}")
                    rec[key] = None
            else:
                rec[key] = "" if v is None else str(v).strip()
        # Formel ohne gespeicherten Wert (Datei nie in Excel gespeichert): Mittelwert selbst bilden
        f_cell = formulas.cell(r, col["lcoe_ansatz_ct_kwh"]).value
        if rec["lcoe_ansatz_ct_kwh"] is None and isinstance(f_cell, str) and f_cell.startswith("="):
            if rec["lcoe_min_ct_kwh"] is not None and rec["lcoe_max_ct_kwh"] is not None:
                rec["lcoe_ansatz_ct_kwh"] = (rec["lcoe_min_ct_kwh"] + rec["lcoe_max_ct_kwh"]) / 2
        # Plausibilitätsprüfungen
        lo, mid, hi = rec["lcoe_min_ct_kwh"], rec["lcoe_ansatz_ct_kwh"], rec["lcoe_max_ct_kwh"]
        for key in NUMERIC:
            if rec[key] is not None and not 0 <= rec[key] <= 200:
                errors.append(f"Zeile {r} ({name}): '{key}' = {rec[key]} liegt nicht zwischen 0 und 200")
        if lo is not None and hi is not None and lo > hi:
            errors.append(f"Zeile {r} ({name}): Min ({lo}) > Max ({hi})")
        if mid is not None and lo is not None and mid < lo - 1e-9:
            errors.append(f"Zeile {r} ({name}): Ansatz ({mid}) < Min ({lo})")
        if mid is not None and hi is not None and mid > hi + 1e-9:
            errors.append(f"Zeile {r} ({name}): Ansatz ({mid}) > Max ({hi})")
        if mid is not None and not rec["quelle"]:
            errors.append(f"Zeile {r} ({name}): Ansatzwert ohne Quelle")
        rows.append(rec)
    return rows, errors


def write_csv(rows: list[dict], path: Path) -> None:
    """Schreibt die CSV im bisherigen Format (Semikolon, Dezimalkomma, UTF-8 mit BOM)."""
    def clean(text: str) -> str:
        return text.replace(";", ",").replace("\n", " ").strip()
    lines = [";".join(COLUMNS)]
    for rec in rows:
        lines.append(";".join(_fmt(rec[k]) if k in NUMERIC else clean(rec[k]) for k in COLUMNS))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")


def main(argv: list[str]) -> int:
    xlsx = Path(argv[1]) if len(argv) > 1 else DEFAULT_XLSX
    out = Path(argv[2]) if len(argv) > 2 else DEFAULT_CSV
    rows, errors = read_excel(xlsx)
    if errors:
        print("Fehler in der Excel – CSV wurde NICHT geschrieben:")
        for e in errors:
            print("  -", e)
        return 1
    write_csv(rows, out)
    print(f"{out} geschrieben: {len(rows)} Erzeugungsarten, "
          f"{sum(r['lcoe_ansatz_ct_kwh'] is not None for r in rows)} mit Ansatzwert")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
