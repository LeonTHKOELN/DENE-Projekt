"""Tests für dene.strommix – vor allem der Fall unvollständiger letzter Viertelstunden."""
from dene.lcoe import LcoeParameter
from dene.strommix import bis_vollstaendig, kennzahlen, lcoe_zeitreihe, letzter_vollstaendiger_index, preis_aktuell

T0 = 1_764_700_000


def erzeugung(**reihen):
    n = len(next(iter(reihen.values())))
    return {"unix_seconds": [T0 + 900 * i for i in range(n)],
            "production_types": [{"name": k.replace("_", " "), "data": v} for k, v in reihen.items()]}


def test_unvollstaendige_letzte_viertelstunde_wird_ignoriert():
    """Wind fehlt am Ende noch (Veröffentlichungsverzug) -> dort wird nicht gerechnet."""
    e = erzeugung(Wind_onshore=[10000, 12000, None], Fossil_gas=[20000, 20000, 21000],
                  Load=[50000, 50000, 50000], Geothermal=[None, None, None])
    assert letzter_vollstaendiger_index(e) == 1      # Geothermie ohne Daten zählt nicht, Load ist keine Erzeugung
    assert len(bis_vollstaendig(e)["unix_seconds"]) == 2


def test_kennzahlen_von_hand_nachgerechnet():
    e = erzeugung(Wind_onshore=[12000, None], Fossil_gas=[18000, 21000], Hydro_pumped_storage=[-500, 0])
    e["production_types"].append({"name": "Hydro pumped storage consumption", "data": [-3000, -3000]})
    e["production_types"].append({"name": "Renewable share of generation", "data": [40.0, None]})
    p = LcoeParameter(ansatz={"Wind onshore": 6, "Fossil gas": 15}, namen={"Fossil gas": "Erdgas (GuD)"})
    k = kennzahlen(e, p)
    assert k["ee_anteil"] == 40.0                    # 12 / (12 + 18), nicht 0 % wegen fehlendem Wind
    assert k["ee_anteil_api"] == 40.0
    assert k["lcoe_mix"] == round((12 * 6 + 18 * 15) / 30, 2)
    assert k["gesamt_gw"] == 30.0                    # Pumpen (negativ bzw. 'consumption') ist keine Erzeugung
    assert len(k["quellen"]) == 15                   # alle Kategorien sichtbar, auch ohne Daten
    gas = next(q for q in k["quellen"] if q["key"] == "Fossil gas")
    assert gas["name"] == "Erdgas (GuD)" and gas["gruppe"] == "Fossil"
    assert round(sum(q["beitrag"] or 0 for q in k["quellen"]), 2) == k["lcoe_mix"]


def test_preis_aktuell_in_ct_kwh():
    preis = {"unix_seconds": [T0, T0 + 900, T0 + 1800], "price": [80.0, None, 120.0]}
    assert preis_aktuell(preis, T0 + 1000) == 8.0     # laufende Viertelstunde, null wird übersprungen
    assert preis_aktuell(preis, T0 + 1800) == 12.0
    assert preis_aktuell(preis, T0 - 1) is None


def test_lcoe_zeitreihe():
    e = erzeugung(Solar=[0, 1000], Fossil_gas=[1000, 1000])
    r = lcoe_zeitreihe(e, LcoeParameter(ansatz={"Solar": 10, "Fossil gas": 20}))
    assert r["lcoe"] == [20.0, 15.0]
