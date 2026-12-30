# Schönmackers Abfallkalender für Home Assistant

[![HACS](https://img.shields.io/badge/HACS-Custom%20Integration-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.11%2B-18BCF2.svg)](https://www.home-assistant.io/)
[![Version](https://img.shields.io/badge/Version-0.5.8b0-orange.svg)](https://github.com/steadam96/ha-schoenmackers/releases)

Die Custom Integration lädt den Schönmackers-Abfallkalender adressbezogen in Home Assistant. Sie erstellt einen Kalender, Sensoren für die nächsten Abholungen, optionale Erinnerungen und – für Mehrparteienhäuser – eine monatliche oder wöchentliche Zuständigkeitsrotation.

Die Integration stellt außerdem eine vollständige Lovelace-Karte, eine kompakte Statuskarte sowie zwei Dashboard-Badges bereit.

> Dieses Projekt ist unabhängig und steht in keiner Verbindung zu Schönmackers oder Abfall.IO.

## Inhalt

- [Funktionen](#funktionen)
- [Installation](#installation)
- [Einrichtung](#einrichtung)
- [Entitäten](#entit%C3%A4ten)
- [Erinnerungen](#erinnerungen)
- [Zuständigkeitsrotation](#zust%C3%A4ndigkeitsrotation)
- [Lovelace-Karte](#lovelace-karte)
- [Lovelace-Statuskarte](#lovelace-statuskarte)
- [Lovelace-Badges](#lovelace-badges)
- [Automationen und Ereignisse](#automationen-und-ereignisse)
- [Kalenderaktualisierung und Datenquellen](#kalenderaktualisierung-und-datenquellen)
- [Fehlerbehebung](#fehlerbehebung)
- [Entwicklung und Teststatus](#entwicklung-und-teststatus)

## Funktionen

- Dynamische Adressauswahl: Gemeinde, Ortsteil, Straße beziehungsweise Abfuhrbezirk und Hausnummer.
- Abruf des adressbezogenen ICS-Kalenders über das offizielle Schönmackers-/Abfall.IO-Auswahlformular.
- Eine Kalenderentität mit den importierten Abholterminen.
- Sensoren für die nächste Abholung und die einzelnen erkannten Müllarten.
- Binary-Sensoren für Abholung heute und morgen.
- Automatischer monatlicher Kalenderabgleich mit lokalem Cache.
- Erinnerungen am Vortag und/oder am Abholtag mit frei wählbaren Uhrzeiten.
- Benachrichtigung über klassische notify-Dienste, notify-Entitäten und persistente Home-Assistant-Benachrichtigungen.
- Wiederholungsversuche bei fehlgeschlagenen Benachrichtigungen, ohne bereits erfolgreich benachrichtigte Ziele erneut zu senden.
- Optionale Zuständigkeitsrotation für 2 bis 20 Parteien, monatlich oder wöchentlich.
- Zuständigkeits-Sensor mit aktueller Partei und dem Datum deiner nächsten eigenen Runde.
- Lovelace-Karte für die kommenden Abholtage.
- Kompakte Statuskarte für Zuständigkeit und nächste Abholung.
- Zwei Dashboard-Badges: aktuelle Zuständigkeit und nächste rauszustellende Müllart.
- Die Frontend-Datei wird von der Integration bereitgestellt. Im normalen Lovelace-Speichermodus wird die Ressource automatisch angelegt und bei Updates aktualisiert; nur im YAML-Ressourcenmodus ist ein manueller Eintrag nötig.

## Installation

### Über HACS

Solange die Integration noch nicht im offiziellen HACS-Standardkatalog verfügbar ist, wird sie als benutzerdefiniertes Repository hinzugefügt:

1. HACS öffnen und zu **Integrationen** wechseln.
2. Oben rechts das Drei-Punkte-Menü öffnen und **Benutzerdefinierte Repositories** auswählen.
3. Repository-URL eintragen: https://github.com/steadam96/ha-schoenmackers
4. Kategorie **Integration** auswählen und hinzufügen.
5. Nach **Schönmackers Abfallkalender** suchen und installieren.
6. Home Assistant Core neu starten.

Sobald das Repository im offiziellen HACS-Katalog verfügbar ist, kann die benutzerdefinierte Repository-Eintragung entfallen.

### Manuelle Installation

1. Das ZIP eines Releases herunterladen: https://github.com/steadam96/ha-schoenmackers/releases
2. Den Ordner custom_components/schoenmackers aus dem ZIP nach /config/custom_components/schoenmackers kopieren.
3. Home Assistant Core neu starten.

Wichtig: Bei einem Update nur den Integrationsordner ersetzen. Den Integrationseintrag unter **Einstellungen → Geräte & Dienste** nicht löschen. Die Konfiguration und die gespeicherten Kalenderdaten liegen in Home Assistant und bleiben beim Dateiaustausch erhalten.

## Einrichtung

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen** öffnen.
2. Nach **Schönmackers Abfallkalender** suchen.
3. Gemeinde, Ortsteil, Straße/Abfuhrbezirk und Hausnummer nacheinander auswählen.
4. Die Integration lädt den passenden Kalender und richtet das Gerät mit seinen Entitäten ein.

Die Auswahlmöglichkeiten werden live aus dem offiziellen Abfall.IO-Widget geladen. Ein fest eingetragener ICS-Link ist nicht erforderlich.

## Entitäten

Pro eingerichteter Adresse wird ein eigenes Schönmackers-Gerät angelegt.

| Entität | Zweck |
|---|---|
| Kalender Abfallkalender | Alle importierten Abholtermine |
| Sensor Nächste Abholung | Nächstes Abholdatum mit Müllarten und den kommenden Abholtagen |
| Sensoren je Müllart | Nächster Termin für Restmüll, Bio, Gelbe Tonne, Papier und weitere erkannte Fraktionen |
| Binary-Sensor Abholung heute | Ist eingeschaltet, wenn heute mindestens eine Müllart abgeholt wird |
| Binary-Sensor Abholung morgen | Ist eingeschaltet, wenn morgen mindestens eine Müllart abgeholt wird |
| Sensor Zuständigkeit | Aktuelle Partei, eigener Zuständigkeitsstatus und nächste eigene Runde |
| Sensor Letzter Abgleich | Zeitpunkt der letzten Kalenderprüfung |
| Sensor Datenquelle | ICS oder PDF sowie Diagnoseattribute |
| Schaltfläche Test-Erinnerung senden | Sendet eine Testnachricht an die konfigurierten Ziele |

### Wichtige Attribute

Der Übersichts-Sensor **Nächste Abholung** stellt unter anderem folgende Attribute bereit:

- days_until: Tage bis zur nächsten Abholung.
- summary: Zusammenfassung der Müllarten am nächsten Abholtag.
- waste_names und waste_keys: Namen und Schlüssel der Müllarten.
- icons und colors: Symbole und Farben der Müllarten.
- upcoming: Liste der nächsten 14 Abholtage einschließlich der jeweiligen Müllarten.

Der Zuständigkeits-Sensor stellt – sofern die Rotation aktiv ist – unter anderem diese Attribute bereit:

| Attribut | Bedeutung |
|---|---|
| active_party | Aktuell zuständige Partei |
| party_count | Anzahl der Parteien |
| my_party | Deine eigene Partei |
| start_party | Erste zuständige Partei |
| mode | monthly oder weekly |
| start_date | Startdatum der Rotation |
| weekday | Gewählter Wechseltag bei wöchentlicher Rotation (Montag = 0) |
| is_my_turn | true, wenn deine Partei zuständig ist |
| next_change | Datum des nächsten regulären Wechsels |
| my_turn_since | Seit wann deine Partei aktuell zuständig ist |
| next_my_turn | Beginn deiner nächsten eigenen Zuständigkeit |

Datumsattribute werden als ISO-Datum YYYY-MM-DD bereitgestellt.

## Erinnerungen

Die Erinnerungen werden unter **Einstellungen → Geräte & Dienste → Schönmackers → Konfigurieren** eingestellt.

Es gibt zwei unabhängige Erinnerungen:

- **Am Vortag:** frei wählbare Uhrzeit, Standardvorschlag 18:00 Uhr.
- **Am Abholtag:** frei wählbare Uhrzeit, Standardvorschlag 07:00 Uhr.

Zusätzlich bleiben die vorhandenen Auswahlmöglichkeiten erhalten:

- **Müllarten:** nur ausgewählte Müllarten berücksichtigen. Eine leere Auswahl bedeutet alle Müllarten.
- **Benachrichtigungsdienste:** klassische notify-Dienste, beispielsweise notify.mobile_app_….
- **Benachrichtigungs-Entitäten:** notify-Entitäten über notify.send_message.
- **Persistente Benachrichtigung:** zeigt die Meldung direkt in Home Assistant an.

Mehrere Müllarten am selben Tag werden in einer Nachricht zusammengefasst. Eine Erinnerung wird pro Abholtag nur einmal vollständig zugestellt. Fehlgeschlagene Ziele werden alle fünf Minuten erneut versucht, maximal zwei Stunden lang. Bereits erfolgreiche Ziele werden bei einem erneuten Versuch übersprungen. Der Zustellfortschritt bleibt auch nach einem Neustart erhalten.

Die **Test-Erinnerung** ist unabhängig von der Zuständigkeitsrotation. Sie prüft die konfigurierten Benachrichtigungsziele und wird nicht durch die aktuelle Partei unterdrückt.

## Zuständigkeitsrotation

Die Rotation ist optional und für Mehrparteienhäuser gedacht. Sie steuert ausschließlich, ob die bestehenden automatischen Erinnerungen versendet werden. Die Auswahl der Müllarten, Erinnerungszeiten und Benachrichtigungsziele wird dadurch nicht verändert.

### Einstellungen

- Rotation aktivieren oder deaktivieren.
- Anzahl der Parteien: 2 bis 20.
- Eigene Partei: beispielsweise Partei 2.
- Erste zuständige Partei: beispielsweise Partei 1.
- Startdatum der Rotation.
- Wechselintervall: monatlich oder wöchentlich.
- Bei wöchentlicher Rotation zusätzlich den Wochentag frei auswählen.

Die Parteien werden neutral als **Partei 1**, **Partei 2** usw. bezeichnet.

### Monatlicher Wechsel

Die zuständige Partei wechselt am ersten Tag jedes Kalendermonats um 00:00 Uhr. Das Startdatum legt fest, ab welchem Datum die Startpartei gilt. Der erste Monatszyklus ist der Monat des Startdatums.

Beispiel mit drei Parteien, Startdatum 01.01.2026 und Startpartei Partei 1:

| Zeitraum | Zuständig |
|---|---|
| Januar 2026 | Partei 1 |
| Februar 2026 | Partei 2 |
| März 2026 | Partei 3 |
| April 2026 | Partei 1 |
| Mai 2026 | Partei 2 |
| Juni 2026 | Partei 3 |

### Wöchentlicher Wechsel

Bei der wöchentlichen Rotation kann Montag bis Sonntag als Wechseltag gewählt werden. Der Wechsel findet um 00:00 Uhr am gewählten Wochentag statt.

Das Startdatum legt fest, ab wann die Startpartei gilt. Die Startpartei bleibt ab dem Startdatum bis zum ersten gewählten Wechseltag danach zuständig. Ist der Starttag selbst bereits der gewählte Wechseltag, erfolgt der erste Wechsel eine Woche später. Danach wechselt die Zuständigkeit im Abstand von jeweils sieben Tagen.

### Wann wird eine Erinnerung versendet?

Die Zuständigkeit wird anhand des **tatsächlichen Abholdatums** geprüft – nicht anhand des Tages, an dem die Erinnerung verschickt wird. Dadurch gilt bei einer Vortagserinnerung dieselbe Partei wie am Abholtag.

Beispiel: Ist Partei 2 am Abholdatum zuständig, wird die Erinnerung bereits am Vortag versendet. Ist eine andere Partei zuständig, wird die automatische Erinnerung unterdrückt.

Der Sensor **Zuständigkeit** zeigt die aktuelle Partei und das Datum deiner nächsten eigenen Runde. Die Statuskarte und das Zuständigkeits-Badge können diese Information ebenfalls darstellen.

## Lovelace-Karte

Die vollständige Karte zeigt die kommenden Abholtage gruppiert nach Datum mit Symbolen und Farben für die Müllarten.

Im normalen **Lovelace-Speichermodus** trägt die Integration die JavaScript-Datei nach dem vollständigen Home-Assistant-Start automatisch als Ressource vom Typ **JavaScript-Modul** ein. Ein vorhandener Eintrag mit demselben Pfad wird aktualisiert statt dupliziert.

Die Cache-Kennung enthält einen kurzen Hash des tatsächlichen JavaScript-Dateiinhalts. Ändert sich die Karte oder ein Badge, ändert sich dadurch automatisch die Ressourcen-URL – auch dann, wenn die Integrationsversion gleich bleibt. Du musst im Speichermodus keine Ressource manuell anlegen oder die Cache-Kennung selbst ändern.

Bei **YAML-Ressourcenmodus** verwaltet Home Assistant die Ressourcenliste schreibgeschützt. Dort muss der Eintrag selbst in `configuration.yaml` stehen:

~~~yaml
lovelace:
  resource_mode: yaml
  resources:
    - url: /schoenmackers_static/schoenmackers-waste-card.js?v=0.5.8b0
      type: module
~~~

Im YAML-Modus ist `v=0.5.6` eine manuell gepflegte Cache-Kennung. Nach einem späteren Frontend-Update sollte dieser Wert angepasst werden.

Im Dashboard über **Karte hinzufügen → Schönmackers Müllkalender** auswählen oder YAML verwenden:

~~~yaml
type: custom:schoenmackers-waste-card
title: Müllkalender
max_dates: 5
~~~

Optionale Konfiguration:

| Schlüssel | Bedeutung |
|---|---|
| title | Überschrift |
| entity | Übersichts-Sensor einer bestimmten Adresse |
| municipality | Filter auf eine Gemeinde |
| entity_ids | Liste der zu berücksichtigenden Übersichts-Sensoren |
| max_dates | Anzahl der angezeigten Abholtage, 1 bis 14 (Standard 5) |

### Design anpassen (optional mit card-mod)

Ab v0.5.8 stellen die Karten eigene CSS-Variablen bereit. Damit lassen sich Farben, Hintergründe, Ecken, Abstände und Typografie anpassen, ohne die JavaScript-Datei zu verändern. **card-mod ist optional**; ohne card-mod bleibt die Karte im Home-Assistant-Theme gestaltet.

Beispiel für die Müllkalender-Karte:

~~~yaml
type: custom:schoenmackers-waste-card
title: Müllkalender
max_dates: 5
card_mod:
  style: |
    :host {
      --schoenmackers-card-background: rgba(25, 35, 50, 0.9);
      --schoenmackers-card-text-color: white;
      --schoenmackers-card-border-radius: 20px;
      --schoenmackers-card-padding: 22px;
      --schoenmackers-title-color: white;
      --schoenmackers-secondary-text-color: #b8c5d6;
      --schoenmackers-divider-color: rgba(255, 255, 255, 0.18);
      --schoenmackers-item-badge-background: rgba(255, 255, 255, 0.12);
      --schoenmackers-item-badge-text-color: white;
      --schoenmackers-item-badge-radius: 8px;
      --schoenmackers-item-badge-padding: 6px 10px;
      --schoenmackers-item-icon-size: 19px;
    }
~~~

Wichtige Variablen der Müllkalender-Karte:

| CSS-Variable | Wirkung |
|---|---|
| `--schoenmackers-card-background` | Kartenhintergrund |
| `--schoenmackers-card-text-color` | Standard-Textfarbe |
| `--schoenmackers-card-border-radius` | Eckenradius |
| `--schoenmackers-card-padding` | Innenabstand |
| `--schoenmackers-title-color` | Titel- und hervorgehobene Textfarbe |
| `--schoenmackers-secondary-text-color` | Untertitel und Zusatztexte |
| `--schoenmackers-divider-color` | Trennlinien |
| `--schoenmackers-item-badge-background` | Hintergrund der Müllart-Badges |
| `--schoenmackers-item-badge-text-color` | Textfarbe der Müllart-Badges |
| `--schoenmackers-item-badge-radius` | Eckenradius der Müllart-Badges |
| `--schoenmackers-item-badge-padding` | Innenabstand der Müllart-Badges |
| `--schoenmackers-item-badge-font-size` | Schriftgröße der Müllart-Badges |
| `--schoenmackers-item-icon-color` | Symbolfarbe (Standard: Farbe der jeweiligen Müllart) |
| `--schoenmackers-item-icon-size` | Symbolgröße |

Die Standardwerte orientieren sich weiterhin am Home-Assistant-Theme. Individuelle CSS-Variablen überschreiben nur die jeweils angepassten Eigenschaften.

## Lovelace-Statuskarte

Die kompakte Statuskarte kombiniert die aktuelle Zuständigkeit und die nächste Abholung. Sie kann frei zwischen normalen Dashboard-Karten platziert werden.

~~~yaml
type: custom:schoenmackers-status-card
title: Müll & Zuständigkeit
~~~

Optional können die Sensoren einer Adresse explizit angegeben werden:

~~~yaml
type: custom:schoenmackers-status-card
title: Müll & Zuständigkeit
rotation_entity: sensor.DEIN_ZUSTAENDIGKEITS_SENSOR
pickup_entity: sensor.DEIN_NAECHSTE_ABHOLUNG_SENSOR
~~~

Ohne Entity-Angaben versucht die Karte, die passenden Schönmackers-Sensoren automatisch zu finden. Bei mehreren eingerichteten Adressen empfiehlt sich die explizite Auswahl.

Im Karteneditor lassen sich Titel, Sensoren und die Sichtbarkeit der beiden Bereiche einstellen.

### Design anpassen

Auch die Statuskarte unterstützt CSS-Variablen und card-mod:

~~~yaml
type: custom:schoenmackers-status-card
title: Müll & Zuständigkeit
card_mod:
  style: |
    :host {
      --schoenmackers-status-card-background: #202b3b;
      --schoenmackers-status-card-text-color: white;
      --schoenmackers-status-card-radius: 18px;
      --schoenmackers-status-card-padding: 20px;
      --schoenmackers-status-title-color: white;
      --schoenmackers-status-secondary-color: #b8c5d6;
      --schoenmackers-status-icon-color: #80cbc4;
      --schoenmackers-status-row-gap: 16px;
    }
~~~


## Lovelace-Badges

Die Integration registriert zwei eigene Badges. Sie erscheinen im Dashboard-Editor unter **Badge hinzufügen**.

### Zuständigkeits-Badge

Zeigt die aktuell verantwortliche Partei oder **Du bist dran**, wenn deine eigene Partei zuständig ist.

~~~yaml
badges:
  - type: custom:schoenmackers-rotation-badge
    entity: sensor.DEIN_ZUSTAENDIGKEITS_SENSOR
~~~

### Nächste-Tonne-Badge

Zeigt, welche Müllart als Nächstes abgeholt wird, beispielsweise **Restmüll · Morgen** oder **Bioabfall + Papier · In 3 Tagen**.

~~~yaml
badges:
  - type: custom:schoenmackers-pickup-badge
    entity: sensor.DEIN_NAECHSTE_ABHOLUNG_SENSOR
~~~

Bei mehreren Adressen sollte für jedes Badge ein bestimmter Übersichts-Sensor angegeben werden. Optional kann ein label und ein municipality-Filter gesetzt werden:

~~~yaml
badges:
  - type: custom:schoenmackers-pickup-badge
    entity: sensor.DEIN_NAECHSTE_ABHOLUNG_SENSOR
    label: Nächste Abholung
~~~

Beide Badges können gemeinsam in der Kopfzeile einer Dashboard-Ansicht verwendet werden:

~~~yaml
views:
  - title: Zuhause
    badges:
      - type: custom:schoenmackers-rotation-badge
        entity: sensor.DEIN_ZUSTAENDIGKEITS_SENSOR
      - type: custom:schoenmackers-pickup-badge
        entity: sensor.DEIN_NAECHSTE_ABHOLUNG_SENSOR
    cards:
      - type: custom:schoenmackers-status-card
      - type: custom:schoenmackers-waste-card
        max_dates: 5
~~~

Die Badges sind bewusst kompakt. Für mehrere Informationen und ausführlichere Details ist die Statuskarte vorgesehen.

### Design der Badges anpassen

Die beiden eigenen Badges können ebenfalls mit card-mod gestaltet werden. Dafür wird `card_mod` direkt am jeweiligen Badge eingetragen. Für Dashboard-Badges wird **card-mod v4 oder neuer** empfohlen.

~~~yaml
badges:
  - type: custom:schoenmackers-pickup-badge
    entity: sensor.DEIN_NAECHSTE_ABHOLUNG_SENSOR
    label: Abholung
    card_mod:
      style: |
        :host {
          --schoenmackers-badge-background: #263b32;
          --schoenmackers-badge-text-color: white;
          --schoenmackers-badge-icon-color: #81c784;
          --schoenmackers-badge-label-color: #b0bec5;
          --schoenmackers-badge-border-radius: 10px;
          --schoenmackers-badge-padding: 7px 12px;
          --schoenmackers-badge-font-size: 0.9rem;
          --schoenmackers-badge-icon-size: 20px;
          --schoenmackers-badge-gap: 8px;
        }
~~~

Für die Badges stehen diese Variablen zur Verfügung: `--schoenmackers-badge-background`, `--schoenmackers-badge-text-color`, `--schoenmackers-badge-icon-color`, `--schoenmackers-badge-label-color`, `--schoenmackers-badge-border-radius`, `--schoenmackers-badge-padding`, `--schoenmackers-badge-font-size`, `--schoenmackers-badge-icon-size` und `--schoenmackers-badge-gap`.


## Automationen und Ereignisse

Nach erfolgreicher Zustellung einer automatischen Erinnerung löst die Integration das Home-Assistant-Ereignis schoenmackers_reminder aus. Die Test-Erinnerung löst dasselbe Ereignis mit test: true aus.

Beispielautomation für eine Sprachausgabe:

~~~yaml
alias: Schönmackers – Müllabfuhr ansagen
triggers:
  - trigger: event
    event_type: schoenmackers_reminder
conditions:
  - condition: template
    value_template: "{{ not trigger.event.data.test }}"
actions:
  - action: tts.speak
    target:
      entity_id: tts.home_assistant_cloud
    data:
      message: "{{ trigger.event.data.message }}"
mode: single
~~~

Das Ereignis enthält unter anderem:

- entry_id, municipality und address.
- reminder: eve, day oder test.
- date: tatsächliches Abholdatum.
- waste_keys und waste_names.
- title und message.
- test: Kennzeichen für Test-Erinnerungen.

Sind keine Benachrichtigungsziele konfiguriert, kann das Ereignis selbst als Ausgabekanal für eigene Automationen verwendet werden.

## Kalenderaktualisierung und Datenquellen

Beim Einrichten wird der Kalender geladen. Danach erfolgt die Prüfung am ersten Tag jedes Monats um 04:00 Uhr in der Home-Assistant-Zeitzone.

Der zuletzt erfolgreich geladene Kalender wird lokal gespeichert. Beim Neustart im selben Monat wird der Cache verwendet. Ist Schönmackers beim monatlichen Abruf nicht erreichbar, bleiben die letzten gültigen Termine aktiv; der nächste Abrufversuch erfolgt nach drei Stunden.

Datumsabhängige Sensoren werden täglich kurz nach Mitternacht aktualisiert, ohne einen neuen Download auszulösen.

### ICS und PDF-Rückfall

Bevorzugte Datenquelle ist der adressbezogene ICS-Export des offiziellen Schönmackers-/Abfall.IO-Formulars.

Falls der ICS-Export nicht verfügbar ist, kann die Integration ersatzweise den gemeindeweiten PDF-Abfallkalender auswerten. Dabei gelten Einschränkungen:

- Ein gemeindeweites PDF berücksichtigt Straße und Hausnummer möglicherweise nicht.
- Bei mehreren Bezirks-PDFs wird keine unsichere Zuordnung geraten.
- Ein PDF, das nur die Gelbe Tonne beziehungsweise Leichtverpackungen enthält, kann auch nur diese Müllart liefern.
- Der Sensor **Datenquelle** zeigt an, ob ICS oder PDF verwendet wurde. Bei PDF ist address_specific: false.

Die Datenquelle und eventuelle Einschränkungen sollten unter **Einstellungen → Geräte & Dienste → Schönmackers → Gerät → Datenquelle** geprüft werden.

## Fehlerbehebung

**Das Dashboard findet die Karte oder die Badges nicht**

- Prüfen, ob die Integration geladen ist und die Datei unter `/schoenmackers_static/schoenmackers-waste-card.js` erreichbar ist.
- Im normalen Lovelace-Speichermodus unter **Einstellungen → Dashboards → Ressourcen** prüfen, ob der Eintrag automatisch vorhanden ist und als **JavaScript-Modul** geführt wird.
- Im YAML-Ressourcenmodus prüfen, ob die Ressource in `configuration.yaml` mit `type: module` eingetragen ist.
- Dashboard vollständig neu laden (Firefox: `Cmd + Shift + R`, Windows/Linux: `Strg + F5`).
- Bei weiterem Fehler die Home-Assistant-Protokolle nach `schoenmackers` filtern und die Browser-Konsole auf JavaScript-Fehler prüfen.

**Ein Badge zeigt „Sensor nicht gefunden“**

- Den passenden Übersichts- beziehungsweise Zuständigkeits-Sensor auswählen.
- Bei mehreren Adressen die Entity-ID explizit in der Badge-Konfiguration angeben.
- Prüfen, ob der betreffende Sensor aktiviert ist.

**Es kommt keine automatische Erinnerung**

- Erinnerungen in der Integrationskonfiguration aktivieren.
- Mindestens ein Benachrichtigungsziel auswählen oder persistente Benachrichtigungen aktivieren.
- Prüfen, ob die Müllart-Auswahl den Termin einschließt.
- Bei aktivierter Rotation prüfen, ob die eigene Partei am tatsächlichen Abholdatum zuständig ist.
- Für einen Test die Schaltfläche **Test-Erinnerung senden** verwenden. Der Test ignoriert die Rotation.

**Eine Deprecation-Warnung oder ein Fehler erscheint im Protokoll**

Die vollständigen Protokolle unter **Einstellungen → System → Protokolle** prüfen und nach schoenmackers filtern. Für Fehlerberichte möglichst den vollständigen Traceback mitsenden.

## Entwicklung und Teststatus

- Entwickelt und live getestet mit Home Assistant Core 2026.11.x.
- Kalenderabruf, Kalenderentität und Sensoren wurden in einer Gemeinde geprüft.
- Die Binary-Sensoren Abholung heute und Abholung morgen wurden im Livebetrieb geprüft.
- Die Erinnerungszustellung mit mehreren Benachrichtigungszielen wurde einschließlich fehlgeschlagener Zustellungen und Neustart-Wiederherstellung getestet.
- Die Zuständigkeitsrotation wurde mit monatlichen und wöchentlichen Regressionstests abgesichert und im Livebetrieb eingerichtet.
- Dashboard-Karte, Statuskarte und beide Badges werden durch JavaScript-Registrierungs- und Darstellungstests geprüft.
- Die automatische Ressourcenregistrierung wurde im Lovelace-Speichermodus live geprüft. Der inhaltsbasierte Cache-Hash und das Aktualisieren vorhandener Einträge sind zusätzlich durch Regressionstests abgesichert.
- Integrationstests, Hassfest- und HACS-Validierung laufen automatisch über GitHub Actions.
- Weitere Gemeinden und die PDF-Rückfallquelle müssen separat validiert werden; die Darstellung kann je nach Dashboard-Theme variieren.

Fehler, Verbesserungsvorschläge und Feature-Wünsche bitte über die GitHub-Issues melden:
https://github.com/steadam96/ha-schoenmackers/issues

## Datenquellen

- Schönmackers Müllalarm / ICS-Auswahl: https://www.schoenmackers.de/rund-um-service/muellalarm/
- Schönmackers Abfallkalender: https://www.schoenmackers.de/rund-um-service-abfallkalender/
- Repository: https://github.com/steadam96/ha-schoenmackers
