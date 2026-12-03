#!/usr/bin/env python3
"""Liest die LCOE-Parameter aus daten/parameter/lcoe.csv und gibt sie als JSON aus.

Wird von Home Assistant (command_line-Sensor, siehe packages/lcoe.yaml) aufgerufen,
kann aber auch eigenständig genutzt werden:

    python3 homeassistant/scripts/read_lcoe.py [pfad/zur/lcoe.csv]

Die CSV darf mit deutschem Excel bearbeitet werden: Trennzeichen ";" und
Dezimalkomma werden ebenso akzeptiert wie "," und Dezimalpunkt.

Ausgabe (JSON):
    {"n": <Anzahl Kategorien mit Ansatzwert>,
     "lcoe": {"Solar": 9.25, ...},        # Ansatzwert in ct/kWh
     "lcoe_min": {...}, "lcoe_max": {...},
     "namen": {"Solar": "Photovoltaik (alle Anlagengrößen)", ...},  # deutsche Bezeichnung
     "fehler": [...]}                      # Zeilen, die nicht gelesen werden konnten
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "parameter" / "lcoe.csv"


def _to_float(text: str | None) -> float | None:
    """Wandelt '9,25' oder '9.25' in 9.25 um; leere Zellen ergeben None."""
    if text is None:
        return None
    text = text.strip().replace(" ", "")
    if not text:
        return None
    return float(text.replace(",", "."))


def read_lcoe(path: Path) -> dict:
    """Liest die CSV und liefert Ansatz-, Min- und Max-Werte je Energy-Charts-Kategorie."""
    raw = path.read_text(encoding="utf-8-sig")
    delimiter = ";" if raw.splitlines()[0].count(";") >= raw.splitlines()[0].count(",") else ","
    result: dict = {"n": 0, "lcoe": {}, "lcoe_min": {}, "lcoe_max": {}, "namen": {}, "fehler": []}

    for line_no, row in enumerate(csv.DictReader(raw.splitlines(), delimiter=delimiter), start=2):
        name = (row.get("energy_charts_name") or "").strip()
        if not name:
            continue
        result["namen"][name] = (row.get("kategorie") or name).strip()
        try:
            ansatz = _to_float(row.get("lcoe_ansatz_ct_kwh"))
            lo = _to_float(row.get("lcoe_min_ct_kwh"))
            hi = _to_float(row.get("lcoe_max_ct_kwh"))
        except ValueError:
            result["fehler"].append(f"Zeile {line_no}: Zahl nicht lesbar ({name})")
            continue
        if ansatz is not None:
            if ansatz < 0:
                result["fehler"].append(f"Zeile {line_no}: negativer Wert ({name})")
                continue
            result["lcoe"][name] = ansatz
        if lo is not None:
            result["lcoe_min"][name] = lo
        if hi is not None:
            result["lcoe_max"][name] = hi

    result["n"] = len(result["lcoe"])
    return result


if __name__ == "__main__":
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    try:
        print(json.dumps(read_lcoe(csv_path), ensure_ascii=False))
    except FileNotFoundError:
        print(json.dumps({"n": 0, "lcoe": {}, "lcoe_min": {}, "lcoe_max": {}, "namen": {},
                          "fehler": [f"Datei nicht gefunden: {csv_path}"]}))
