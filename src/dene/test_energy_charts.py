"""Tests für dene.energy_charts: Zwischenspeicher, Rate Limit, Zusammenführen – ohne echte API."""
from datetime import date

from dene import energy_charts as ec

JETZT = 1_764_770_000.0


class FakeApi:
    def __init__(self, fehler_status=None):
        self.aufrufe, self.fehler_status = [], fehler_status

    def __call__(self, pfad, params):
        self.aufrufe.append((pfad, params))
        if self.fehler_status:
            raise ec.ApiFehler(self.fehler_status, "Too Many Requests")
        return {"unix_seconds": [1], "production_types": []}


def test_hoechstens_eine_anfrage_und_30s_abstand(tmp_path):
    sp, api = ec.Zwischenspeicher(tmp_path), FakeApi()
    abfragen = ec.standard_abfragen(date(2026, 12, 3))
    assert ec.aktualisieren(sp, abfragen, JETZT, api).startswith("abgerufen: erzeugung_aktuell")
    assert ec.aktualisieren(sp, abfragen, JETZT + 10, api) == "warten"
    assert ec.aktualisieren(sp, abfragen, JETZT + 31, api) == "abgerufen: preis"
    assert len(api.aufrufe) == 2


def test_alles_aktuell_keine_anfrage(tmp_path):
    sp, api = ec.Zwischenspeicher(tmp_path), FakeApi()
    abfragen = ec.standard_abfragen(date(2026, 12, 3))
    for k in range(len(abfragen)):
        ec.aktualisieren(sp, abfragen, JETZT + 31 * k, api)
    assert ec.aktualisieren(sp, abfragen, JETZT + 31 * len(abfragen), api) == "aktuell"
    assert len(api.aufrufe) == len(abfragen)


def test_neuer_tag_macht_abfrage_veraltet(tmp_path):
    sp = ec.Zwischenspeicher(tmp_path)
    a_heute = ec.standard_abfragen(date(2026, 12, 3))[0]
    a_morgen = ec.standard_abfragen(date(2026, 12, 4))[0]
    sp.schreiben(a_heute.name, a_heute.params, {}, JETZT)
    assert not sp.veraltet(a_heute, JETZT)
    assert sp.veraltet(a_morgen, JETZT)


def test_429_pausiert_und_alter_stand_bleibt(tmp_path):
    sp = ec.Zwischenspeicher(tmp_path)
    abfragen = ec.standard_abfragen(date(2026, 12, 3))
    sp.schreiben("erzeugung_aktuell", {"alt": 1}, {"unix_seconds": [42]}, JETZT - 9999)
    assert ec.aktualisieren(sp, abfragen, JETZT, FakeApi(429)).startswith("fehler")
    assert ec.aktualisieren(sp, abfragen, JETZT + 60, FakeApi()) == "pause"
    assert sp.daten("erzeugung_aktuell") == {"unix_seconds": [42]}


def test_zusammenfuehren_neueres_teil_gewinnt():
    alt = {"unix_seconds": [1, 2], "production_types": [{"name": "Solar", "data": [10, 20]}]}
    neu = {"unix_seconds": [2, 3], "production_types": [{"name": "Solar", "data": [21, 30]},
                                                        {"name": "Load", "data": [5, 6]}]}
    z = ec.zusammenfuehren([alt, None, neu])
    assert z["unix_seconds"] == [1, 2, 3]
    assert z["production_types"][0] == {"name": "Solar", "data": [10, 21, 30]}
    assert z["production_types"][1] == {"name": "Load", "data": [None, 5, 6]}


def test_prognosen_current_hat_vorrang_day_ahead_fuellt_auf():
    cur = {"unix_seconds": [1, 2], "forecast_values": [10, None]}
    da = {"unix_seconds": [1, 2, 3], "forecast_values": [9, 20, 30]}
    assert ec.prognosen_zusammenfuehren(cur, da) == {"unix_seconds": [1, 2, 3], "mw": [10, 20, 30]}
    assert ec.prognosen_zusammenfuehren(None, None) == {"unix_seconds": [], "mw": []}
