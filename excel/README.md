# excel/

| Datei | Inhalt |
|:--|:--|
| `Daten-Logbuch.xlsx` | **Projekt-Excel** (AP1). Blätter: `LCOE_ISE` (LCOE aus der Literatur), `Strommix` (Kosten des Strommix 2025), `LCOE_EnergyCharts` (LCOE je Erzeugungsart für Dashboard und Python), `Quellen`. Weitere Blätter (z. B. Netzentgelte) können jederzeit ergänzt werden. |

**Automatischer Export:** Nach dem Hochladen liest die GitHub-Aktion „LCOE-CSV aus Excel“ **nur das Blatt `LCOE_EnergyCharts`**, prüft die Werte und schreibt `daten/parameter/lcoe.csv` (Reiter „Actions“). Andere Blätter werden nicht gelesen und können frei geändert werden.

Im Blatt `LCOE_EnergyCharts` nicht ändern: Blattname, Zeile 4 (technische Spaltennamen), Spalte A (Namen der API). Methodik: [daten/parameter/README.md](../daten/parameter/README.md)

**Achtung beim gemeinsamen Arbeiten:** GitHub kann zwei gleichzeitige Excel-Änderungen nicht zusammenführen – vorher kurz absprechen, wer die Datei gerade bearbeitet, und vor dem Bearbeiten immer die neueste Version herunterladen.
