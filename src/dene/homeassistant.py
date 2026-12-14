"""Schnittstelle für Home Assistant: rechnet und gibt das Ergebnis als JSON aus.

Aufruf (aus homeassistant/packages/dene.yaml, im Repo-Ordner):

    PYTHONPATH=src python3 -m dene.homeassistant strommix     # Kennzahlen (jede Minute)
    PYTHONPATH=src python3 -m dene.homeassistant erzeugung    # Erzeugung letzte 5 Tage
    PYTHONPATH=src python3 -m dene.homeassistant preis        # Börsenpreis + LCOE-Zeitreihe
    PYTHONPATH=src python3 -m dene.homeassistant endkundenpreis  # Haushaltspreis je Viertelstunde, Standard vs. § 14a Modul 3
    PYTHONPATH=src python3 -m dene.homeassistant prognose     # Lastprognose (Day-Ahead)
    PYTHONPATH=src python3 -m dene.homeassistant waschmaschine  # beste Startvorwahl der Waschmaschine
    PYTHONPATH=src python3 -m dene.homeassistant wetter       # PV-Wetter (Open-Meteo/DWD ICON), eigener Zwischenspeicher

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
from . import endkundenpreis as ekp
from . import waschmaschine as wm
from . import wetter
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


def _endkundenreihen(sp: ec.Zwischenspeicher, jetzt: float, tarif) -> tuple[dict, dict]:
    """Endkundenpreis je Viertelstunde (Standard, Modul 3) von heute 0:00 bis Ende der bekannten Day-Ahead-Preise."""
    p = sp.daten("preis") or {}
    start = ec.tagesbeginn_unix(ec.heute_lokal(jetzt))
    paare = [(t, v / 10) for t, v in zip(p.get("unix_seconds", []), p.get("price", []))
             if t >= start and v is not None]
    ts, ct = [t for t, _ in paare], [v for _, v in paare]
    return ekp.zeitreihe(ts, ct, tarif, False), ekp.zeitreihe(ts, ct, tarif, True)


def ausgabe(befehl: str, sp: ec.Zwischenspeicher | None = None, jetzt: float | None = None,
            abruf=ec.abrufen) -> dict:
    jetzt = time.time() if jetzt is None else jetzt
    if befehl == "wetter":            # andere Quelle (Open-Meteo), braucht keine Energy-Charts-Abfrage
        return wetter.ausgabe(jetzt)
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
        out["last"] = ec.prognosen_zusammenfuehren(None, sp.daten("prognose_last"))
        return out
    if befehl in ("endkundenpreis", "waschmaschine"):
        tarif = ekp.tarif_lesen()
        standard, modul3 = _endkundenreihen(sp, jetzt, tarif)
    if befehl == "waschmaschine":
        g = wm.geraet_lesen()
        e_std, e_m3 = wm.empfehlung(standard, g, jetzt), wm.empfehlung(modul3, g, jetzt)
        return {"stand": e_std.get("beste_start") or "keine Daten",
                "standard": {k: v for k, v in e_std.items() if k != "optionen"},
                "modul3": {k: v for k, v in e_m3.items() if k != "optionen"},
                "optionen_standard": e_std["optionen"], "optionen_modul3": e_m3["optionen"]}
    if befehl == "endkundenpreis":
        k_std, k_m3 = ekp.kennzahlen(standard, jetzt), ekp.kennzahlen(modul3, jetzt)
        ersparnis = (round(k_std["jetzt"] - k_m3["jetzt"], 2)
                     if k_std.get("jetzt") is not None and k_m3.get("jetzt") is not None else None)
        return {"stand": k_m3.get("jetzt_ab") or "keine Daten",
                "kennzahlen": {"standard": k_std, "modul3": k_m3, "ersparnis_modul3_jetzt": ersparnis,
                               "tarif": {"netz_standard": tarif.netz_standard, "netz_m3_nt": tarif.netz_m3_nt,
                                         "netz_m3_st": tarif.netz_m3_st, "netz_m3_ht": tarif.netz_m3_ht,
                                         "ht": f"{tarif.ht_beginn:%H:%M}–{tarif.ht_ende:%H:%M}",
                                         "nt": f"{tarif.nt_beginn:%H:%M}–{tarif.nt_ende:%H:%M}",
                                         "umlagen": round(tarif.umlagen, 3),
                                         "steuern_abgaben": round(tarif.steuern_abgaben, 3),
                                         "lieferant_aufschlag": tarif.lieferant_aufschlag, "mwst": tarif.mwst}},
                "standard": standard, "modul3": modul3}
    raise ValueError(f"unbekannter Befehl: {befehl} (strommix, erzeugung, preis, prognose, endkundenpreis, waschmaschine, wetter)")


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
