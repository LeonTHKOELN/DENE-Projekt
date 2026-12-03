# excel/

| Datei | Inhalt |
|:--|:--|
| `Daten-Logbuch.xlsx` | **Projekt-Excel** (AP1). Weitere Blätter können jederzeit ergänzt werden. |

| Blatt | Inhalt (AP1-Kapitel) |
|:--|:--|
| `LCOE_ISE` | LCOE aus der Literatur, heute und 2045 (Kap. 1) |
| `Strommix` | mittlere Erzeugungskosten des Strommix 2025 (Kap. 1.3) |
| `LCOE_EnergyCharts` | LCOE je Erzeugungsart für Dashboard und Python – **wird automatisch exportiert** |
| `Netzentgelt_StromNEV` | Systematik, Kostenstellen, Kostenträger, Rechner Entgeltbildung (Kap. 2) |
| `Netzentgelt_14a` | Festlegungen, Steuerung, Rechner Module 1–3 (Kap. 3) |
| `Strompreis_2026` | Bestandteile Haushaltsstrompreis mit Diagramm (Kap. 4.1) |
| `Boerse_MeritOrder` | Börsenpreis 2025, Bezugspreisformel AP6, Grenzkosten-Rechner (Kap. 4.2–4.5) |
| `Quellen` | alle Quellen mit Link |
| `Offene_Punkte` | beim Übertragen aufgefallene Lücken im Word-Dokument |

**Automatischer Export:** Nach dem Hochladen liest die GitHub-Aktion „LCOE-CSV aus Excel“ **nur das Blatt `LCOE_EnergyCharts`**, prüft die Werte und schreibt `daten/parameter/lcoe.csv` (Reiter „Actions“). Andere Blätter werden nicht gelesen und können frei geändert werden.

Im Blatt `LCOE_EnergyCharts` nicht ändern: Blattname, Zeile 4 (technische Spaltennamen), Spalte A (Namen der API). Methodik: [daten/parameter/README.md](../daten/parameter/README.md)

**Achtung beim gemeinsamen Arbeiten:** GitHub kann zwei gleichzeitige Excel-Änderungen nicht zusammenführen – vorher kurz absprechen, wer die Datei gerade bearbeitet, und vor dem Bearbeiten immer die neueste Version herunterladen.
