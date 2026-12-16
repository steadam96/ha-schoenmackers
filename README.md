# Schönmackers Abfallkalender für Home Assistant

**Version 0.5.5 – Zuständigkeitsrotation**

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
- Erinnerungen am Vortag und/oder am Abholtag, mit frei wählbaren Uhrzeiten und Müllarten
- Optionale Zuständigkeitsrotation für Mehrparteienhäuser: monatlich oder wöchentlich, mit frei wählbarer Partei, Startdatum und (bei wöchentlichem Wechsel) Wochentag
- Übersichtssensor „Nächste Abholung“ sowie „Abholung heute“ / „Abholung morgen“
- Zuständigkeits-Sensor: zeigt die aktuell verantwortliche Partei, deine eigene Zuständigkeit und den nächsten eigenen Turn
- Diagnose-Sensoren zu Datenquelle und letztem Abgleich
- Optionale, kompakte Lovelace-Karte (wird von der Integration selbst bereitgestellt)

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

## Entitäten

Pro eingerichteter Adresse legt die Integration ein eigenes Gerät an („Schönmackers Gemeinde – Straße Nr.“) mit:

| Entität | Beschreibung |
|---|---|
| Kalender *Abfallkalender* | Alle Abholtermine |
| Sensor *Nächste Abholung* | Datum des nächsten Abholtags. Attribute: `days_until`, `summary`, `waste_names`, `waste_keys`, `icons`, `colors` und `upcoming` (die nächsten 14 Abholtage mit allen Müllarten) |
| Sensoren je Müllart | Nächster Termin der Müllart (nur für Müllarten, die im Kalender vorkommen) |
| Binary-Sensoren *Abholung heute* / *Abholung morgen* | An, wenn heute bzw. morgen etwas abgeholt wird; Attribut `summary` |
| Schaltfläche *Test-Erinnerung senden* | Schickt den nächsten Termin an alle konfigurierten Erinnerungsziele |
| Diagnose: *Letzter Abgleich*, *Datenquelle* | Zeitpunkt der letzten Prüfung; Quelle `ICS` oder `PDF` mit Anzahl Terminen und letztem Fehler |

Alle datumsabhängigen Werte werden täglich um 00:00:05 Uhr neu berechnet, ohne Netzzugriff.

Beispiel für eine Markdown-Karte:

```yaml
type: markdown
content: >
  {% set s = 'sensor.schoenmackers_musterstadt_musterstr_1_naechste_abholung' %}
  **{{ state_attr(s, 'summary') }}** – in {{ state_attr(s, 'days_until') }} Tagen
```

## Erinnerungen

Unter **Einstellungen → Geräte & Dienste → Schönmackers → Konfigurieren** lassen sich zwei unabhängige Erinnerungen einschalten:

- **Am Vortag** zu einer frei wählbaren Uhrzeit (Standardvorschlag 18:00) – „Morgen wird abgeholt: Restmüll und Papier.“
- **Am Abholtag** zu einer frei wählbaren Uhrzeit (Standardvorschlag 07:00) – „Heute wird abgeholt: …“

Außerdem wählbar:

- **Müllarten:** nur für ausgewählte Müllarten erinnern (leer = alle).
- **Benachrichtigungsdienste:** klassische `notify.*`-Dienste, z. B. die Companion-App (`notify.mobile_app_…`).
- **Benachrichtigungs-Entitäten:** `notify`-Entitäten (Dienst `notify.send_message`).
- **Persistente Benachrichtigung** in der Home-Assistant-Oberfläche.

Mehrere Müllarten am selben Tag werden zu einer Nachricht zusammengefasst. Jede Erinnerung wird pro Abholtag nur einmal vollständig zugestellt, auch nach einem Neustart. Fehlgeschlagene Ziele werden alle fünf Minuten erneut versucht (maximal zwei Stunden); bereits erfolgreiche Ziele werden dabei übersprungen. Teilzustellungen werden gespeichert. Fällt eine Erinnerung in einen Neustart von Home Assistant, wird sie bis zu zwei Stunden danach nachgeholt. Mit der Schaltfläche *Test-Erinnerung senden* kannst du die Ziele ausprobieren.

### Zuständigkeitsrotation

Für Mehrparteienhäuser kann optional eine Rotation aktiviert werden. Die Parteien werden neutral als **Partei 1**, **Partei 2** usw. nummeriert. Du stellst die Anzahl der Parteien, deine eigene Partei, die zuerst zuständige Partei und ein Startdatum ein. Die eigene Partei ist über das Feld **Meine Partei (Nummer)** eindeutig gekennzeichnet.

- **Monatlich:** Die Zuständigkeit wechselt am ersten Tag jedes Monats.
- **Wöchentlich:** Die Zuständigkeit wechselt am ausgewählten Wochentag um 00:00 Uhr. Das Startdatum legt fest, ab wann die Rotation gilt; der erste Wechsel erfolgt am gewählten Wochentag am oder nach diesem Datum.

Der Sensor **Zuständigkeit** zeigt die aktuell verantwortliche Partei. Seine Attribute enthalten unter anderem deine eigene Partei, `is_my_turn`, den nächsten Wechsel (`next_change`) und den Beginn deiner nächsten Zuständigkeit (`next_my_turn`).

Die Rotation wird anhand des tatsächlichen Abholdatums geprüft. Sie steuert ausschließlich, ob die bestehenden Erinnerungen ausgelöst werden. Müllart-Auswahl, Erinnerungszeiten, Benachrichtigungsdienste, Benachrichtigungs-Entitäten und persistente Benachrichtigungen bleiben unverändert. Die Test-Erinnerung funktioniert weiterhin unabhängig von der Rotation.

