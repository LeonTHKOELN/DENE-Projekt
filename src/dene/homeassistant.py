"""Schnittstelle für Home Assistant: rechnet und gibt das Ergebnis als JSON aus.

Aufruf (aus homeassistant/packages/dene.yaml, im Repo-Ordner):

    PYTHONPATH=src python3 -m dene.homeassistant strommix     # Kennzahlen (jede Minute)
    PYTHONPATH=src python3 -m dene.homeassistant erzeugung    # Erzeugung letzte 5 Tage
    PYTHONPATH=src python3 -m dene.homeassistant preis        # Börsenpreis + LCOE-Zeitreihe
    PYTHONPATH=src python3 -m dene.homeassistant prognose     # Prognose Wind, Solar, Last

Jeder Aufruf aktualisiert zuerst höchstens eine veraltete API-Abfrage (siehe energy_charts.py)
und rechnet dann mit dem Zwischenspeicher. Die Ausgabe ist immer gültiges JSON; das Feld
"stand" wird in Home Assistant zum Zustand des Sensors.

Home Assistant rechnet selbst nichts – es zeigt nur an, was hier berechnet wird.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import timedelta

from . import energy_charts as ec
from .lcoe import parameter_lesen
from .strommix import ab_zeitpunkt, bis_vollstaendig, kennzahlen, lcoe_zeitreihe, preisreihe

TAGE = 5   # Anzeigezeitraum: heute und die 4 Tage davor


def _erzeugung(sp: ec.Zwischenspeicher, jetzt: float) -> dict:
    """Erzeugung der letzten 5 Tage, nur vollständige Viertelstunden."""
    teile = [sp.daten(n) for n in ("erzeugung_woche", "erzeugung_vortag", "erzeugung_aktuell")]
    start = ec.tagesbeginn_unix(ec.heute_lokal(jetzt) - timedelta(days=TAGE - 1))
    return bis_vollstaendig(ab_zeitpunkt(ec.zusammenfuehren(teile), start))


def _abrufe(sp: ec.Zwischenspeicher, abfragen: list[ec.Abfrage], jetzt: float) -> list[dict]:
    """Stand jeder Abfrage – zur Kontrolle im Dashboard bzw. unter Entwicklerwerkzeuge → Zustände."""
    fehler = sp.status().get("fehler", {})
    out = []
    for a in abfragen:
        e = sp.lesen(a.name)
        out.append({"name": a.name,
                    "alter_min": None if e is None else round((jetzt - e["abgerufen"]) / 60),
                    "aktuell": not sp.veraltet(a, jetzt),
                    "fehler": fehler.get(a.name, {}).get("grund")})
    return out


def ausgabe(befehl: str, sp: ec.Zwischenspeicher | None = None, jetzt: float | None = None,
            abruf=ec.abrufen) -> dict:
    jetzt = time.time() if jetzt is None else jetzt
    sp = sp or ec.Zwischenspeicher()
    abfragen = ec.standard_abfragen(ec.heute_lokal(jetzt))
    ergebnis = ec.aktualisieren(sp, abfragen, jetzt, abruf=abruf)

    if befehl == "strommix":
        param = parameter_lesen()
        d = kennzahlen(_erzeugung(sp, jetzt), param, sp.daten("preis"), jetzt)
        d["lcoe_fehler"] = param.fehler
        return {"stand": d.get("stand") or "keine Daten", "details": d,
                "abrufe": _abrufe(sp, abfragen, jetzt), "letzter_abruf": ergebnis}
    if befehl == "erzeugung":
        e = _erzeugung(sp, jetzt)
        return {"stand": str(len(e["unix_seconds"])), **e}
    if befehl == "preis":
        return {"stand": "ok" if sp.daten("preis") else "keine Daten",
                "preis": preisreihe(sp.daten("preis")),
                "lcoe": lcoe_zeitreihe(_erzeugung(sp, jetzt), parameter_lesen())}
    if befehl == "prognose":
        out = {"stand": "ok"}
        for k in ("solar", "wind_onshore", "wind_offshore"):
            out[k] = ec.prognosen_zusammenfuehren(sp.daten(f"prognose_{k}"), sp.daten(f"prognose_{k}_da"))
        out["last"] = ec.prognosen_zusammenfuehren(None, sp.daten("prognose_last"))
        return out
    raise ValueError(f"unbekannter Befehl: {befehl} (strommix, erzeugung, preis, prognose)")


def main(argv: list[str]) -> int:
    befehl = argv[1] if len(argv) > 1 else "strommix"
    try:
        print(json.dumps(ausgabe(befehl), ensure_ascii=False, separators=(",", ":")))
        return 0
    except Exception as e:   # Home Assistant soll immer gültiges JSON bekommen
        print(json.dumps({"stand": "Fehler", "fehler": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
