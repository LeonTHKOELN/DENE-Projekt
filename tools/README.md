# tools/

| Skript | Aufgabe | Aufruf |
|:--|:--|:--|
| `build_dashboard.py` | erzeugt `homeassistant/dashboards/strommix.yaml` (Farben, Reihenfolge, Zeitachsen, Karten an einer Stelle) | `python3 tools/dashboard_strommix.py` |
| `excel_to_csv.py` | prüft `excel/lcoe_parameter.xlsx` und schreibt `daten/parameter/lcoe.csv`; läuft auch automatisch als GitHub-Aktion | `python3 tools/excel_to_csv.py` |

Abhängigkeiten: `pyyaml` (Dashboard), `openpyxl` (Excel).

Konvention: ein Generator je Dashboard, `dashboard_<name>.py` → `homeassistant/dashboards/<name>.yaml`.
