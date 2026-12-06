# Changelog

## 0.5.0

- Einheitliche MDI-Symbole und feste Farben für alle erkannten Müllarten.
- Sensoren stellen `waste_key`, `icon` und `color` als Attribute bereit.
- Neue optionale Lovelace-Karte mit kompakter Gruppierung der Abholtage.
- Mehrere Müllarten am gleichen Tag werden in einer Zeile dargestellt.
- Karte erkennt die Schönmackers-Sensoren automatisch und kann optional auf eine Gemeinde oder Entity-Liste eingeschränkt werden.
- Die Custom Card wird in dieser Version separat nach `/config/www` kopiert; HACS-Frontend-Verteilung folgt später.

## 0.4.3

- Aktualisierung nicht mehr alle 12 Stunden, sondern am ersten Tag jedes Monats um 04:00 Uhr (lokale Home-Assistant-Zeitzone).
- Kein periodisches Polling durch den DataUpdateCoordinator; der monatliche Lauf wird über einen einmaligen Zeit-Callback geplant.
- Der letzte erfolgreiche Kalenderexport wird in Home Assistant gespeichert und innerhalb desselben Monats bei Neustarts wiederverwendet.
- Kalendertermine werden anhand von Abfallart und Abholzeit dedupliziert.
- Bestehende Event-UIDs bleiben bei unveränderten Terminen erhalten, auch wenn Schönmackers bei einem neuen Export andere UIDs liefert.
- Änderungen, Neuzugänge und entfallene Termine werden protokolliert.
- Unveränderte Daten lösen keine unnötigen Entity-State-Updates aus.
- Bei fehlgeschlagenem Monatsabgleich bleiben die zuletzt erfolgreich geladenen Termine verfügbar.

## 0.4.2

- Erkennt den in Home Assistant beobachteten HTTP-403 beim Abfall.IO-Bootstrap.
- Nutzt in diesem Fall den tatsächlichen Schönmackers-Widget-Endpunkt, der im Browser-HAR beim erfolgreichen init-POST bestätigt wurde.
- Ergänzt den im HAR beobachteten Browser-User-Agent für API-Aufrufe.
- Dynamische Widget-Erkennung bleibt bevorzugt; Fallback wird nur genutzt, wenn der Bootstrap blockiert oder unvollständig ist.

## 0.4.1

- API-Anfragen verwenden den im Browser bestätigten Referer https://www.schoenmackers.de/.
- Keine Gemeinde- oder Adress-IDs werden fest codiert.

## 0.4.0

- Abfall.IO-Widget-Aufbau und AJAX-Ablauf aus einer vollständigen Schönmackers-HAR-Aufzeichnung abgeleitet.
- Gemeindeauswahl dynamisch aus dem geladenen Widget-Formular.
- Mehrstufige Auswahl von Ortsteil, Straße/Abfuhrbezirk und Hausnummer.
- Formularstatus wird zwischen den AJAX-Schritten mitgeführt.
- ICS-Datei wird mit export_ics als text/calendar geladen.
- Alle vom Widget angebotenen Kalenderjahre werden importiert.

## 0.3.0

- Vektorfarbmarkierungen in mehrspaltigen PDF-Kalendern auswerten.
- Bessere Fehlermeldungen für Download- und Parserfehler.

## 0.2.0

- PDF-Fallback ergänzt und mehrspaltige Text-/Layoutauswertung verbessert.

## 0.1.0

- Erste Entwicklungsfassung mit ICS-/PDF-Parser, Kalender und Sensoren.
