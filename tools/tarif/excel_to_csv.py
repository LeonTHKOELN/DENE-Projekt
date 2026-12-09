"""Erzeugt daten/parameter/tarif.csv aus dem Projekt-Excel excel/Daten-Logbuch.xlsx.

Liest NUR das Blatt "Tarif_Export". Dort stehen die Preisbestandteile des Haushaltsstrompreises
(BDEW 2026) und die Netzentgelte nach § 14a Modul 3 (RheinNetz 2026) – per Formel aus den
eigentlichen Blättern übernommen. Python (src/dene/endkundenpreis.py) liest die CSV.

Aufruf:  python3 tools/tarif/excel_to_csv.py [excel] [csv]
"""
from __future__ import annotations

import csv
import sys
from datetime import time, datetime
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_XLSX = ROOT / "excel" / "Daten-Logbuch.xlsx"
DEFAULT_CSV = ROOT / "daten" / "parameter" / "tarif.csv"
SHEET = "Tarif_Export"

ZAHLEN = ["stromsteuer", "konzessionsabgabe", "p19_aufschlag", "offshore_umlage", "kwkg_umlage",
          "lieferant_aufschlag", "netz_standard", "netz_m3_nt", "netz_m3_st", "netz_m3_ht", "mwst"]
ZEITEN = ["ht_beginn", "ht_ende", "nt_beginn", "nt_ende"]


def _zeit(v) -> str | None:
    """Excel-Uhrzeit (time, datetime oder Tagesbruchteil) -> 'HH:MM'."""
    if isinstance(v, datetime):
        v = v.time()
    if isinstance(v, time):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, (int, float)) and 0 <= v < 1:
        m = round(v * 24 * 60)
        return f"{m // 60:02d}:{m % 60:02d}"
    if isinstance(v, str) and ":" in v:
        h, m = v.strip().split(":")[:2]
        return f"{int(h):02d}:{int(m):02d}"
    return None


def read_excel(path: Path) -> tuple[dict, list[str]]:
    wb = load_workbook(path, data_only=True)
    if SHEET not in wb.sheetnames:
        return {}, [f"Blatt '{SHEET}' fehlt in {Path(path).name}"]
    ws = wb[SHEET]
    werte, quellen, errors = {}, {}, []
    for r in range(6, ws.max_row + 1):
        key = ws.cell(r, 1).value
        if not key or str(key).strip().lower() == "hinweise":
            break
        key = str(key).strip()
        v = ws.cell(r, 3).value
        quellen[key] = (ws.cell(r, 5).value or "").strip()
        if key in ZEITEN:
            z = _zeit(v)
            if z is None:
                errors.append(f"Zeile {r} ({key}): Uhrzeit nicht lesbar ({v!r})")
            werte[key] = z
        else:
            try:
                werte[key] = float(str(v).replace(",", ".")) if v not in (None, "") else None
            except ValueError:
                errors.append(f"Zeile {r} ({key}): Zahl nicht lesbar ({v!r})")
                werte[key] = None
    for k in ZAHLEN + ZEITEN:
        if werte.get(k) is None:
            errors.append(f"'{k}' fehlt oder ist leer (Formel einmal in Excel berechnen lassen und speichern)")
    for k in ZAHLEN:
        v = werte.get(k)
        if isinstance(v, float) and not (0 <= v < (1 if k == "mwst" else 100)):
            errors.append(f"'{k}' = {v} ist unplausibel")
    return {"werte": werte, "quellen": quellen}, errors


def write_csv(daten: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["schluessel", "wert", "quelle"])
        for k, v in daten["werte"].items():
            w.writerow([k, str(v).replace(".", ",") if isinstance(v, float) else v, daten["quellen"].get(k, "")])


def main(argv: list[str]) -> int:
    xlsx = Path(argv[1]) if len(argv) > 1 else DEFAULT_XLSX
    out = Path(argv[2]) if len(argv) > 2 else DEFAULT_CSV
    daten, errors = read_excel(xlsx)
    if errors:
        print("Fehler im Blatt Tarif_Export – CSV wurde NICHT geschrieben:")
        for e in errors:
            print("  -", e)
        return 1
    write_csv(daten, out)
    print(f"{out} geschrieben: {len(daten['werte'])} Tarifparameter")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
