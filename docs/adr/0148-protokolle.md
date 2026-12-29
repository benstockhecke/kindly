# ADR-0148: Protokolle – Audit-Log und Betriebsprotokoll

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0013 (Sicherheitsprotokoll), ADR-0141 (Verwaltung), ADR-0122 (Nutzungszahlen)

## Kontext

Ben (2026-12-10): „Ich möchte auch eine Logging-Funktion haben, die Nutzerlogins, Synchronisationslogs etc. speichert. Dies soll in Zukunft die Qualität von kindly sicherstellen. Weiterhin ist ein Audit-Log sinnvoll. Welche anderen Logging-Funktionen sind noch sinnvoll? Setze alle um.“

Vorhanden war bereits:

| Protokoll | Inhalt | Wer sieht es |
|---|---|---|
| Sicherheitsprotokoll (ADR-0013) | Anmeldungen, Fehlversuche, Kennwort, zweiter Faktor, Sperren, Sitzungen | Verwaltung, 1 Jahr |
| Änderungsverlauf (Django `LogEntry`) | Änderungen der Verwaltung, auf jeder Seite | Verwaltung, `KINDLY_ADMIN_HISTORY_DAYS` |
| Importläufe (`ImportRun`) | jeder Lauf einer Quelle | nur die Person selbst (RLS) |
| Zugriffe auf Freigaben (`ShareAccess`) | wann die andere Seite etwas angesehen hat | die Person, im Export |
| Nutzungszahlen (ADR-0122) | nur Summen je Woche | Verwaltung |

Es fehlten: ein Audit-Log, das nicht nachträglich zu ändern ist, und ein Blick auf die Qualität des Betriebs ohne Personenbezug.

## Entscheidung

### Audit-Log (`accounts.AuditEvent`, Datenbank `default`)

- **Inhalt:**
  - jede Änderung der Verwaltung. Sie kommt über ein Signal aus dem Änderungsverlauf, so dass keine Seite sie vergessen kann: Konten, Rollen, Bausteine, medizinische Funktionen, Gruppen, Ankündigungen, Wartung.
  - **Lesezugriffe auf Personenbezogenes:** die Seite eines Kontos, eine Rückmeldung, ihr Seitenbild, eine Suche im Sicherheitsprotokoll.
  - **Kommandozeile:** `manage.py maintenance` und `invite_user` mit Akteur „manage.py“.
- **Felder:**
  - Zeit;
  - Akteur (ID und Adresse zum Zeitpunkt; der Eintrag überlebt das Konto);
  - Aktion;
  - Ziel als Kennung (`user:12`, `theme:ears`);
  - Wortlaut der Änderung;
  - gekürzte Netzadresse.
- **Nicht änderbar:** Der Webprozess darf nur anhängen und lesen. Dazu kommt eine **Prüfsummenkette**: Jeder Eintrag enthält die SHA-256-Summe des vorigen. „Kette prüfen“ findet einen geänderten oder herausgelöschten Eintrag; das ginge ohnehin nur mit der Eigentümerrolle der Datenbank. Eine Advisory-Sperre sorgt für einen Schreiber zur Zeit.
- **Aufbewahrung:** 2 Jahre (`KINDLY_AUDIT_LOG_DAYS`), länger als der Änderungsverlauf. Grundlage ist die Rechenschaftspflicht (Art. 5 Abs. 2, Art. 32 DSGVO).

### Betriebsprotokoll (`core.OpsEvent`, Datenbank `data`)

Für die Qualität, **ohne jede Person**: kein Pseudonym, keine Adresse, kein Inhalt. Eine Zeile je Ereignis enthält:
- Art und Name: eine Quelle und Datenart, eine Aufgabe oder der Name einer Seite, nie eine URL mit IDs;
- Ergebnis (ok, fehlgeschlagen, später);
- Dauer;
- Anzahl (Datensätze, Mails);
- Fehlerart: der Klassenname, nie der Text.

| Art | Wo geschrieben |
|---|---|
| Synchronisation | `sources/sync.py`, je Quelle und Datenart |
| Quelle verbinden | Prüfung der Zugangsdaten |
| Dateiimport | `sources/files.py` |
| Hintergrundaufgaben | `core/jobs.py`, jede Aufgabe des Workers |
| Mails | `core/mail.py`, eine Hülle um den SMTP-Versand |
| Assistent | jede Anfrage an den Anbieter: Modell, Dauer, Ergebnis |
| Fehler | jede unbehandelte Ausnahme einer Seite (Middleware) |
| Langsame Seiten | über `KINDLY_SLOW_REQUEST_MS` (3 s) |

- **Die Verwaltungsseite** zeigt je Zeitraum (24 h bis 90 Tage):
  - Läufe, Fehlerquote, Median und 95-%-Wert der Dauer je Bereich;
  - die Namen mit den meisten Fehlern;
  - die häufigsten Fehlerarten.

  Daran sieht man etwa, dass eine Quelle seit gestern scheitert oder Mails nicht ankommen.
- **Aufbewahrung:** 90 Tage (`KINDLY_OPS_LOG_DAYS`). Kein Personenbezug, daher nicht im Export.

### Verwaltung „Protokolle“

- Ein Navigationspunkt bündelt Sicherheitsprotokoll, Audit-Log und Betriebsprotokoll; er ersetzt den Punkt „Sicherheitsprotokoll“.
- **Neue Rechte:** „Audit-Log lesen“, „Betriebsprotokoll lesen“. Sie stecken in „Volle Verwaltung“ und „Prüfung“, nicht in „Support“.

### Weitere sinnvolle Protokolle (Bens Frage)

| Protokoll | Stand |
|---|---|
| Sicherheitsereignisse (Anmeldungen) | vorhanden, ADR-0013 |
| Audit (Verwaltung, Kommandozeile, Lesezugriffe) | neu |
| Synchronisation, Import, Aufgaben | neu, Betriebsprotokoll |
| Mailversand | neu, Betriebsprotokoll |
| KI-Anfragen (Dauer, Fehler, kein Inhalt) | neu, Betriebsprotokoll |
| Fehler und langsame Seiten | neu, Betriebsprotokoll |
| Zugriffe Dritter auf geteilte Daten | vorhanden (`ShareAccess`), für die Person |
| Nachrichten zwischen Person und Fachkonto | mit ADR-0149: wer wann geschrieben hat, im Verlauf selbst |
| Backups | Logdatei des Timers auf dem Host, außerhalb der Anwendung (docs/betrieb.md) |

Bewusst **nicht** protokolliert werden:
- Seitenaufrufe von Personen: Sie verrieten Krankheiten, und die Nutzungszahlen (ADR-0122) reichen.
- Inhalte von Fehlern: Sie können Gesundheitswerte enthalten.

## Konsequenzen

- Neue Tabellen: `audit_event` (nur anhängen) und `ops_event`. Housekeeping löscht beide nach ihrer Frist.
- Das Betriebsprotokoll wächst mit jeder Aufgabe des Workers um eine Zeile; nach 90 Tagen fällt sie weg.
- Ein externes Monitoring (ADR zur Betriebsüberwachung) kann später auf dieselben Zahlen schauen.
