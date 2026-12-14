# Entscheidungen

Warum etwas so gelöst ist. Jede Entscheidung: Kontext → Entscheidung → Begründung → Folgen. Neue Entscheidungen fortlaufend nummerieren.

---

## Methodik

### E-01 Pumpspeicher zählt nicht als erneuerbar
- **Kontext:** Energy-Charts weist Pumpspeicher-Erzeugung als eigene Quelle aus.
- **Entscheidung:** Gruppe „Sonstige“, nicht „Erneuerbar“.
- **Begründung:** Pumpspeicher speichert Netzstrom aus dem jeweiligen Mix; als erneuerbar gezählt würde Strom doppelt erfasst. Die amtliche Statistik zählt bei Pumpspeichern nur die Erzeugung aus natürlichem Zufluss als erneuerbar und weist den EE-Anteil „ohne Pumpspeichererzeugung“ aus (AG Energiebilanzen; Umweltbundesamt/AGEE-Stat).
- **Folgen:** Natürlicher Zufluss in Pumpspeicherbecken wird von Energy-Charts nicht getrennt ausgewiesen und daher konservativ mit unter „Pumpspeicher“ geführt.
- **Pumpspeicher-Verbrauch** (Strom zum Hochpumpen, API-Reihe mit „consumption“) ist Verbrauch, keine Erzeugung: im Erzeugungs-Chart wie bei Energy-Charts als negative Fläche dargestellt, in Anteilen und LCOE-Mix nicht enthalten.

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

### E-06 LCOE für alle Erzeugungsarten: Stellvertreter und „nicht im Mix“ (03.12.2026)
- **Kontext:** Für Öl, Kohlegas, Speicherwasser und Müll gibt es in unseren Quellen keine eigenen LCOE; Pumpspeicher (LCOS) enthält den Ladestrom.
- **Entscheidung (Blatt `LCOE_EnergyCharts`):**
  - Öl → Erdgas-Gasturbine (Spitzenlast, wenige Volllaststunden)
  - Kohlegas → Größenordnung wie Steinkohle, aber **nicht im Mix** (Nebenprodukt der Stahlerzeugung, wie Müll; keine LCOE-Literatur vorhanden)
  - Speicherwasser → Laufwasser 5–50 MW (natürlicher Zufluss)
  - Geothermie → Spanne der Bestandsanlagen 14–32,5 ct/kWh, abgelesen aus Eyerer et al. (2017), Abb. 3.3 (Mittelwert laut Studie 23,2); Achtung: Bestandsanlagen 2007–2017, nominal, Zins 9,3 %
  - Pumpspeicher, Müll, Kohlegas, Andere → **nicht im Mix** (Doppelzählung bzw. Nebenprodukt bzw. keine Grundlage), wie im Blatt Strommix (AP1)
- **Folgen:** Die Stellvertreter sind als „Annahme“ gekennzeichnet; ihr Anteil an der Erzeugung ist klein (Öl, Kohlegas, Geothermie, Speicherwasser zusammen meist < 3 %), die Wirkung auf den LCOE-Mix daher gering – in AP7 als Sensitivität zeigen.

---

## Technik

### E-05 Vortage in mehreren kleinen Abfragen
- **Kontext:** `/public_power` über ≥ 3 Tage lief in Timeouts.
- **Entscheidung:** drei Abfragen (vor 4–3 Tagen, vorgestern, gestern+heute); Vortage nur alle 6 h.
- **Folgen:** `energy_charts.zusammenfuehren()` setzt die Stücke zusammen; fehlt ein Stück, bleibt dort eine Lücke.

### E-07 Gestapelte Flächen durch kumulierte Reihen
- **Kontext:** Die apexcharts-card stapelt Flächen mit `data_generator` nicht zuverlässig.
- **Entscheidung:** Jede Reihe liefert die kumulierte Summe bis zu ihrer Schicht; gezeichnet wird von oben nach unten; der Tooltip rechnet den Einzelwert zurück.

### E-08 Gemeinsames Zeitraster für Ist und Prognose
- **Entscheidung:** Alle Reihen des Erzeugungs-Charts liefern Werte auf denselben Zeitpunkten (fehlende = `null`), sonst passen Tooltip-Werte nicht zu den Flächen.

