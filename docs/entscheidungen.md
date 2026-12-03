# Entscheidungen

Warum etwas so gelöst ist. Jede Entscheidung: Kontext → Entscheidung → Begründung → Folgen. Neue Entscheidungen fortlaufend nummerieren.

---

## Methodik

### E-01 Pumpspeicher zählt nicht als erneuerbar
- **Kontext:** Energy-Charts weist Pumpspeicher-Erzeugung als eigene Quelle aus.
- **Entscheidung:** Gruppe „Sonstige“, nicht „Erneuerbar“.
- **Begründung:** Pumpspeicher speichert Netzstrom aus dem jeweiligen Mix; als erneuerbar gezählt würde Strom doppelt erfasst. Die amtliche Statistik zählt bei Pumpspeichern nur die Erzeugung aus natürlichem Zufluss als erneuerbar und weist den EE-Anteil „ohne Pumpspeichererzeugung“ aus (AG Energiebilanzen; Umweltbundesamt/AGEE-Stat).
- **Folgen:** Natürlicher Zufluss in Pumpspeicherbecken wird von Energy-Charts nicht getrennt ausgewiesen und daher konservativ mit unter „Pumpspeicher“ geführt.

### E-02 Laufwasser und Speicherwasser zählen als erneuerbar
- **Begründung:** Energie aus Flussströmung bzw. natürlichem Zufluss (Regen, Schnee); kein Netzstrom eingespeichert. Entspricht der amtlichen Abgrenzung „Lauf- und Speicherwasser“.

### E-03 Müll vollständig unter „Sonstige“ (offen)
- **Kontext:** Die amtliche Statistik setzt den biogenen Anteil des Abfalls mit 50 % an und zählt ihn als erneuerbar.
- **Stand:** Bei uns noch vollständig „Sonstige“ → EE-Anteil leicht unterschätzt (ca. 1 Prozentpunkt bei ~2 % Müllanteil).
- **Vorschlag:** 50/50 aufteilen (Entscheidung offen).

### E-04 LCOE als Vollkosten von Neuanlagen, Vergleich mit dem Börsenpreis
- **Entscheidung:** LCOE-Startwerte aus Fraunhofer ISE (2024), gewichtet mit der aktuellen Erzeugung.
- **Grenzen:** LCOE gelten für **Neuanlagen**; der Bestand ist überwiegend abgeschrieben. Der Börsenpreis folgt den **Grenzkosten** (Merit-Order), LCOE sind **Vollkosten** – der Vergleich zeigt, ob Markterlöse die Vollkosten eines Neubaus mit diesem Mix decken würden, nicht „was Strom kostet“.
- **Offen (AP1):** Eigene LCOE-Berechnung nach der Annuitätenmethode; Fraunhofer-Werte dann als Validierung.

### E-06 Proxys und Ausschlüsse bei fehlenden LCOE (Vorschlag, offen)
- Öl → Proxy Gasturbine (Spitzenlast, wenige Betriebsstunden)
- Kohlegas → Proxy Steinkohle (Dampfkraftwerk, sehr hohe CO₂-Intensität; Khallaghi et al. 2022)
- Pumpspeicher → Speicherkosten zweiteilig: Speicheraufschlag (LCOS ohne Ladestrom, z. B. Schmidt et al. 2019) + LCOE-Mix ÷ Wirkungsgrad – vermeidet Doppelzählung des Ladestroms
- Müll, Andere → nicht gewichtet (Nebenprodukt der Entsorgung bzw. nicht definierte Sammelkategorie)
- Wirkung der Proxy-Wahl auf den LCOE-Mix: Größenordnung Hundertstel ct/kWh (Sensitivität in AP7 zeigen)

---

## Technik

### E-05 Vortage in mehreren kleinen Abfragen
- **Kontext:** `/public_power` über ≥ 3 Tage lief in Timeouts.
- **Entscheidung:** drei Sensoren (vor 4–3 Tagen, vorgestern, gestern+heute); Vortage nur alle 6 h.
- **Folgen:** Das Dashboard führt die Stücke zusammen (`MERGE` in `tools/dashboard_strommix.py`); fehlt ein Stück, bleibt dort eine Lücke.

### E-07 Gestapelte Flächen durch kumulierte Reihen
- **Kontext:** Die apexcharts-card stapelt Flächen mit `data_generator` nicht zuverlässig.
- **Entscheidung:** Jede Reihe liefert die kumulierte Summe bis zu ihrer Schicht; gezeichnet wird von oben nach unten; der Tooltip rechnet den Einzelwert zurück.

### E-08 Gemeinsames Zeitraster für Ist und Prognose
- **Entscheidung:** Alle Reihen des Erzeugungs-Charts liefern Werte auf denselben Zeitpunkten (fehlende = `null`), sonst passen Tooltip-Werte nicht zu den Flächen.

### E-09 Dashboard wird erzeugt, nicht von Hand geschrieben
- **Begründung:** 15 Erzeugungsarten × mehrere Karten – Farben, Reihenfolge und Zeitachsen müssen überall identisch sein. Eine Quelle der Wahrheit: `tools/dashboard_strommix.py`.

### E-10 Rechenlogik vorerst in Home-Assistant-Templates (Übergang)
- **Kontext:** AP8 verlangt, dass die Modelle als Python-Module in Home Assistant eingebunden werden; AP1–7 verlangen Python.
- **Stand:** Kennzahlen werden derzeit in Jinja-Templates berechnet (schnell sichtbar, gut zum Prototyping).
- **Plan:** Berechnungen in Python-Module überführen, die Streamlit (AP1–7) und Home Assistant (AP8) gemeinsam nutzen.

### E-11 LCOE-Stammdaten in Excel, CSV als Schnittstelle
- **Begründung:** Excel ist für das Team am einfachsten zu pflegen; Home Assistant liest CSV. Die GitHub-Aktion erzeugt die CSV und prüft die Werte – keine Abschreibfehler, Quelle ist Pflicht.

### E-12 Erzeugungsdaten mit ca. 2 h Verzug
- **Kontext:** Energy-Charts veröffentlicht Ist-Werte verzögert.
- **Entscheidung:** „Stand“ wird überall angezeigt; Prognosen rechts von „jetzt“. Für die spätere Optimierung (AP7) Prognosen und Day-Ahead-Preise statt Ist-Daten verwenden.

### E-13 Ordnerstruktur: Code nach Fachmodul, Auswertungen nach AP
- **Entscheidung:** Rechenlogik in `src/dene/<modul>/`, Ergebnisse und Grafiken in `auswertungen/apN/`.
- **Begründung:** Module hängen über AP-Grenzen zusammen (die Optimierung in AP7 nutzt die Kostenfunktion aus AP6) – AP-Ordner für Code würden zu Querverweisen führen. Für die Abgabe ist dagegen die Zuordnung zum AP wichtig.
- **Namen:** Standardordner englisch (`src`, `tests`, `docs`), damit Werkzeuge sie finden; Fachliches deutsch.
- **Dashboards:** Liste in `homeassistant/dashboards.yaml` im Repo, damit weitere Dashboards ohne Änderung an `configuration.yaml` hinzukommen.
