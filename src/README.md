# src/dene/ – Python-Module

Die Rechenlogik des Projekts. Unabhängig von Home Assistant und Streamlit, damit beide dieselben Module nutzen (Vorgabe AP8). Nur Standardbibliothek – läuft auch in Home Assistant ohne Zusatzpakete.

| Modul | Aufgabe |
|:--|:--|
| `kategorien.py` | die 15 Erzeugungsarten: Name, Farbe, Gruppe |
| `energy_charts.py` | Datenabruf von der API mit Zwischenspeicher (AP2) |
| `lcoe.py` | LCOE-Parameter lesen, LCOE eines Strommixes (AP1) |
| `strommix.py` | Kennzahlen: Anteile, LCOE-Mix, Börsenpreis |
| `endkundenpreis.py` | Haushaltspreis je Viertelstunde (Standard / § 14a Modul 3) |
| `waschmaschine.py` | beste Startvorwahl der Waschmaschine nach Strompreis |
| `wetter.py` | PV-Wetter (Open-Meteo, Modelle des DWD) |
| `homeassistant.py` | Aufruf aus Home Assistant, gibt JSON aus |

Tests liegen jeweils daneben (`test_<modul>.py`), ausführen mit `pytest -q`.

Ausprobieren:
```bash
PYTHONPATH=src python3 -m dene.homeassistant strommix
```
