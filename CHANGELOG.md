# Changelog

## 0.5.8b1 – Beta

### Behoben

- Versionsabgleich zwischen Integrationsmanifest und Ressourcen-Cache-Kennung korrigiert. Die Lovelace-Ressource erhält damit wieder die tatsächlich installierte Integrationsversion.

### Tests

- Regressionstest stellt sicher, dass `const.VERSION`, `manifest.json` und die automatisch erzeugte Ressourcen-URL dieselbe Version verwenden.

## 0.5.8b0 – Beta

### Neu

- CSS-Variablen als Styling-Schnittstelle für Müllkalender-Karte, Statuskarte und beide Dashboard-Badges.
- Optionale card-mod-Unterstützung für Hintergründe, Farben, Rahmen, Abstände, Schriftgrößen und Symbole.
- Badges verwenden eine eigene, direkt über CSS-Variablen anpassbare Darstellung; card-mod bleibt optional.
- README um card-mod-Beispiele und die verfügbaren Styling-Variablen ergänzt.

### Tests

- JavaScript-Registrierungs- und Darstellungstests um Prüfungen der Styling-Schnittstellen erweitert.
- Beta für den Live-Test in Home Assistant vorgesehen.

## 0.5.7 – 30.12.2026

### Behoben

- Ein fehlgeschlagener erster Kalenderabruf im neuen Monat plant den dreistündigen Wiederholungsversuch jetzt auch dann, wenn der initiale Setup-Refresh vor dem Start der Zeitplanung ausgeführt wird.
- Verpasste Müll-Erinnerungen werden beim Home-Assistant-Start auch dann zum Nachholen registriert, wenn Home Assistant während des Integrations-Setups noch den Zustand `not_running` hat.

### Tests

- Regressionstest für die tatsächliche Reihenfolge aus initialem Refresh und anschließendem Start der Zeitplanung.
- Regressionstest für das Nachholen von Erinnerungen bei `CoreState.not_running`.
- Integrationstests, Hassfest- und HACS-Validierung erfolgreich.

## 0.5.6 – 29.12.2026

### Behoben

- Datei-Zugriffe bei der Lovelace-Registrierung laufen jetzt über den Executor und blockieren nicht mehr den Home-Assistant-Event-Loop.


## 0.5.5 – 17.12.2026

### Neu

- Optionale Zuständigkeitsrotation für Mehrparteienhäuser mit 2 bis 20 nummerierten Parteien.
- Monatlicher Wechsel am Monatsersten oder wöchentlicher Wechsel an einem frei wählbaren Wochentag, jeweils um 00:00 Uhr.
- Konfigurierbares Startdatum, erste zuständige Partei und eigene Partei.
- Neuer Zuständigkeits-Sensor mit aktiver Partei, eigenem Zuständigkeitsstatus und nächster eigener Runde.
- Neue kompakte Lovelace-Statuskarte für Zuständigkeit und nächste Abholung.
- Zwei Dashboard-Badges: aktuelle Zuständigkeit und nächste Abholung.

### Verbesserungen

- Automatische Lovelace-Ressourcenregistrierung im Speichermodus nach vollständigem Home-Assistant-Start.
- Vorhandene Ressourcen mit demselben Dateipfad werden aktualisiert statt doppelt angelegt.
- Inhaltsbasierter SHA-256-Kurzhash als Cache-Kennung: Änderungen an der JavaScript-Datei erzeugen automatisch eine neue Ressourcen-URL, auch wenn die Integrationsversion unverändert bleibt.
- YAML-Ressourcenmodus wird erkannt und dokumentiert; dort bleibt die Ressourcendeklaration in `configuration.yaml` erforderlich.
- Veralteter Geräte-Registry-Aufruf durch den pro Config-Entry eindeutigen Lookup ersetzt.
- README um Einrichtung, Rotation, Statuskarte, Badges, Ressourceneinbindung und Fehlerbehebung ergänzt.

### Erinnerungen