### E-09 Dashboard wird erzeugt, nicht von Hand geschrieben
- **Begründung:** 15 Erzeugungsarten × mehrere Karten – Farben, Reihenfolge und Zeitachsen müssen überall identisch sein. Eine Quelle der Wahrheit: `tools/dashboard_strommix.py`.

### E-10 Rechenlogik in Python, Home Assistant zeigt nur an (umgesetzt 03.12.2026)
- **Kontext:** AP8 verlangt, dass die Modelle als Python-Module in Home Assistant eingebunden werden; AP1–7 verlangen Python. Bis 03.12. rechneten Jinja-Templates und JavaScript im Dashboard – nicht testbar, schwer nachvollziehbar.
- **Entscheidung:** Abruf und alle Berechnungen in `src/dene/`; Home Assistant ruft `python3 -m dene.homeassistant` über `command_line`-Sensoren auf. Nur Standardbibliothek, damit es ohne Zusatzpakete in Home Assistant läuft.
- **Folgen:** Berechnungen sind mit `pytest` geprüft; Streamlit und Auswertungen können dieselben Module nutzen. Die alten REST-Sensoren `sensor.energy_charts_*` und `sensor.lcoe_parameter` entfallen.

### E-11 Projekt-Excel als einzige LCOE-Quelle, CSV als Schnittstelle
- **Entscheidung:** Seit 03.12.2026 ist `excel/Daten-Logbuch.xlsx` (AP1-Excel) die einzige Stelle für LCOE-Werte; das Blatt `LCOE_EnergyCharts` verweist per Formel auf `LCOE_ISE` und `Strommix`.
- **Begründung:** AP1-Bericht und Dashboard nutzen garantiert dieselben Werte. Die GitHub-Aktion liest nur dieses eine Blatt, prüft die Werte (Quelle ist Pflicht) und erzeugt die CSV – weitere Blätter stören nicht.

### E-12 Erzeugungsdaten mit ca. 2 h Verzug
- **Kontext:** Energy-Charts veröffentlicht Ist-Werte verzögert.
- **Entscheidung:** „Stand“ wird überall angezeigt; Prognosen rechts von „jetzt“. Für die spätere Optimierung (AP7) Prognosen und Day-Ahead-Preise statt Ist-Daten verwenden.

### E-13 Ordnerstruktur: Code nach Fachmodul, Auswertungen nach AP
- **Entscheidung:** Rechenlogik in `src/dene/<modul>/`, Ergebnisse und Grafiken in `auswertungen/apN/`.
- **Begründung:** Module hängen über AP-Grenzen zusammen (die Optimierung in AP7 nutzt die Kostenfunktion aus AP6) – AP-Ordner für Code würden zu Querverweisen führen. Für die Abgabe ist dagegen die Zuordnung zum AP wichtig.
- **Namen:** Standardordner englisch (`src`, `tests`, `docs`), damit Werkzeuge sie finden; Fachliches deutsch.
- **Dashboards:** Liste in `homeassistant/dashboards.yaml` im Repo, damit weitere Dashboards ohne Änderung an `configuration.yaml` hinzukommen.

### E-14 Nur vollständige Viertelstunden auswerten
- **Kontext:** 03.12.2026, 13:15 Uhr: Dashboard zeigte 14,9 % Erneuerbare, Prüfwert von Energy-Charts 26,3 %. Ursache: Energy-Charts veröffentlicht Erzeugungsarten unterschiedlich schnell; für die jüngste Viertelstunde lagen Kohle und Gas vor, Wind noch nicht – fehlender Wind wurde als 0 gezählt.
- **Entscheidung:** Kennzahlen, LCOE-Zeitreihe und Erzeugungsdiagramm enden an der letzten Viertelstunde, in der alle Erzeugungsarten gemeldet sind (`strommix.letzter_vollstaendiger_index`). Arten ohne einen einzigen Wert im Zeitraum werden dabei ignoriert.
- **Folgen:** Der „Stand“ liegt ggf. etwas weiter zurück, die Werte sind aber konsistent. Abgleich mit dem Prüfwert im Dashboard.

