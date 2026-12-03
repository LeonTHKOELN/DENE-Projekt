"""Stromgestehungskosten (LCOE): Parameter lesen und LCOE eines Strommixes berechnen.

Parameter: daten/parameter/lcoe.csv (automatisch erzeugt aus excel/Daten-Logbuch.xlsx).

LCOE des Mixes zu einem Zeitpunkt (Methodik: daten/parameter/README.md):

    LCOE_Mix = Σ P_i · LCOE_i / Σ P_i      über alle Erzeugungsarten i mit Ansatzwert und P_i > 0

Min/Max analog mit den Min- bzw. Max-Werten; fehlt für eine Art nur Min oder Max,
wird dort der Ansatzwert verwendet (sonst würden Min und Max über verschiedene Mengen gewichtet).

Arten mit "im Mix = nein" (z. B. Pumpspeicher: Doppelzählung) haben einen Wert zur Information,
gehen aber nicht in den LCOE des Mixes ein.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

STANDARD_CSV = Path(__file__).resolve().parents[2] / "daten" / "parameter" / "lcoe.csv"


@dataclass
class LcoeParameter:
    """LCOE je Energy-Charts-Name in ct/kWh."""
    ansatz: dict[str, float] = field(default_factory=dict)
    minimum: dict[str, float] = field(default_factory=dict)
    maximum: dict[str, float] = field(default_factory=dict)
    namen: dict[str, str] = field(default_factory=dict)   # deutsche Bezeichnung aus Spalte 'kategorie'
    nicht_im_mix: set[str] = field(default_factory=set)   # Spalte im_mix = nein
    fehler: list[str] = field(default_factory=list)       # nicht lesbare Zeilen

    def im_mix(self, key: str) -> bool:
        """True, wenn die Art einen Ansatzwert hat und in den LCOE des Mixes eingeht."""
        return key in self.ansatz and key not in self.nicht_im_mix

    def min_wert(self, key: str) -> float | None:
        return self.minimum.get(key, self.ansatz.get(key))

    def max_wert(self, key: str) -> float | None:
        return self.maximum.get(key, self.ansatz.get(key))


def _zahl(text: str | None) -> float | None:
    """'9,25' oder '9.25' -> 9.25; leere Zelle -> None."""
    if text is None:
        return None
    text = text.strip().replace(" ", "")
    return float(text.replace(",", ".")) if text else None


def parameter_lesen(pfad: Path = STANDARD_CSV) -> LcoeParameter:
    """Liest die LCOE-CSV (Semikolon + Dezimalkomma oder Komma + Dezimalpunkt)."""
    p = LcoeParameter()
    try:
        roh = Path(pfad).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        p.fehler.append(f"Datei nicht gefunden: {pfad}")
        return p
    zeilen = roh.splitlines()
    if not zeilen:
        p.fehler.append(f"Datei ist leer: {pfad}")
        return p
    trenner = ";" if zeilen[0].count(";") >= zeilen[0].count(",") else ","

    for nr, row in enumerate(csv.DictReader(zeilen, delimiter=trenner), start=2):
        key = (row.get("energy_charts_name") or "").strip()
        if not key:
            continue
        p.namen[key] = (row.get("kategorie") or key).strip()
        if (row.get("im_mix") or "ja").strip().lower() == "nein":
            p.nicht_im_mix.add(key)
        try:
            ansatz = _zahl(row.get("lcoe_ansatz_ct_kwh"))
            lo = _zahl(row.get("lcoe_min_ct_kwh"))
            hi = _zahl(row.get("lcoe_max_ct_kwh"))
        except ValueError:
            p.fehler.append(f"Zeile {nr}: Zahl nicht lesbar ({key})")
            continue
        if ansatz is not None and ansatz < 0:
            p.fehler.append(f"Zeile {nr}: negativer Wert ({key})")
            continue
        if ansatz is not None:
            p.ansatz[key] = ansatz
        if lo is not None:
            p.minimum[key] = lo
        if hi is not None:
            p.maximum[key] = hi
    return p


def lcoe_mix(leistung_mw: dict[str, float | None], param: LcoeParameter) -> dict:
    """LCOE eines Strommixes.

    Args:
        leistung_mw: Erzeugung je Energy-Charts-Name in MW (None/negativ zählt nicht).
        param: LCOE-Parameter.

    Returns:
        dict mit lcoe_mix, lcoe_mix_min, lcoe_mix_max (ct/kWh, None wenn keine Art mit Wert erzeugt)
        und abgedeckt_mw (Erzeugung, für die ein LCOE-Wert vorliegt).
    """
    s = w = wmin = wmax = 0.0
    for key, mw in leistung_mw.items():
        if mw is None or mw <= 0 or not param.im_mix(key):
            continue
        s += mw
        w += mw * param.ansatz[key]
        wmin += mw * param.min_wert(key)
        wmax += mw * param.max_wert(key)
    if s == 0:
        return {"lcoe_mix": None, "lcoe_mix_min": None, "lcoe_mix_max": None, "abgedeckt_mw": 0.0}
    return {"lcoe_mix": w / s, "lcoe_mix_min": wmin / s, "lcoe_mix_max": wmax / s, "abgedeckt_mw": s}
