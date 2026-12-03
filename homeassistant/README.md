# homeassistant/

Alles, was Home Assistant einliest. Eingebunden über `configuration.yaml` (siehe [docs/home-assistant-einrichtung.md](../docs/home-assistant-einrichtung.md)).

| Datei | Typ | Aufgabe |
|:--|:--|:--|
| `packages/energy_charts.yaml` | REST | Erzeugung gestern + heute (15 min) |
| `packages/energy_charts_woche.yaml` | REST | Erzeugung der Vortage in zwei Stücken (6 h) |
| `packages/energy_charts_prognose.yaml` | REST | Prognose Solar, Wind onshore/offshore, Last (1 h) |
| `packages/day_ahead.yaml` | REST | Day-Ahead-Preis DE-LU (15 min) |
| `packages/lcoe.yaml` | command_line | liest `daten/parameter/lcoe.csv` über `scripts/read_lcoe.py` (5 min) |
| `packages/strommix_kennzahlen.yaml` | Template | LCOE-Mix, Börsenpreis, Differenz, EE-Anteil |
| `scripts/read_lcoe.py` | Python | CSV → JSON für `sensor.lcoe_parameter` |
| `dashboards.yaml` | Liste | alle Dashboards (eingebunden in `configuration.yaml`) |
| `dashboards/strommix.yaml` | Dashboard | **erzeugt** von `tools/dashboard_strommix.py` – nicht von Hand ändern |

Zusammenhänge: [docs/architektur.md](../docs/architektur.md)
