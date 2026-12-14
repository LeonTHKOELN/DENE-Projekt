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
     dashboards: !include dene/homeassistant/dashboards.yaml

   # große Attribute nicht in der Datenbank speichern
   recorder:
     exclude:
       entities:
         - sensor.dene_strommix
         - sensor.dene_erzeugung
         - sensor.dene_preis
         - sensor.dene_prognose
         - sensor.dene_endkundenpreis
         - sensor.dene_wetter_pv
         - sensor.dene_waschmaschine
         - sensor.lcoe_mix_aktuell
   ```
4. Einmal neu starten. Danach bei Änderungen nur noch „Alle YAML-Konfigurationen neu laden“.

## 5. Fernzugriff (Team, von überall)

**Tailscale** (kostenlos): Add-on „Tailscale“ in Home Assistant installieren und anmelden, App auf Mac/iPhone installieren, Teammitglieder über „Invite users“ einladen. Aufruf über die `100.x.y.z`-Adresse aus der Tailscale-App. Erreichbar, solange der Mac läuft.

## 6. Fehlersuche

| Symptom | Ursache | Lösung |
|:--|:--|:--|
| „Verbindung abgelehnt“ | falscher Port oder Core startet noch | Port prüfen (`core info`), 1–2 min warten, ggf. `core restart` |
| Diagramme „Loading…“ / Kacheln „Daten werden geladen“ | Zwischenspeicher noch leer (nach Neustart einige Minuten) oder API-Fehler | Entwicklerwerkzeuge → Zustände → `sensor.dene_strommix`, Attribut `abrufe`; im Terminal testen: `cd /config/dene && PYTHONPATH=src python3 -m dene.homeassistant strommix` |
| In `abrufe` steht „HTTP 429“ | API drosselt | nichts tun – das Modul pausiert und versucht es selbst erneut |
| Alte Sensoren `sensor.energy_charts_*` „nicht mehr bereitgestellt“ | seit 03.12. ersetzt durch `sensor.dene_*` | Einstellungen → Geräte & Dienste → Entitäten → markieren → Entfernen |
| „Entity not available“ nach `git pull` | neue Sensoren noch nicht geladen | „Alle YAML-Konfigurationen neu laden“ |
| Passwort vergessen | – | im VM-Fenster: `auth reset --interactive` (englische Tastatur: `-` liegt auf ß, y/z vertauscht) |
| Neues Dashboard fehlt in der Seitenleiste | neue Dashboards werden nur beim Start geladen | Home Assistant neu starten |
| HACS-Fehler „does not work on 2026.11“ | HACS durch Marketplace ersetzt | Karten über Einstellungen → Marketplace installieren |
