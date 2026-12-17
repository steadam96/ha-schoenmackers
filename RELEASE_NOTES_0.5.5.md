# Schönmackers Abfallkalender 0.5.5

Version 0.5.5 ergänzt die optionale Zuständigkeitsrotation für Mehrparteienhäuser und erweitert die Lovelace-Oberfläche. Die bestehende Kalender-, Sensor- und Erinnerungsfunktion bleibt erhalten.

## Neu in 0.5.5

### Zuständigkeitsrotation

- Unterstützung für 2 bis 20 Parteien, neutral als „Partei 1“, „Partei 2“ usw. bezeichnet.
- Monatlicher Wechsel am Monatsersten oder wöchentlicher Wechsel an einem frei wählbaren Wochentag.
- Startdatum, erste zuständige Partei und eigene Partei sind konfigurierbar.
- Neuer Sensor „Zuständigkeit“ zeigt die aktive Partei und die nächste eigene Runde.
- Die Rotation berücksichtigt das tatsächliche Abholdatum. Eine Vortagserinnerung wird also anhand der Partei am Abholtag freigegeben oder unterdrückt.
- Die manuelle Test-Erinnerung bleibt von der Rotation unabhängig.

### Dashboard und Lovelace

- Neue kompakte Statuskarte für Zuständigkeit und nächste Abholung.
- Neues Zuständigkeits-Badge.
- Neues Badge für die nächste Abholung.
- Automatische Registrierung der JavaScript-Ressource im normalen Lovelace-Speichermodus.
- Vorhandene Ressourceneinträge werden aktualisiert statt dupliziert.
- Ein Hash des JavaScript-Dateiinhalts sorgt dafür, dass Frontend-Änderungen automatisch eine neue Cache-URL erhalten.

### Bestehende Funktionen

Kalenderimport, Müllart-Sensoren, Abholung-heute/-morgen-Sensoren, Benachrichtigungsziele, Erinnerungszeiten und Wiederholungsversuche bei fehlgeschlagenen Benachrichtigungen bleiben erhalten.

## Update

1. Die Integration auf Version 0.5.5 aktualisieren.
2. Home Assistant Core neu starten.
3. Das Dashboard im Browser vollständig neu laden.

Den Integrationseintrag unter **Einstellungen → Geräte & Dienste** beim Update nicht löschen. Die vorhandene Konfiguration und die gespeicherten Kalenderdaten bleiben dadurch erhalten.

Im normalen Lovelace-Speichermodus wird die JavaScript-Ressource automatisch eingetragen beziehungsweise aktualisiert. Eine manuelle Ressource ist dort nicht nötig.

**YAML-Ressourcenmodus:** Die Ressourcenliste ist schreibgeschützt und muss manuell gepflegt werden. Beispiel:

~~~yaml
lovelace:
  resource_mode: yaml
  resources:
    - url: /schoenmackers_static/schoenmackers-waste-card.js?v=0.5.5
      type: module
~~~

Bei späteren Frontend-Updates sollte der Cache-Wert in der URL angepasst werden.

## Kompatibilität und Prüfungen

- Mindestversion laut HACS-Metadaten: Home Assistant Core 2026.11.0.
- Integrationstests, Frontend-Tests, Hassfest und HACS-Validierung erfolgreich.
- Die Zuständigkeitsrotation und die automatische Ressourcenregistrierung wurden im Home-Assistant-Livebetrieb geprüft.
