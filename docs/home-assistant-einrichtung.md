# Home Assistant einrichten

Getestet mit Home Assistant OS 18.4 / Core 2026.11.3 in VirtualBox auf einem MacBook Pro 2020 (Intel).

## 1. Installation (macOS, Intel)

1. VirtualBox von <https://www.virtualbox.org/wiki/Downloads> („macOS / Intel hosts“) installieren.
2. Image laden: <https://www.home-assistant.io/installation/macos> → „VirtualBox (Intel chip) (.vdi)“ und entpacken. Nicht auf einem iCloud-synchronisierten Schreibtisch entpacken (Rechteproblem).
3. VirtualBox → Neu: Name „Home Assistant“, Linux / Oracle Linux (64-bit), ISO leer, 2 GB RAM, 2 CPUs, vorhandene `.vdi` als Festplatte. Unter System **EFI aktivieren**.

## 2. Netzwerk – funktioniert zu Hause und in der Uni

| Adapter | Einstellung | Zweck |
|:--|:--|:--|
| Adapter 1 | **NAT** | Internet für die VM (über den Mac, in jedem WLAN) |
| Adapter 2 | **Host-only-Netzwerk** | Zugriff vom Mac auf die VM |

Host-only-Netzwerk einmalig anlegen: VirtualBox → Werkzeuge → Netzwerk-Manager → Host-only-Netzwerke → Erstellen.

Nach dem Start zeigt das VM-Fenster zwei Adressen: `10.0.2.15` (Internet) und `192.168.56.x` (Zugriff vom Mac).

> Die Netzwerkbrücke funktioniert in eduroam meist nicht – daher NAT + Host-only.

## 3. Aufruf

Bei uns läuft Home Assistant auf **Port 80** (`ha core info` zeigt `port: 80`):

- Auf dem eigenen Mac: `http://192.168.56.2/dene-strommix/strommix`
- Standard wäre Port 8123 (`http://…:8123`) – bei Abweichungen `core info` im VM-Fenster prüfen.

## 4. Repository und Karten

1. Einstellungen → Marketplace → **apexcharts-card** installieren.
2. Add-on **Terminal & SSH** installieren und öffnen:
   ```bash
   cd /config
   git clone https://github.com/LeonTHKOELN/DENE-Projekt.git dene
   ```
3. `configuration.yaml` ergänzen:
   ```yaml
   homeassistant:
     packages: !include_dir_named dene/homeassistant/packages

   lovelace:
     dashboards:
       dene-strommix:
         mode: yaml
         title: Strommix
         icon: mdi:transmission-tower
         show_in_sidebar: true
         filename: dene/homeassistant/dashboards/strommix.yaml

   # große Attribute nicht in der Datenbank speichern
   recorder:
     exclude:
       entities:
         - sensor.energy_charts_public_power
         - sensor.energy_charts_public_power_woche
         - sensor.energy_charts_public_power_vortag
         - sensor.energy_charts_day_ahead
         - sensor.energy_charts_prognose_solar
         - sensor.energy_charts_prognose_wind_onshore
         - sensor.energy_charts_prognose_wind_offshore
         - sensor.energy_charts_prognose_last
         - sensor.lcoe_parameter
         - sensor.lcoe_mix_aktuell
   ```
4. Einmal neu starten, danach bei Änderungen nur noch „Alle YAML-Konfigurationen neu laden“.

## 5. Fernzugriff (Team, von überall)

**Tailscale** (kostenlos): Add-on „Tailscale“ in Home Assistant installieren und anmelden, App auf Mac/iPhone installieren, Teammitglieder über „Invite users“ einladen. Aufruf über die `100.x.y.z`-Adresse aus der Tailscale-App. Erreichbar, solange der Mac läuft.

## 6. Fehlersuche

| Symptom | Ursache | Lösung |
|:--|:--|:--|
| „Verbindung abgelehnt“ | falscher Port oder Core startet noch | Port prüfen (`core info`), 1–2 min warten, ggf. `core restart` |
| Diagramme „Loading…“ / Kacheln „Daten werden geladen“ | REST-Sensoren ohne Daten | Entwicklerwerkzeuge → Zustände prüfen; Protokoll: `ha core logs \| grep -i rest \| tail` |
| `Timeout while fetching data` | API drosselt / Abfrage zu groß | nicht mehrfach neu starten, 15 min warten, dann YAML neu laden |
| „Entity not available“ nach `git pull` | neue Sensoren noch nicht geladen | „Alle YAML-Konfigurationen neu laden“ |
| Passwort vergessen | – | im VM-Fenster: `auth reset --interactive` (englische Tastatur: `-` liegt auf ß, y/z vertauscht) |
| HACS-Fehler „does not work on 2026.11“ | HACS durch Marketplace ersetzt | Karten über Einstellungen → Marketplace installieren |
