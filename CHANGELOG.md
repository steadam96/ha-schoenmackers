# Changelog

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
- **Übersicht:** Neuer Sensor **Nächste Abholung** (Datum, Tage bis dahin, alle Müllarten dieses Tages und die nächsten 14 Abholtage im Attribut `upcoming`).

### Korrigiert

- Wiederholte Zustellungen werden nach Neustarts nicht doppelt angestoßen.
