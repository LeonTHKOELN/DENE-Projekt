"""Startzeit-Empfehlung für die Waschmaschine (Miele W1, Startvorwahl) nach Endkundenpreis.

Idee (Lastverschiebung, AP5): Ein Waschgang mit fester Energie E und Dauer D kann mit der
Startvorwahl der Maschine bis zu 24 h später starten. Für jede einstellbare Startvorwahl d werden
die Kosten berechnet; empfohlen wird die günstigste.

    Kosten(start) = Σ_q  E · (Überlappung der Wäsche mit Viertelstunde q / D) · p_q

mit p_q = Endkundenpreis brutto je Viertelstunde (src/dene/endkundenpreis.py: Day-Ahead +
Lieferant + Netzentgelt + Umlagen + Steuern, × MwSt). Nur Startzeiten, deren ganze Wäsche in
bekannte Preise fällt (Day-Ahead für morgen erst ab ca. 13 Uhr).

Modellannahmen (dokumentiert in daten/parameter/waschmaschine.csv):
  - Leistung über die Wäsche GLEICHMÄSSIG verteilt. Real fällt der größte Teil beim Aufheizen am
    Anfang an; für eine 57-min-Wäsche ändert das die Empfehlung meist nur um eine Viertelstunde.
  - Energie je Wäsche ist ein Schätzwert, bis sie gemessen ist.
  - Ersparnis ist real nur mit dynamischem Tarif; bei Festpreis ist sie rechnerisch.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import energy_charts as ec

STANDARD_CSV = Path(__file__).resolve().parents[2] / "daten" / "parameter" / "waschmaschine.csv"
VH = 900


@dataclass(frozen=True)
class Geraet:
    energie_kwh: float
    dauer_min: float
    startvorwahl_max_h: float
    startvorwahl_schritt_bis_3h_min: float
    startvorwahl_schritt_ab_3h_min: float


def geraet_lesen(pfad: Path = STANDARD_CSV) -> Geraet:
    with open(pfad, encoding="utf-8-sig", newline="") as f:
        w = {r["schluessel"].strip(): float(r["wert"].replace(",", ".")) for r in csv.DictReader(f, delimiter=";")}
    g = Geraet(**{k: w[k] for k in Geraet.__dataclass_fields__})
    if not (0 < g.energie_kwh < 5 and 10 <= g.dauer_min <= 300 and 0 < g.startvorwahl_max_h <= 24):
        raise ValueError(f"unplausible Waschmaschinen-Parameter: {g}")
    return g


def startvorwahlen_min(g: Geraet) -> list[int]:
    """Einstellbare Verzögerungen in Minuten: 0 (sofort), dann bis 3 h im kleinen Raster, danach im großen."""
    out, d = [0], g.startvorwahl_schritt_bis_3h_min
    while d <= 180:
        out.append(int(d))
        d += g.startvorwahl_schritt_bis_3h_min
    d = 180 + g.startvorwahl_schritt_ab_3h_min
    while d <= g.startvorwahl_max_h * 60:
        out.append(int(d))
        d += g.startvorwahl_schritt_ab_3h_min
    return sorted(set(out))


def kosten_ct(start: float, g: Geraet, unix_seconds: list[int], preis_ct: list[float]) -> float | None:
    """Kosten einer Wäsche ab 'start' (Unix-Sekunden) in ct; None, wenn ein Preis fehlt."""
    ende = start + g.dauer_min * 60
    preise = dict(zip(unix_seconds, preis_ct))
    q = int(start // VH * VH)
    summe = 0.0
    while q < ende:
        anteil = (min(q + VH, ende) - max(q, start)) / (g.dauer_min * 60)
        if q not in preise or preise[q] is None:
            return None
        summe += g.energie_kwh * anteil * preise[q]
        q += VH
    return summe


def _uhr(t: float) -> str:
    return datetime.fromtimestamp(t, ec.ZEITZONE).strftime("%H:%M")


def _dauer(m: int) -> str:
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def empfehlung(reihe: dict, g: Geraet, jetzt: float) -> dict:
    """reihe: Endkundenpreis-Zeitreihe (unix_seconds, gesamt) aus endkundenpreis.zeitreihe()."""
    ts, p = reihe["unix_seconds"], reihe["gesamt"]
    optionen = []
    for d in startvorwahlen_min(g):
        start = jetzt + d * 60
        k = kosten_ct(start, g, ts, p)
        if k is not None:
            optionen.append({"startvorwahl_min": d, "start": int(start), "kosten_ct": round(k, 2)})
    if not optionen or optionen[0]["startvorwahl_min"] != 0:
        return {"optionen": optionen, "jetzt_kosten_ct": None}
    jetzt_o = optionen[0]
    beste = min(optionen, key=lambda o: (o["kosten_ct"], o["startvorwahl_min"]))   # bei Gleichstand früher
    ersparnis = jetzt_o["kosten_ct"] - beste["kosten_ct"]
    return {
        "energie_kwh": g.energie_kwh, "dauer_min": g.dauer_min,
        "jetzt_kosten_ct": jetzt_o["kosten_ct"],
        "jetzt_preis_ct_kwh": round(jetzt_o["kosten_ct"] / g.energie_kwh, 2),
        "beste_startvorwahl_min": beste["startvorwahl_min"],
        "beste_startvorwahl_text": "sofort" if beste["startvorwahl_min"] == 0 else _dauer(beste["startvorwahl_min"]),
        "beste_start": _uhr(beste["start"]), "beste_ende": _uhr(beste["start"] + g.dauer_min * 60),
        "beste_kosten_ct": beste["kosten_ct"],
        "beste_preis_ct_kwh": round(beste["kosten_ct"] / g.energie_kwh, 2),
        "ersparnis_ct": round(ersparnis, 2),
        "ersparnis_prozent": round(100 * ersparnis / jetzt_o["kosten_ct"], 1) if jetzt_o["kosten_ct"] else None,
        "preise_bekannt_bis": _uhr(ts[-1] + VH) if ts else None,
        "optionen": optionen,
    }
