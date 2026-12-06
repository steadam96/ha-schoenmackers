# Schönmackers Abfallkalender für Home Assistant

**Version 0.5.0 – Farbsymbole und optionale Lovelace-Karte**

Custom Integration für Home Assistant zum automatischen Abruf des offiziellen Schönmackers-Abfallkalenders.

## Funktionen

- Dynamische Auswahl von Gemeinde, Ortsteil, Straße/Abfuhrbezirk und Hausnummer
- Abruf der Kalenderdaten über den offiziellen ICS-Export des eingebetteten Abfall.IO-Widgets
- Gemeinsame Kalenderentität mit den importierten Abholterminen
- Eigenständige Sensoren für Restmüll, Bioabfall, Leichtverpackungen, Papier, Schadstoffe und weitere erkannte Fraktionen
- Einheitliche MDI-Symbole und Farbcodes für alle Müllarten
- Monatlicher Kalenderabgleich am 1. des Monats um 04:00 Uhr (Home-Assistant-Zeitzone)
- Differenzabgleich: neue, geänderte und entfallene Termine werden erkannt
- Unveränderte Termine behalten ihre bestehende UID und lösen keine unnötigen State-Updates aus
- Doppelte Termine werden anhand der Abfallart und des Abholdatums/-zeitpunkts zusammengeführt
- Kalenderdaten werden persistent zwischengespeichert, damit Neustarts keine unnötigen Downloads auslösen
- Bei fehlgeschlagenem Abruf bleiben die zuletzt gültigen Termine aktiv
- Optionale, kompakte Lovelace-Karte

## Farben und Symbole

| Müllart | MDI-Symbol | Farbe |
|---|---|---|
| Restmüll | `mdi:trash-can-outline` | Grau `#616161` |
| Bioabfall | `mdi:leaf` | Grün `#388E3C` |
| Gelbe Tonne / Leichtverpackungen | `mdi:recycle` | Gelb `#D6A500` |
| Papier | `mdi:newspaper-variant-outline` | Blau `#1976D2` |
| Schadstoffe | `mdi:biohazard` | Rot-Orange `#D84315` |
| Tannenbaum | `mdi:pine-tree` | Dunkelgrün `#2E7D32` |
| Grünschnitt | `mdi:tree` | Grün `#558B2F` |
| Sperrmüll | `mdi:sofa-outline` | Violett `#7B1FA2` |

Die Farben und Symbole werden auch als Sensorattribute `color`, `icon` und `waste_key` bereitgestellt. So können eigene Dashboards und Karten sie ebenfalls verwenden. Die Standardfarben der Home-Assistant-Karten können weiterhin vom jeweiligen Dashboard-Theme bestimmt werden; die mitgelieferte Schönmackers-Karte verwendet die festgelegte Palette.

## Optionale Lovelace-Karte

Die Integration und ihre Sensoren funktionieren vollständig ohne die Custom Card. Die Karte ist eine zusätzliche, kompakte Übersicht: Abholtage werden gruppiert, und mehrere Müllarten am selben Tag erscheinen gemeinsam in einer Zeile.

### Manuelle Installation der Karte

Die Karte liegt im Repository unter `lovelace/schoenmackers-waste-card.js`.

1. Erstelle in Home Assistant das Verzeichnis `/config/www`, falls es noch nicht existiert.
2. Kopiere `schoenmackers-waste-card.js` aus dem Repository nach `/config/www/schoenmackers-waste-card.js`.
3. Öffne **Einstellungen → Dashboards → Ressourcen** und füge hinzu:
   - URL: `/local/schoenmackers-waste-card.js`
   - Ressourcentyp: **JavaScript-Modul**
4. Lade das Dashboard neu.

### Kartenkonfiguration

```yaml
type: custom:schoenmackers-waste-card
title: Müllkalender
municipality: Alpen
max_dates: 5
```

- `title`: Überschrift der Karte.
- `municipality`: optionale Filterung auf eine Gemeinde. Ohne Angabe werden passende Sensoren aller eingerichteten Gemeinden gefunden.
- `max_dates`: Anzahl der angezeigten Abholtage (1 bis 14, Standard 5).
- `entity_ids`: optional eine Liste der Sensor-Entity-IDs, die angezeigt werden sollen.

Beispiel mit selbst ausgewählten Sensoren:

```yaml
type: custom:schoenmackers-waste-card
title: Unsere Müllabfuhr
entity_ids:
  - sensor.schoenmackers_bio
  - sensor.schoenmackers_papier
  - sensor.schoenmackers_restmuell
max_dates: 4
```

Die Entity-IDs im Beispiel müssen gegebenenfalls an die von Home Assistant tatsächlich vergebenen IDs angepasst werden.

**Hinweis:** Die Lovelace-Datei wird in Version 0.5.0 noch separat manuell nach `/config/www` kopiert. Sie wird nicht automatisch mit der HACS-Installation der Integration installiert.

## Aktualisierungsverhalten

Beim erstmaligen Einrichten wird der Kalender geladen. Danach erfolgt die Prüfung am **ersten Tag jedes Monats um 04:00 Uhr**.

Der zuletzt erfolgreich geladene Kalender und der Zeitpunkt der Prüfung werden lokal gespeichert. Beim Neustart von Home Assistant innerhalb desselben Monats wird dieser Cache verwendet, statt Schönmackers erneut abzufragen.

Schönmackers stellt keinen inkrementellen Änderungs-Endpunkt bereit. Deshalb muss die Integration bei der monatlichen Prüfung den aktuellen ICS-Export erneut herunterladen und vergleichen. Das bedeutet jedoch nicht, dass Termine in Home Assistant erneut als neue Termine angelegt werden: Die Kalenderentität ist schreibgeschützt, bestehende Event-UIDs werden stabil gehalten und nur tatsächlich geänderte Daten werden an die Entitäten weitergegeben.

## Installation der Integration

1. Den Ordner `custom_components/schoenmackers` in das Home-Assistant-Konfigurationsverzeichnis unter `/config/custom_components/` kopieren.
2. Home Assistant Core neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Schönmackers Abfallkalender** suchen.
4. Gemeinde, Ortsteil, Straße/Abfuhrbezirk und Hausnummer auswählen.

Die ICS-Datei wird beim Abruf dynamisch erzeugt. Es ist kein manuell gepflegter ICS-Link erforderlich.

## Datenquelle

- ICS-Kalender: https://www.schoenmackers.de/rund-um-service/muellalarm/
- Abfallkalender-Übersicht: https://www.schoenmackers.de/rund-um-service-abfallkalender/

Das ICS-Formular verwendet einen mehrstufigen Auswahlprozess über das Abfall.IO-Widget. Gemeinde-, Ortsteil-, Straßen- und Hausnummernoptionen werden dynamisch geladen.

## Kompatibilität und Teststatus

- Entwickelt für Home Assistant Core 2026.11.x
- Live-Test der Einrichtung, Entitäten und Kalenderbefüllung erfolgreich mit Gemeinde Alpen (Home Assistant Core 2026.11.3)
- Weitere Schönmackers-Gemeinden müssen noch separat validiert werden
- Parser-, Änderungs- und Regressionstests liegen im Verzeichnis `tests/`

## HACS

Das Repository ist als HACS-Custom-Repository vom Typ **Integration** vorbereitet. Bis zur Aufnahme in den offiziellen HACS-Store kann es über **HACS → ⋮ → Benutzerdefinierte Repositories** hinzugefügt werden.

## Hinweise

Dieses Projekt ist unabhängig und nicht mit Schönmackers oder Abfall.IO verbunden.
