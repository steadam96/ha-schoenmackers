# Schönmackers Abfallkalender für Home Assistant

**Version 0.4.2 – erste erfolgreiche Live-Validierung in Alpen, mehrere andere gemeinden und bereiche manuell überprüft**
Mit KI erstellt

Custom Integration für Home Assistant zum automatischen Abruf des offiziellen Schönmackers-Abfallkalenders.

## Funktionen

- Dynamische Auswahl von Gemeinde, Ortsteil, Straße/Abfuhrbezirk und Hausnummer
- Abruf der Kalenderdaten über den offiziellen ICS-Export des eingebetteten Abfall.IO-Widgets
- Gemeinsame Kalenderentität mit den importierten Abholterminen
- Sensoren für Restmüll, Bioabfall, Leichtverpackungen, Papier, Schadstoffe und weitere erkannte Fraktionen
- Automatische Aktualisierung des Kalenders
- PDF-Parser als zusätzlicher Datenquellen-Fallback

## Installation

1. Den Ordner `custom_components/schoenmackers` in das Home-Assistant-Konfigurationsverzeichnis unter `/config/custom_components/` kopieren.
2. Home Assistant Core neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Schönmackers Abfallkalender** suchen.
4. Gemeinde, Ortsteil, Straße/Abfuhrbezirk und Hausnummer auswählen.

Die ICS-Datei wird beim Abruf dynamisch erzeugt. Es ist kein manuell gepflegter ICS-Link erforderlich.

## Datenquelle und technische Umsetzung

Die Integration verwendet die offizielle Schönmackers-Seite:

- ICS-Kalender: https://www.schoenmackers.de/rund-um-service/muellalarm/
- Abfallkalender-Übersicht: https://www.schoenmackers.de/rund-um-service-abfallkalender/

Der ICS-Export erfolgt über das mehrstufige Formular des eingebetteten Abfall.IO-Widgets. Gemeinde-, Ortsteil-, Straßen- und Hausnummernoptionen werden dynamisch aus dem Widget geladen.

## Kompatibilität und Teststatus

- Entwickelt für Home Assistant Core 2026.11.x
- Live-Test der Einrichtung, Entitäten und Kalenderbefüllung erfolgreich mit Gemeinde Alpen (Home Assistant Core 2026.11.3)
- Weitere Schönmackers-Gemeinden müssen noch separat validiert werden
- Die lokalen Parser- und Regressionstests liegen im Verzeichnis `tests/`

## HACS

Das Repository ist als HACS-Custom-Repository vom Typ **Integration** vorbereitet. Bis zur Aufnahme in den offiziellen HACS-Store kann es über **HACS → ⋮ → Benutzerdefinierte Repositories** hinzugefügt werden.

## Hinweise

Dieses Projekt ist unabhängig und nicht mit Schönmackers oder Abfall.IO verbunden.
