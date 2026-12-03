# Zusammenarbeit

## Grundregeln

1. **Änderungen nur im Repo**, nie direkt in Home Assistant. In Home Assistant wird nur `git pull` ausgeführt – sonst entstehen Konflikte.
2. **Eine Quelle der Wahrheit je Inhalt:**
   - LCOE-Werte → `excel/lcoe_parameter.xlsx` (nicht die CSV)
   - Rechenlogik → `src/dene/` (nicht in Home-Assistant-Templates, im Dashboard-JavaScript oder in Streamlit)
   - Dashboards → `tools/dashboard_<name>.py` (nicht das YAML)
   - Begründungen → `docs/entscheidungen.md`
   - Daten und Prüfungen → `docs/datenlogbuch.md`
3. **Excel ist binär:** GitHub kann gleichzeitige Änderungen nicht zusammenführen. Vor dem Bearbeiten im Teamchat kurz Bescheid geben („ich bin in der LCOE-Excel“).

## Commits

Kurz sagen, **was** und **warum**:

```
LCOE Laufwasser ergänzt (IEA/NEA 2020, Tab. X)
Erzeugungs-Chart: Reihenfolge wie Energy-Charts (Validierung)
```

Bei Excel-Änderungen immer die geänderten Zeilen in der Commit-Nachricht nennen – GitHub zeigt bei Excel keine Unterschiede an.

## Branches (empfohlen bei größeren Änderungen)

1. Branch anlegen, z. B. `ap1-lcoe-berechnung`
2. Änderungen committen
3. Pull Request öffnen, Teampartner schaut drüber
4. Mergen – Tests laufen automatisch

## Prüfen vor dem Push

```bash
pytest -q
python3 tools/dashboard_<name>.py   # nur wenn ein Dashboard-Generator geändert wurde
```

## Wo dokumentieren?

| Ich habe … | Dokumentieren in |
|:--|:--|
| eine neue Datenquelle angebunden | `docs/datenlogbuch.md` (Quellen + Chronik) |
| eine Methodik- oder Technikentscheidung getroffen | `docs/entscheidungen.md` (neue Nummer E-xx) |
| einen Sensor hinzugefügt | `docs/architektur.md` (Tabelle Sensoren) + Kommentar in der YAML-Datei |
| einen Abgleich / eine Validierung gemacht | `docs/datenlogbuch.md` (Prüfungen) |
| ein neues Python-Modul geschrieben | Docstring im Modul + Test `test_<modul>.py` direkt neben dem Modul |
| ein neues Dashboard angelegt | Eintrag in `homeassistant/dashboards.yaml` + Zeile in `homeassistant/README.md` |
