"""Kennzahlen zum deutschen Strommix: Anteile, LCOE des Mixes, Börsenpreis.

Eingang sind Antworten der Energy-Charts-API (siehe energy_charts.py) und die LCOE-Parameter.

Wichtig – vollständige Zeitpunkte:
    Energy-Charts veröffentlicht die Erzeugungsarten unterschiedlich schnell. Für die jüngsten
    Viertelstunden liegen z. B. Kohle und Gas schon vor, Wind noch nicht. Würde man dort rechnen,
    zählte der fehlende Wind als 0 – der Anteil Erneuerbarer wäre zu niedrig, der LCOE-Mix zu hoch.
    Gerechnet und angezeigt wird deshalb nur bis zum letzten Zeitpunkt, an dem alle Erzeugungsarten
    gemeldet haben (Validierung: Abgleich mit dem Prüfwert 'Renewable share of generation').
"""
from __future__ import annotations

from datetime import datetime

from . import energy_charts
from .kategorien import GRUPPEN, KATEGORIEN, ist_erzeugung, kategorie
from .lcoe import LcoeParameter, lcoe_mix

EE_PRUEFWERT = "Renewable share of generation"


def letzter_vollstaendiger_index(erzeugung: dict) -> int | None:
    """Letzter Index, an dem alle Erzeugungsarten einen Wert haben.

    Arten, die im ganzen Zeitraum keinen einzigen Wert haben, werden nicht berücksichtigt
    (sonst gäbe es nie einen vollständigen Zeitpunkt).
    """
    reihen = [p["data"] for p in erzeugung.get("production_types", [])
              if ist_erzeugung(p["name"]) and any(v is not None for v in p["data"])]
    if not reihen:
        return None
    for i in range(len(erzeugung["unix_seconds"]) - 1, -1, -1):
        if all(i < len(r) and r[i] is not None for r in reihen):
            return i
    return None


def bis_vollstaendig(erzeugung: dict) -> dict:
    """Schneidet unvollständige Viertelstunden am Ende ab."""
    i = letzter_vollstaendiger_index(erzeugung)
    n = 0 if i is None else i + 1
    return {"unix_seconds": erzeugung["unix_seconds"][:n],
            "production_types": [{"name": p["name"], "data": p["data"][:n]} for p in erzeugung["production_types"]]}


def ab_zeitpunkt(erzeugung: dict, start_unix: int) -> dict:
    """Nur Zeitpunkte ab start_unix (z. B. 0:00 Uhr vor 4 Tagen)."""
    k = next((i for i, t in enumerate(erzeugung["unix_seconds"]) if t >= start_unix), len(erzeugung["unix_seconds"]))
    return {"unix_seconds": erzeugung["unix_seconds"][k:],
            "production_types": [{"name": p["name"], "data": p["data"][k:]} for p in erzeugung["production_types"]]}


def preis_aktuell(preis: dict | None, jetzt: float) -> float | None:
    """Day-Ahead-Preis der laufenden Viertelstunde in ct/kWh (API liefert EUR/MWh: /10)."""
    if not preis:
        return None
    wert = None
    for t, p in zip(preis.get("unix_seconds", []), preis.get("price", [])):
        if t <= jetzt and p is not None:
            wert = p
    return None if wert is None else wert / 10


def preisreihe(preis: dict | None) -> dict:
    """Preiszeitreihe in ct/kWh."""
    if not preis:
        return {"unix_seconds": [], "ct_kwh": []}
    paare = [(t, p / 10) for t, p in zip(preis.get("unix_seconds", []), preis.get("price", [])) if p is not None]
    return {"unix_seconds": [t for t, _ in paare], "ct_kwh": [round(p, 3) for _, p in paare]}


def lcoe_zeitreihe(erzeugung: dict, param: LcoeParameter) -> dict:
    """LCOE des Mixes (Ansatz, Min, Max) für jede Viertelstunde in ct/kWh."""
    namen = [p["name"] for p in erzeugung["production_types"]]
    out = {"unix_seconds": [], "lcoe": [], "lcoe_min": [], "lcoe_max": []}
    for i, t in enumerate(erzeugung["unix_seconds"]):
        m = lcoe_mix({n: p["data"][i] for n, p in zip(namen, erzeugung["production_types"])}, param)
        if m["lcoe_mix"] is None:
            continue
        out["unix_seconds"].append(t)
        out["lcoe"].append(round(m["lcoe_mix"], 3))
        out["lcoe_min"].append(round(m["lcoe_mix_min"], 3))
        out["lcoe_max"].append(round(m["lcoe_mix_max"], 3))
    return out


