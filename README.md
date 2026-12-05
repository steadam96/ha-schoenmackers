# Schönmackers Abfallkalender für Home Assistant

**Version 0.4.3 – monatlicher, differenzbasierter Kalenderabgleich**

Custom Integration für Home Assistant zum automatischen Abruf des offiziellen Schönmackers-Abfallkalenders.

## Funktionen

- Dynamische Auswahl von Gemeinde, Ortsteil, Straße/Abfuhrbezirk und Hausnummer
- Abruf der Kalenderdaten über den offiziellen ICS-Export des eingebetteten Abfall.IO-Widgets
- Gemeinsame Kalenderentität mit den importierten Abholterminen
- Sensoren für Restmüll, Bioabfall, Leichtverpackungen, Papier, Schadstoffe und weitere erkannte Fraktionen
- Monatlicher Kalenderabgleich am 1. des Monats um 04:00 Uhr (Home-Assistant-Zeitzone)
- Differenzabgleich: neue, geänderte und entfallene Termine werden erkannt
- Unveränderte Termine behalten ihre bestehende UID und lösen keine unnötigen State-Updates aus
- Doppelte Termine werden anhand der Abfallart und des Abholdatums/-zeitpunkts zusammengeführt
- Kalenderdaten werden persistent zwischengespeichert, damit Neustarts keine unnötigen Downloads auslösen
- Bei fehlgeschlagenem Abruf bleiben die zuletzt gültigen Termine aktiv
- PDF-Parser als zusätzlicher Datenquellen-Fallback

## Aktualisierungsverhalten

Beim erstmaligen Einrichten wird der Kalender geladen. Danach erfolgt die Prüfung am **ersten Tag jedes Monats um 04:00 Uhr**.

Der zuletzt erfolgreich geladene Kalender und der Zeitpunkt der Prüfung werden lokal gespeichert. Beim Neustart von Home Assistant innerhalb desselben Monats wird dieser Cache verwendet, statt Schönmackers erneut abzufragen.

Schönmackers stellt keinen inkrementellen Änderungs-Endpunkt bereit. Deshalb muss die Integration bei der monatlichen Prüfung den aktuellen ICS-Export erneut herunterladen und vergleichen. Das bedeutet jedoch nicht, dass Termine in Home Assistant erneut als neue Termine angelegt werden: Die Kalenderentität ist schreibgeschützt, bestehende Event-UIDs werden stabil gehalten und nur tatsächlich geänderte Daten werden an die Entitäten weitergegeben.

Im Protokoll wird die Differenz zusammengefasst, zum Beispiel: 2 neu, 1 geändert, 1 entfernt, 104 unverändert.

## Installation

1. Den Ordner custom_components/schoenmackers in das Home-Assistant-Konfigurationsverzeichnis unter /config/custom_components/ kopieren.
2. Home Assistant Core neu starten.
3. Unter Einstellungen → Geräte & Dienste → Integration hinzufügen nach Schönmackers Abfallkalender suchen.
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
- Parser-, Änderungs- und Regressionstests liegen im Verzeichnis tests/

## HACS

Das Repository ist als HACS-Custom-Repository vom Typ Integration vorbereitet. Bis zur Aufnahme in den offiziellen HACS-Store kann es über HACS → ⋮ → Benutzerdefinierte Repositories hinzugefügt werden.

## Hinweise

Dieses Projekt ist unabhängig und nicht mit Schönmackers oder Abfall.IO verbunden.