### Ereignis für eigene Automationen

Nach erfolgreicher Zustellung an alle konfigurierten Ziele löst die Erinnerung zusätzlich das Ereignis `schoenmackers_reminder` aus. Sind keine Benachrichtigungsziele konfiguriert, dient das Ereignis selbst als Ausgabekanal:

```yaml
trigger:
  - platform: event
    event_type: schoenmackers_reminder
condition:
  - "{{ not trigger.event.data.test }}"
action:
  - action: tts.speak
    data:
      message: "{{ trigger.event.data.message }}"
    target:
      entity_id: tts.home_assistant_cloud
```

Ereignisdaten: `message`, `title`, `date`, `waste_keys`, `waste_names`, `reminder` (`eve`, `day` oder `test`), `test`, `municipality`, `address`, `entry_id`.

## Lovelace-Karte

Die Karte wird seit 0.5.1 von der Integration selbst ausgeliefert; es muss nichts mehr nach `/config/www` kopiert werden. Nach dem Update das Dashboard neu laden (ggf. Browser-Cache leeren). Die Karte lässt sich im Dashboard-Editor über **Karte hinzufügen → Schönmackers Müllkalender** einfügen und hat einen Editor.

```yaml
type: custom:schoenmackers-waste-card
title: Müllkalender
max_dates: 5
```

- `title`: Überschrift der Karte.
- `entity`: optional der Sensor *Nächste Abholung* einer bestimmten Adresse. Ohne Angabe werden alle Adressen gefunden.
- `municipality`: optionale Filterung auf eine Gemeinde.
- `max_dates`: Anzahl der angezeigten Abholtage (1 bis 14, Standard 5).

**Hinweis für Updates:** Wer die Datei bereits manuell nach `/config/www` kopiert und als Ressource eingetragen hat, kann den Eintrag entfernen. Beides gleichzeitig verursacht keine Fehler, die alte Kopie wird aber nicht mehr aktualisiert.

## Aktualisierungsverhalten

Beim erstmaligen Einrichten wird der Kalender geladen. Danach erfolgt die Prüfung am **ersten Tag jedes Monats um 04:00 Uhr**.

Der zuletzt erfolgreich geladene Kalender und der Zeitpunkt der Prüfung werden lokal gespeichert. Beim Neustart von Home Assistant innerhalb desselben Monats wird dieser Cache verwendet, statt Schönmackers erneut abzufragen. Ist Schönmackers nach einem Neustart in einem neuen Monat nicht erreichbar, bleibt der ältere Cache aktiv und der Abruf wird alle drei Stunden wiederholt.

Unabhängig davon werden alle datumsabhängigen Entitäten täglich um 00:00:05 Uhr neu berechnet (ohne Netzzugriff).

**PDF-Rückfall:** Ist der ICS-Export nicht verfügbar, wird ersatzweise das Jahres-PDF der Gemeinde ausgewertet. Die PDFs werden für jede Gemeinde automatisch auf den Schönmackers-Kalenderseiten gefunden (aktuelles und nächstes Jahr, Umlaute wie in `Brueggen` und Mehrwort-Namen wie `Bedburg-Hau` werden berücksichtigt; nur Downloads von `schoenmackers.de` über https). Wichtige Grenzen:

- Das PDF berücksichtigt Straße und Hausnummer nicht; manche Gemeinden haben Bezirke. Der Diagnose-Sensor *Datenquelle* zeigt dann `PDF` mit `address_specific: false`, und im Log steht eine Warnung.
- Veröffentlicht eine Gemeinde mehrere PDFs (z. B. je Bezirk) und lässt sich deine Auswahl nicht eindeutig zuordnen, wird bewusst keines verwendet, statt zu raten.
- Dateien mit `_LVP` im Namen enthalten nur die Gelbe Tonne/Sack. Das PDF wird dann verwendet, aber der Sensor *Datenquelle* weist im Attribut `notes` darauf hin, dass die übrigen Müllarten fehlen.
- Ob ein PDF ausgewertet werden kann, hängt vom Layout ab. Nicht lesbare PDFs führen zu einer klaren Fehlermeldung im Log.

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

- Entwickelt und live getestet mit Home Assistant Core 2026.11.x
- Einrichtung, Kalenderabruf und Entitäten wurden in einer Gemeinde erfolgreich geprüft.
- Die Binary-Sensoren für „Abholung heute“ und „Abholung morgen“ wurden im Livebetrieb geprüft.
- Die Erinnerungszustellung aus Version 0.5.2 wurde live mit mehreren Companion-App-Zielen getestet: fehlgeschlagene Zustellungen werden erneut versucht, bereits erfolgreich benachrichtigte Geräte erhalten keine Duplikate, und der Zustellstatus bleibt auch nach einem Home-Assistant-Neustart erhalten.
- Parser-, Änderungs- und Regressionstests liegen im Verzeichnis `tests/`; die automatisierten Integrationstests laufen über GitHub Actions.
- Weitere Schönmackers-Gemeinden sowie die PDF-Rückfallquelle müssen noch separat validiert werden.

## HACS

Das Repository ist als HACS-Custom-Repository vom Typ **Integration** vorbereitet. Bis zur Aufnahme in den offiziellen HACS-Store kannst du es so hinzufügen:

1. **HACS → ⋮ → Benutzerdefinierte Repositories** öffnen.
2. `https://github.com/steadam96/ha-schoenmackers` eintragen.
3. Als Kategorie **Integration** auswählen und hinzufügen.

## Hinweise

Dieses Projekt ist unabhängig und nicht mit Schönmackers oder Abfall.IO verbunden.
