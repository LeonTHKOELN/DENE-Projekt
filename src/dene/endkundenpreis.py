"""Endkundenpreis eines Haushalts mit dynamischem Stromtarif – je Viertelstunde.

Parameter: daten/parameter/tarif.csv (automatisch aus excel/Daten-Logbuch.xlsx, Blatt Tarif_Export).

Preis je Viertelstunde t (ct/kWh, brutto):

    p(t) = ( Börsenpreis(t) + Aufschlag Lieferant + Netzentgelt(t)
             + Stromsteuer + Konzessionsabgabe + § 19-Aufschlag + Offshore-Umlage + KWKG-Umlage ) × (1 + USt)

Netzentgelt (§ 14a EnWG, BNetzA BK8-22/010-A):
    Standard  fester Arbeitspreis
    Modul 3   zeitvariabler Arbeitspreis: Hochtarif (HT), Standardtarif (ST), Niedertarif (NT) nach Uhrzeit

Nicht enthalten (Fixkosten je Jahr, nicht je kWh): Grundpreis, Messstellenbetrieb, Modul-1-Pauschale.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path

from . import energy_charts

WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
STANDARD_CSV = Path(__file__).resolve().parents[2] / "daten" / "parameter" / "tarif.csv"


@dataclass(frozen=True)
class Tarif:
    stromsteuer: float
    konzessionsabgabe: float
    p19_aufschlag: float
    offshore_umlage: float
    kwkg_umlage: float
    lieferant_aufschlag: float
    netz_standard: float
    netz_m3_nt: float
    netz_m3_st: float
    netz_m3_ht: float
    ht_beginn: time
    ht_ende: time
    nt_beginn: time
    nt_ende: time
    mwst: float

    @property
    def umlagen(self) -> float:
        """§ 19-Aufschlag + Offshore-Netzumlage + KWKG-Umlage (ct/kWh)."""
        return self.p19_aufschlag + self.offshore_umlage + self.kwkg_umlage

    @property
    def steuern_abgaben(self) -> float:
        """Stromsteuer + Konzessionsabgabe (ct/kWh, ohne Umsatzsteuer)."""
        return self.stromsteuer + self.konzessionsabgabe


def _uhrzeit(text: str) -> time:
    h, m = text.strip().split(":")[:2]
    return time(int(h), int(m))


def tarif_lesen(pfad: Path = STANDARD_CSV) -> Tarif:
    """Liest die Tarif-CSV (Semikolon, Dezimalkomma). Wirft ValueError, wenn ein Wert fehlt."""
    werte = {}
    with open(pfad, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            werte[row["schluessel"].strip()] = row["wert"].strip()
    kw = {}
    for name, typ in Tarif.__annotations__.items():
        if name not in werte or werte[name] == "":
            raise ValueError(f"Tarifparameter '{name}' fehlt in {pfad}")
        kw[name] = _uhrzeit(werte[name]) if typ == "time" else float(werte[name].replace(",", "."))
    return Tarif(**kw)


def tarifstufe(t: time, tarif: Tarif) -> str:
    """Tarifstufe nach Modul 3: 'HT', 'NT' oder 'ST'. NT kann über Mitternacht reichen.

    Gleiche Logik wie im Excel-Blatt 'Dyn.Netzentgelte (RheinNETZ)': Beginn einschließlich, Ende ausschließlich.
    """
    if tarif.ht_beginn <= t < tarif.ht_ende:
        return "HT"
    if tarif.nt_beginn > tarif.nt_ende:                 # über Mitternacht, z. B. 23:45–05:45
        if t >= tarif.nt_beginn or t < tarif.nt_ende:
            return "NT"
    elif tarif.nt_beginn <= t < tarif.nt_ende:
        return "NT"
    return "ST"


def netzentgelt(t: time, tarif: Tarif, modul3: bool) -> float:
    """Netzentgelt-Arbeitspreis (ct/kWh netto) zur Uhrzeit t."""
    if not modul3:
        return tarif.netz_standard
    return {"HT": tarif.netz_m3_ht, "NT": tarif.netz_m3_nt, "ST": tarif.netz_m3_st}[tarifstufe(t, tarif)]


def zeitreihe(unix_seconds: list[int], boersenpreis_ct: list[float | None], tarif: Tarif, modul3: bool) -> dict:
    """Preisbestandteile je Viertelstunde (ct/kWh). Zeitpunkte ohne Börsenpreis werden ausgelassen.

    Returns:
        dict mit gleich langen Listen: unix_seconds, stufe, boerse, lieferant, netz, umlagen,
        steuern_abgaben, mwst, gesamt (brutto).
    """
    out = {k: [] for k in ("unix_seconds", "stufe", "boerse", "lieferant", "netz", "umlagen",
                           "steuern_abgaben", "mwst", "gesamt")}
    for t, b in zip(unix_seconds, boersenpreis_ct):
        if b is None:
            continue
        uhr = datetime.fromtimestamp(t, energy_charts.ZEITZONE).time()
        netz = netzentgelt(uhr, tarif, modul3)
        netto = b + tarif.lieferant_aufschlag + netz + tarif.umlagen + tarif.steuern_abgaben
        mwst = netto * tarif.mwst
        for k, v in (("unix_seconds", t), ("stufe", tarifstufe(uhr, tarif) if modul3 else "Standard"),
                     ("boerse", b), ("lieferant", tarif.lieferant_aufschlag), ("netz", netz),
                     ("umlagen", tarif.umlagen), ("steuern_abgaben", tarif.steuern_abgaben),
                     ("mwst", mwst), ("gesamt", netto + mwst)):
            out[k].append(round(v, 3) if isinstance(v, float) else v)
    return out


def _index_bei(reihe: dict, jetzt: float) -> int | None:
    """Index der laufenden Viertelstunde."""
    idx = None
    for i, t in enumerate(reihe["unix_seconds"]):
        if t <= jetzt:
            idx = i
    return idx


def kennzahlen(reihe: dict, jetzt: float) -> dict:
    """Preis jetzt, Durchschnitt heute, günstigste/teuerste kommende Viertelstunde (heute und morgen)."""
    if not reihe["unix_seconds"]:
        return {}
    zone = energy_charts.ZEITZONE
    def fmt(t: int) -> str:
        d = datetime.fromtimestamp(t, zone)
        return f"{WOCHENTAGE[d.weekday()]} {d:%H:%M}"
    i = _index_bei(reihe, jetzt)
    heute = energy_charts.heute_lokal(jetzt)
    heute_idx = [k for k, t in enumerate(reihe["unix_seconds"]) if datetime.fromtimestamp(t, zone).date() == heute]
    kommend = [k for k, t in enumerate(reihe["unix_seconds"]) if t + 900 > jetzt]
    g = reihe["gesamt"]
    k_min = min(kommend, key=lambda k: g[k]) if kommend else None
    k_max = max(kommend, key=lambda k: g[k]) if kommend else None
    return {
        "jetzt": None if i is None else g[i],
        "jetzt_stufe": None if i is None else reihe["stufe"][i],
        "jetzt_boerse": None if i is None else reihe["boerse"][i],
        "jetzt_netz": None if i is None else reihe["netz"][i],
        "jetzt_ab": None if i is None else datetime.fromtimestamp(reihe["unix_seconds"][i], zone).strftime("%H:%M"),
        "mittel_heute": round(sum(g[k] for k in heute_idx) / len(heute_idx), 2) if heute_idx else None,
        "min_kommend": None if k_min is None else g[k_min],
        "min_kommend_zeit": None if k_min is None else fmt(reihe["unix_seconds"][k_min]),
        "max_kommend": None if k_max is None else g[k_max],
        "max_kommend_zeit": None if k_max is None else fmt(reihe["unix_seconds"][k_max]),
    }
