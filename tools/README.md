# tools/

| Skript | Aufgabe | Aufruf |
|:--|:--|:--|
| `build_dashboard.py` | erzeugt `homeassistant/dashboards/strommix.yaml` (Farben, Reihenfolge, Zeitachsen, Karten an einer Stelle) | `python3 tools/build_dashboard.py` |
| `excel_to_csv.py` | prüft `excel/lcoe_parameter.xlsx` und schreibt `parameter/lcoe.csv`; läuft auch automatisch als GitHub-Aktion | `python3 tools/excel_to_csv.py` |

Abhängigkeiten: `pyyaml` (Dashboard), `openpyxl` (Excel).
