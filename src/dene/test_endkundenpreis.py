"""Tests für dene.endkundenpreis – von Hand nachgerechnete Fälle."""
from datetime import datetime, time

from dene import endkundenpreis as ekp
from dene import energy_charts as ec

T = ekp.Tarif(stromsteuer=2.05, konzessionsabgabe=1.666, p19_aufschlag=1.559, offshore_umlage=0.941,
              kwkg_umlage=0.446, lieferant_aufschlag=0.0, netz_standard=3.78, netz_m3_nt=1.13,
              netz_m3_st=3.78, netz_m3_ht=6.64, ht_beginn=time(17, 0), ht_ende=time(19, 30),
              nt_beginn=time(23, 45), nt_ende=time(5, 45), mwst=0.19)


def test_tarifstufen_wie_im_excel():
    """Gleiche Grenzen wie im Blatt RheinNETZ: 25 % NT, 10,4 % HT, Rest ST."""
    stufen = [ekp.tarifstufe(time(h, m), T) for h in range(24) for m in (0, 15, 30, 45)]
    assert stufen.count("NT") == 24 and stufen.count("HT") == 10 and stufen.count("ST") == 62
    assert ekp.tarifstufe(time(23, 45), T) == "NT" and ekp.tarifstufe(time(5, 45), T) == "ST"
    assert ekp.tarifstufe(time(17, 0), T) == "HT" and ekp.tarifstufe(time(19, 30), T) == "ST"


def test_preis_von_hand_nachgerechnet():
    """Börse 10 ct um 18:00 (HT): (10 + 6,64 + 2,946 + 3,716) × 1,19 = 27,69 ct/kWh."""
    t = int(datetime(2026, 12, 9, 18, 0, tzinfo=ec.ZEITZONE).timestamp())
    m3 = ekp.zeitreihe([t], [10.0], T, True)
    std = ekp.zeitreihe([t], [10.0], T, False)
    assert m3["stufe"] == ["HT"] and m3["netz"] == [6.64]
    assert abs(m3["gesamt"][0] - (10 + 6.64 + 2.946 + 3.716) * 1.19) < 0.001
    assert abs(std["gesamt"][0] - (10 + 3.78 + 2.946 + 3.716) * 1.19) < 0.001
    teile = sum(m3[k][0] for k in ("boerse", "lieferant", "netz", "umlagen", "steuern_abgaben", "mwst"))
    assert abs(teile - m3["gesamt"][0]) < 0.01          # Bestandteile ergeben den Gesamtpreis


def test_kennzahlen_guenstigste_kommende_viertelstunde():
    t0 = int(datetime(2026, 12, 9, 12, 0, tzinfo=ec.ZEITZONE).timestamp())
    ts = [t0 + 900 * k for k in range(4)]
    r = ekp.zeitreihe(ts, [5.0, 1.0, 8.0, 3.0], T, False)
    k = ekp.kennzahlen(r, t0 + 1000)                     # jetzt = 12:16 -> Viertelstunde 12:15
    assert k["jetzt_ab"] == "12:15" and k["jetzt_boerse"] == 1.0
    assert k["min_kommend"] == r["gesamt"][1] and k["max_kommend"] == r["gesamt"][2]
    assert k["min_kommend_zeit"] == "Mi 12:15"


def test_tarif_aus_repo_csv():
    t = ekp.tarif_lesen()
    assert t.netz_m3_nt < t.netz_m3_st < t.netz_m3_ht and t.mwst == 0.19