- Die Zuständigkeitsrotation steuert ausschließlich bestehende automatische Erinnerungen anhand des tatsächlichen Abholdatums. Bei Vortagserinnerungen gilt dadurch die Partei des Abholtages.
- Müllarten, Erinnerungszeiten und Benachrichtigungsziele bleiben unverändert.
- Manuelle Test-Erinnerungen umgehen weiterhin die Rotationssperre.

### Tests und Qualität

- Regressionstests für monatliche und wöchentliche Rotation sowie alle sieben möglichen Wechseltage.
- Tests für Zuständigkeits-Sensor, Erinnerungssperre und Test-Bypass.
- Frontend-Tests für Registrierung von Statuskarte und Badges.
- Tests für automatische Ressourcenanlage, Versions-/Hash-Aktualisierung, Duplikatvermeidung und YAML-Modus.
- GitHub Actions: Integrationstests, Hassfest und HACS-Validierung erfolgreich.

## 0.5.4

### HACS-Veröffentlichung

- Die HACS-GitHub-Action prüft jetzt auch die Brand-Dateien; die bisherige Ausnahme `ignore: brands` wurde entfernt.
- Wartungsrelease zur vollständigen HACS-Katalogvalidierung. Keine Änderungen an Kalender-, Sensor- oder Erinnerungslogik.

## 0.5.3

### HACS- und Home-Assistant-Metadaten

- Ergänzt die Integrationskategorie `local_services` und die Länderangabe `DE` für den HACS-Katalog.
- Ergänzt das Home-Assistant-Brand-Icon direkt in der Integration.
- Deklariert das Config-Entry-only-Schema und korrigiert die Manifest-Reihenfolge für Hassfest.

## 0.5.2

### Korrigiert

- **Abholung morgen:** Der Binary-Sensor berücksichtigt jetzt auch dann den nächsten Abholtag, wenn bereits heute eine Abholung stattfindet.
- **Erinnerungszustellung:** Eine Erinnerung wird erst als vollständig gesendet gespeichert, wenn alle konfigurierten Zustellziele erfolgreich waren.
- Fehlgeschlagene Zustellziele werden alle fünf Minuten bis maximal zwei Stunden nach dem geplanten Zeitpunkt erneut versucht. Bereits erfolgreiche Ziele werden nicht doppelt benachrichtigt.
- Teilzustellungen werden persistent gespeichert und nach einem Neustart fortgesetzt. Das Ereignis `schoenmackers_reminder` wird erst nach vollständiger Zustellung ausgelöst (oder direkt, wenn bewusst keine Benachrichtigungsziele konfiguriert sind).

### Tests

- Regressionstest für gleichzeitige Abholungen heute und morgen.
- Tests für teilweise fehlgeschlagene Benachrichtigungen, erneute Zustellung und das Vermeiden doppelter Benachrichtigungen.

## 0.5.1

### Neu

- **Erinnerungen:** Über *Einstellungen → Geräte & Dienste → Schönmackers → Konfigurieren* lassen sich Erinnerungen am Vortag und/oder am Abholtag einschalten. Beide Uhrzeiten sind frei wählbar, ebenso die betroffenen Müllarten. Mehrere Müllarten am selben Tag werden zu einer Nachricht zusammengefasst („Morgen wird abgeholt: Restmüll und Papier.“).
- Ziele: klassische `notify.*`-Dienste (z. B. Companion-App), `notify`-Entitäten und/oder eine persistente Benachrichtigung. Zusätzlich löst jede Erinnerung das Ereignis `schoenmackers_reminder` für eigene Automationen aus.
- Bereits gesendete Erinnerungen werden gespeichert (keine Doppelmeldungen nach Neustarts). Eine Erinnerung, die in einen Neustart von Home Assistant fiel, wird bis zu 2 Stunden nachgeholt.
- Schaltfläche **Test-Erinnerung senden** (zeigt den nächsten Termin an alle konfigurierten Ziele).
- **Übersicht:** Neuer Sensor **Nächste Abholung** (Datum, Tage bis dahin, alle Müllarten dieses Tages und die nächsten 14 Abholtage im Attribut `upcoming`), Binary-Sensoren **Abholung heute** und **Abholung morgen**.
- Diagnose-Sensoren **Letzter Abgleich** und **Datenquelle** (inkl. letztem Fehler, Anzahl Termine und Hinweis, ob die Quelle adressgenau ist).
- Nicht erkannte Müllarten erscheinen mit ihrem Originaltitel in Übersicht und Erinnerungen („Sonstige“).
- Fraktionssensoren werden nur für Müllarten angelegt, die in den Daten vorkommen; neue Müllarten (z. B. Tannenbaum) erscheinen nach dem nächsten Abgleich. Bereits vorhandene Sensoren bleiben bestehen.
- **Lovelace-Karte:** wird jetzt von der Integration selbst bereitgestellt (kein Kopieren nach `/config/www` mehr nötig), nutzt den Übersichtssensor, hat einen Karten-Editor, die neue Option `entity` und rendert nur noch bei sichtbaren Änderungen neu.
- Englische Übersetzung.

