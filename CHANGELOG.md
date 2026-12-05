# Changelog

## 0.4.2

- Erkennt den in Home Assistant beobachteten HTTP-403 beim Abfall.IO-Bootstrap.
- Nutzt in diesem Fall den tatsächlichen Schönmackers-Widget-Endpunkt (`wurl`), der im Browser-HAR beim erfolgreichen `init`-POST bestätigt wurde.
- Ergänzt den im HAR beobachteten Browser-User-Agent für API-Aufrufe.
- Dynamische Widget-Erkennung bleibt bevorzugt; Fallback wird nur genutzt, wenn der Bootstrap blockiert oder unvollständig ist.

## 0.4.1

- API-Anfragen verwenden jetzt den in der Browser-Aufzeichnung bestätigten Referer `https://www.schoenmackers.de/` statt der Unterseite `/rund-um-service/muellalarm/`.
- Der Abruf der Widget-Einbettung bleibt dynamisch; keine Gemeinde- oder Adress-IDs werden fest codiert.

## 0.4.0

- Abfall.IO-Widget-Aufbau und AJAX-Ablauf aus einer vollständigen Schönmackers-HAR-Aufzeichnung abgeleitet.
- Gemeindeauswahl dynamisch aus dem geladenen Widget-Formular.
- Mehrstufige Auswahl von Ortsteil, Straße/Abfuhrbezirk und Hausnummer.
- Formularstatus (`f_posts_json[]`) wird zwischen den AJAX-Schritten mitgeführt.
- Fraktionen/Abfallarten werden über `auswahl_fraktionen_set` übernommen.
- ICS-Datei wird mit `export_ics` als `text/calendar` geladen.
- Alle vom Widget angebotenen Kalenderjahre werden importiert.

## 0.3.0

- Vektorfarbmarkierungen in mehrspaltigen PDF-Kalendern auswerten.
- Bessere Fehlermeldungen für Download- und Parserfehler.

## 0.2.0

- PDF-Fallback ergänzt und mehrspaltige Text-/Layoutauswertung verbessert.

## 0.1.0

- Erste Entwicklungsfassung mit ICS-/PDF-Parser, Kalender und Sensoren.