### E-19 Waschmaschine: beste Startvorwahl nach Endkundenpreis (14.12.2026)
- **Kontext:** Erstes reales Flexibilitätsbeispiel (AP5): Miele W1 mit Startvorwahl bis 24 h, Programm QuickPowerWash, 57 min.
- **Entscheidung:** Für jede einstellbare Startvorwahl (bis 3 h in 30-min-, danach in 1-h-Schritten) werden die Kosten einer Wäsche aus dem Endkundenpreis je Viertelstunde berechnet, anteilig nach Überlappung; empfohlen wird die günstigste (bei Gleichstand die früheste). Nur Startzeiten, deren ganze Wäsche in bekannte Day-Ahead-Preise fällt.
- **Annahmen:** Leistung gleichmäßig über die Laufzeit (real: Heizphase am Anfang); Energie je Wäsche 0,9 kWh als Platzhalter bis zur Messung; Raster der Startvorwahl aus einer Miele-Gebrauchsanweisung eines W1-Modells mit 7-Segment-Anzeige, am eigenen Gerät zu prüfen. Alle Werte in `daten/parameter/waschmaschine.csv`.
- **Folgen:** Ersparnis ist nur mit dynamischem Tarif real. Gleiches Schema (Energie, Dauer, erlaubte Startzeiten) ist die Grundform für Spülmaschine/EV in AP5/AP7; ein gemessenes Lastprofil kann die Gleichverteilung später ersetzen.

### E-18 PV-Wetter aus Open-Meteo (DWD ICON), nur Photovoltaik (10.12.2026)
- **Kontext:** Für AP4 (PV-Ertrag) und die Einordnung der Erzeugung werden Einstrahlungsdaten gebraucht. Wind wurde bewusst weggelassen (Kohorte 1 = Haushalte, PV ist die relevante Erzeugung).
- **Entscheidung:** Open-Meteo-Endpunkt `dwd-icon` (Modelle des DWD, ICON-D2 mit 15-min-Werten), weil er ohne Schlüssel Viertelstundenwerte und die Einstrahlung auf die geneigte Modulebene (GTI) liefert. Standort Köln, 30° Süd als Annahme (`daten/parameter/pv_standort.csv`).
- **Alternativen:** DWD Open Data direkt (GRIB-Dateien, aufwendig zu verarbeiten); Bright Sky (DWD-Daten, aber stündlich); PVGIS (nur langjährige Mittel, gut für die Jahressimulation in AP4).
- **Folgen:** Es sind Modell- und Prognosewerte. Für die Jahressimulation in AP4 braucht es eine historische Reihe (z. B. DWD-Stationsmessungen oder PVGIS) – getrennt von diesem Live-Reiter.

### E-17 Endkundenpreis je Viertelstunde, umschaltbar Standard / § 14a Modul 3 (09.12.2026)
- **Kontext:** AP1 verlangt die Zerlegung des Strompreises und die Einordnung von § 14a EnWG; im Dashboard war bisher nur der Börsenpreis sichtbar.
- **Entscheidung:** Neuer Reiter „Strompreis“: Haushaltspreis brutto je Viertelstunde = (Day-Ahead + Lieferantenaufschlag + Netzentgelt + Umlagen + Stromsteuer/Konzessionsabgabe) × 1,19. Netzentgelt per Schalter Standard (RheinNetz 2026, 3,78 ct/kWh) oder Modul 3 (NT/ST/HT). Werte aus der Excel (Blatt `Tarif_Export` → `daten/parameter/tarif.csv`), Berechnung in `src/dene/endkundenpreis.py`.
- **Abgrenzung:** Nur Arbeitspreise. Grundpreise, Messstellenbetrieb und Modul-1-Pauschale sind Fixkosten und werden in AP6 getrennt behandelt. Lieferantenaufschlag ist eine offene Annahme (vorerst 0).
- **Folgen:** Dieselbe Funktion `zeitreihe()` kann in AP6/AP7 als Bezugspreis der Kostenfunktion dienen.

### E-16 Nur Lastprognose, keine Erzeugungsprognose (03.12.2026)
- **Kontext:** Die Energy-Charts-API liefert Prognosen nur für Wind, Solar und Last; die „geplant“-Werte konventioneller Kraftwerke auf energy-charts.info sind über die API nicht verfügbar. Eine Prognose nur für Wind und Solar wirkte unvollständig.
- **Entscheidung:** Im Dashboard wird nur die Lastprognose (Day-Ahead) gezeigt; Wind-, Solar- und Residuallast-Prognose sind entfernt.
- **Folgen:** Weniger API-Abfragen. Für AP7 kann die Erzeugungsprognose wieder ergänzt werden (z. B. über ENTSO-E); der Code dafür liegt in der Git-Historie.