def _wert_bei(erzeugung: dict, name: str, i: int) -> float | None:
    """Wert einer Reihe am Index i; fehlt er, der letzte vorhandene Wert davor."""
    p = next((p for p in erzeugung.get("production_types", []) if p["name"] == name), None)
    werte = [v for v in (p["data"][:i + 1] if p else []) if v is not None]
    return werte[-1] if werte else None


def kennzahlen(erzeugung: dict, param: LcoeParameter, preis: dict | None = None, jetzt: float | None = None) -> dict:
    """Kennzahlen zum letzten vollständigen Zeitpunkt.

    Returns:
        dict mit stand, gesamt_gw, ee/fossil/sonstige_anteil (%), ee_anteil_api (Prüfwert, %),
        lcoe_mix/_min/_max (ct/kWh), ohne_lcoe_anteil (%), boersenpreis (ct/kWh),
        preis_minus_lcoe (ct/kWh) und quellen (alle Erzeugungsarten, absteigend nach Leistung).
    """
    i = letzter_vollstaendiger_index(erzeugung)
    if i is None:
        return {"stand": None, "quellen": [], "fehler": "keine vollständigen Erzeugungsdaten"}

    leistung = {p["name"]: max(0.0, p["data"][i] or 0.0)
                for p in erzeugung["production_types"] if ist_erzeugung(p["name"])}
    for k in KATEGORIEN:                       # alle 15 Arten zeigen, auch wenn die API eine nicht liefert
        leistung.setdefault(k.key, 0.0)
    gesamt = sum(leistung.values())
    je_gruppe = {g: sum(mw for key, mw in leistung.items() if kategorie(key).gruppe == g) for g in GRUPPEN}
    mix = lcoe_mix(leistung, param)
    anteil = lambda x: round(x / gesamt * 100, 1) if gesamt > 0 else 0.0
    rund = lambda x, n=2: None if x is None else round(x, n)

    quellen = []
    for key, mw in leistung.items():
        k = kategorie(key)
        lc = param.ansatz.get(key)
        quellen.append({
            "key": key, "name": param.namen.get(key, k.name), "gruppe": k.gruppe, "farbe": k.farbe,
            "mw": round(mw), "anteil": anteil(mw),
            "lcoe": lc, "lcoe_min": param.minimum.get(key), "lcoe_max": param.maximum.get(key),
            "im_mix": param.im_mix(key),
            "beitrag": rund(mw / mix["abgedeckt_mw"] * lc) if param.im_mix(key) and mix["abgedeckt_mw"] > 0 else None,
        })
    quellen.sort(key=lambda q: q["mw"], reverse=True)

    t = erzeugung["unix_seconds"][i]
    b = preis_aktuell(preis, jetzt) if jetzt is not None else None
    pruef = _wert_bei(erzeugung, EE_PRUEFWERT, i)
    return {
        "stand": datetime.fromtimestamp(t, energy_charts.ZEITZONE).strftime("%d.%m.%Y %H:%M"),
        "stand_unix": t,
        "gesamt_gw": round(gesamt / 1000, 1),
        "ee_anteil": anteil(je_gruppe["Erneuerbar"]),
        "fossil_anteil": anteil(je_gruppe["Fossil"]),
        "sonstige_anteil": anteil(je_gruppe["Sonstige"]),
        "ee_anteil_api": rund(pruef, 1),
        "lcoe_mix": rund(mix["lcoe_mix"]),
        "lcoe_mix_min": rund(mix["lcoe_mix_min"]),
        "lcoe_mix_max": rund(mix["lcoe_mix_max"]),
        "ohne_lcoe_anteil": anteil(gesamt - mix["abgedeckt_mw"]),
        "boersenpreis": rund(b),
        "preis_minus_lcoe": rund(b - mix["lcoe_mix"]) if b is not None and mix["lcoe_mix"] is not None else None,
        "quellen": quellen,
    }
