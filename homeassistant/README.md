# homeassistant/

Alles, was Home Assistant einliest. **Hier wird nichts berechnet** – die Sensoren rufen die Python-Module in `src/dene/` auf und zeigen deren Ergebnisse an. Eingebunden über `configuration.yaml` (siehe [docs/home-assistant-einrichtung.md](../docs/home-assistant-einrichtung.md)).

| Datei | Aufgabe |
|:--|:--|
| `packages/dene.yaml` | sieben Sensoren, die `python3 -m dene.homeassistant …` aufrufen (Strommix, Erzeugung, Preis, Prognose, Endkundenpreis, Waschmaschine, Wetter PV), und der Schalter `input_boolean.dene_modul3` |
| `packages/strommix_kennzahlen.yaml` | einzelne Zahlen (LCOE-Mix, Börsenpreis, Differenz, EE-Anteil) aus `sensor.dene_strommix` weitergereicht |
| `dashboards.yaml` | Liste aller Dashboards (eingebunden in `configuration.yaml`) |
| `dashboards/strommix.yaml` | Dashboard mit den Reitern „Strommix“, „Strompreis“ und „PV-Wetter“ – **erzeugt** von `tools/dashboard_strommix.py`, nicht von Hand ändern |

Zusammenhänge: [docs/architektur.md](../docs/architektur.md)
