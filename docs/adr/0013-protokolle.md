# ADR-0013: Protokolle, Sicherheitsprotokoll und Aufbewahrung

- Status: Angenommen (2026-12-01, von Claude entschieden, an Ben delegiert; Einspruch jederzeit möglich)
- Datum: 2026-12-01

## Kontext

Bisher wurde verstreut protokolliert:
- **Anwendungs-Log** von Web und Worker als Text in den Docker-Logs;
- **Zugriffs-Log** von gunicorn mit vollständigen Pfaden samt Abfrageparametern;
- **Importläufe und Uploads** in der Daten-Datenbank;
- **Änderungsprotokoll** der Verwaltung.

Es fehlten:
- ein dauerhaftes **Sicherheitsprotokoll** (ASVS 5.0, Kapitel V16): Anmeldungen, Fehlversuche, Änderungen an Passwort, E-Mail und MFA, Verwaltungsaktionen;
- **Fristen:** Die Docker-Logs wuchsen unbegrenzt, Importläufe blieben für immer, abgelaufene Sitzungen ebenso;
- eine **Übersicht für die Verwaltung**, ob der Worker läuft.

## Entscheidungen

### 1. Sicherheitsprotokoll (`security_event`, Konten-Datenbank)

- **Ereignisse:**
  - Anmelden und Abmelden;
  - automatisches Abmelden (Inaktivität oder Höchstdauer);
  - fehlgeschlagene Anmeldung;
  - falscher Code für den zweiten Faktor;
  - erneute Anmeldung vor heiklen Aktionen;
  - Passwort gesetzt, geändert oder zurückgesetzt;
  - E-Mail-Adresse hinzugefügt, entfernt, gewechselt oder bestätigt;
  - zweiter Faktor eingerichtet oder entfernt, Wiederherstellungscodes erneuert;
  - Export, Kontolöschung beantragt;
  - alle Verwaltungsaktionen (einladen, sperren, entsperren, Sitzungen abmelden, Faktor entfernen, Kontoart, löschen, Sicherheitseinstellungen), dabei mit dem handelnden Admin.
- **Inhalt:** Zeit, Ereignis, Konto, handelnde Person (falls nicht das Konto selbst), **gekürzte** Netzadresse (IPv4 /24, IPv6 /48), Browserkennung (gekürzt), ein kurzes Detail.
- **Nie enthalten:**
  - Passwörter, Codes oder Tokens;
  - Gesundheitsdaten;
  - **nicht einmal, welche Datenquellen jemand nutzt.** „Hat ResMed verbunden“ hieße „nutzt ein CPAP-Gerät“, und das gehört nicht neben die Identität (ADR-0008). Was mit den Quellen geschieht, steht weiterhin unter dem Pseudonym in `import_run`.
- **Fehlanmeldungen für unbekannte Adressen** werden ohne die Adresse erfasst. Sie gehört einer Person, die gar keine Nutzerin ist.
- **Nur anfügen:** Der Webprozess darf Einträge anlegen und lesen, aber weder ändern noch löschen (Rechte in `grants_accounts.sql`).
- **Gelöschte Konten:** Wird ein Konto gelöscht, bleiben seine Einträge bis zum Fristende stehen, ohne Bezug zum Konto (`DB_SET_NULL`).
- **Einsehbar:**
  - für jede Person unter Einstellungen → „Mein Sicherheitsprotokoll“;
  - in der Verwaltung als „Sicherheitsprotokoll“ (Recht `view_securityevent`) und je Konto auf dessen Seite.
- **Ausfall:** Kann das Protokoll nicht geschrieben werden, läuft die Aktion trotzdem. Der Fehler steht dann im Anwendungs-Log (ohne Details).

### 2. Fristen

| Was | Frist | Wer löscht |
|---|---|---|
| Sicherheitsprotokoll | 1 Jahr (`KINDLY_SECURITY_LOG_DAYS`) | Hausmeister-Dienst |
| Änderungsprotokoll der Verwaltung | 2 Jahre (`KINDLY_ADMIN_HISTORY_DAYS`), damit Verwaltungshandeln länger nachvollziehbar bleibt | Hausmeister-Dienst |
| Abgelaufene Sitzungen | sofort nach Ablauf | Hausmeister-Dienst |
| Importläufe, abgeschlossene Uploads | 1 Jahr (`KINDLY_IMPORT_LOG_DAYS`) | Worker, je Pseudonym im RLS-Kontext |
| Container-Logs (Anwendung, Zugriffe) | Größenrotation: höchstens 5 × 10 MB je Container, bei heutigem Umfang einige Wochen | Docker |