### Korrigiert

- Sensoren veralteten nach einer Abholung bis zum nächsten Monatsabgleich (und die Karte blendete die Müllart dann aus). Alle datumsabhängigen Entitäten werden jetzt täglich um 00:00:05 Uhr neu berechnet, ohne Netzzugriff.
- Schlug der Abruf nach einem Neustart in einem neuen Monat fehl, wurde ein vorhandener älterer Cache ignoriert. Er wird jetzt als Rückfall genutzt, und fehlgeschlagene Abgleiche werden alle 3 Stunden wiederholt.
- Event-UIDs bleiben auch beim ersten Abgleich nach einem Neustart in einem neuen Monat stabil (der alte Cache dient als Vergleichsbasis).
- Pro Adresse ein eigenes Gerät (bisher eines pro Gemeinde). Mehrere Adressen in derselben Gemeinde kollidieren nicht mehr; das alte Gerät wird nach der Umstellung entfernt. Bestehende Entity-IDs bleiben unverändert.
- Die Müllart wird zuerst am Titel erkannt; die Beschreibung dient nur noch als Rückfall (vorher konnte z. B. „kein Restabfall“ in der Beschreibung eines Bio-Termins zu Restmüll führen).
- **PDF-Rückfall für alle Gemeinden:** Die PDFs werden nun für jede Gemeinde auf den Schönmackers-Kalenderseiten gefunden (die fest eingetragenen Links einer einzelnen Gemeinde entfallen). Zuvor wurden Gemeinden mit Umlauten (z. B. Brüggen, Jüchen, Hückelhoven, Hünxe, Nörvenich, Übach-Palenberg, Vettweiß, Zülpich, Bad Münstereifel) nie gefunden, weil Dateinamen `ue`/`oe`/`ae`/`ss` verwenden. „Bedburg“ konnte außerdem das PDF von „Bedburg-Hau“ treffen. Die Suche folgt den Kalenderseiten der Jahre, kennt mehrere PDFs je Gemeinde (Bezirke, Versionen) und wählt nur, wenn die Zuordnung eindeutig ist. PDFs mit `_LVP` (nur Gelbe Tonne) werden gekennzeichnet (`notes`).
- Der PDF-Rückfall wird nun deutlich gekennzeichnet: Warnung im Log und Attribut `address_specific: false` am Sensor *Datenquelle*, da das PDF Straße und Hausnummer nicht berücksichtigt.
- PDF- und ICS-Auswertung laufen nicht mehr im Event-Loop (vorher blockierte das PDF-Parsing Home Assistant für einige Sekunden).

### Intern

- Ungenutzten Code entfernt (u. a. `_municipalities_from_html`, `async_get_municipalities`, `_force_refresh`).
- Zeitzonen über `dt_util` statt direkter `ZoneInfo`-Aufrufe.
- Manifest: `integration_type`, `issue_tracker`, `loggers`, `dependencies`.
- Home-Assistant-Konventionen: `ConfigEntry.runtime_data` (statt `hass.data`), Aufräumen über `async_on_unload`, `PARALLEL_UPDATES`, `data_description` im Config-Flow, Dienstliste über `async_services_for_domain`, `target=` für `notify.send_message`, Eintragstitel mit Adresse.
- CI: hassfest- und HACS-Validierung, Karten-Test, Tests für Coordinator, Erinnerungen und Entitäten.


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