- **Wo die Fristen stehen:** Sie sind Konfiguration (Umgebungsvariablen), keine Einstellung in der Verwaltung. Rechtlich begründete Fristen sollen nicht nebenbei verstellt werden.
- **Prüfung:** Die Werte sind Vorschläge ohne Rechtsberatung und werden mit der juristischen Prüfung (Datenschutzerklärung, Verzeichnis der Verarbeitungstätigkeiten) bestätigt.

### 3. Hausmeister-Dienst

Ein eigener Container `housekeeping` läuft täglich als Eigentümerrolle der Konten-Datenbank, wie `migrate`. Er übernimmt:
- alte Protokolleinträge löschen;
- abgelaufene Sitzungen und verwaiste Einträge der Sitzungsliste entfernen;
- abgebrochene Kontolöschungen beenden. Das geschah bisher nur beim Start von `migrate`.

Importläufe löscht er **nicht**. Wegen der Row-Level Security sieht er sie gar nicht. Das übernimmt der Worker, der ohnehin im Kontext jedes Pseudonyms arbeitet.

### 4. Logs selbst

- **Anwendungs-Log:** Es kommt als **JSON**, ein Objekt je Zeile (`config/logformat.py`, nur Standardbibliothek). Von Ausnahmen steht nur der Typ darin, keine Tracebacks, weil die Werte aus dem Programmzustand enthalten können.
- **Zugriffs-Log:** Es enthält Zeit, Methode, **Pfad ohne Abfrageparameter** (dort stünden sonst Suchbegriffe wie E-Mail-Adressen), Status, Größe und Dauer. Clientadressen fehlen, gunicorn sieht ohnehin nur Caddy.
- **Container-Logs** rotieren (Abschnitt 2).

### 5. Statuskachel der Verwaltung

Der Worker schreibt einen Herzschlag (`worker_status`) und tägliche Zähler erfolgreicher und fehlgeschlagener Läufe und Uploads (`worker_day`). Beides liegt in der Daten-Datenbank, **ohne Pseudonym und ohne Gesundheitsdaten**.

Die Übersicht der Verwaltung zeigt:
- ob der Worker in den letzten 5 Minuten lief;
- Läufe von heute und gestern;
- wartende Uploads;
- fehlgeschlagene Anmeldungen der letzten 24 Stunden.

## Alternativen

| Alternative | Warum nicht (jetzt) |
|---|---|
| Ein zentrales Log-System (Loki, OpenSearch, Graylog) | Ein weiterer Dienst samt Betrieb. Die JSON-Zeilen lassen sich später ohne Änderung im Code dorthin schicken. Sinnvoll mit der Produktions-VM. |
| Sicherheitsereignisse nur im Anwendungs-Log | Nicht durchsuchbar, nicht für Nutzer einsehbar, Frist nur über die Größe steuerbar. |
| Paket wie `django-auditlog` oder `django-easy-audit` | Neue Abhängigkeit. Sie protokollieren Modelländerungen, nicht Anmeldeereignisse. Unsere Ereignisse sind wenige und klar umrissen. |
| Volle IP-Adressen | Mehr Personenbezug als nötig. Zum Erkennen von „das war nicht ich“ reicht das Netz. Die vollständige Adresse der *aktuellen* Sitzungen zeigt weiterhin die Sitzungsliste von allauth. |

## Konsequenzen

- **Neu:** die Tabellen `security_event` (Konten), `worker_status` und `worker_day` (Daten) sowie der Dienst `housekeeping`.
- **Rechte:** Der Worker darf alte `import_run`- und `file_upload`-Zeilen löschen, nur im RLS-Kontext.
- **ASVS V16** ist damit in den Grundzügen abgedeckt. Eine vollständige Prüfung dieses Kapitels steht aus.
