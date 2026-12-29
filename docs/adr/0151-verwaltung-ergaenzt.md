# ADR-0151: Verwaltung ergänzt – Systemzustand, Notbremse für Datenquellen, Mails, Datenschutz, Vermerke, Rollen auf Zeit

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0141 (Verwaltung), ADR-0148 (Protokolle), ADR-0150 (Rollenkonzept v2)

## Kontext

Ben (2026-12-10): „Welche Funktionen würden die Verwaltung noch sinnvoll ergänzen?“ Ich habe neun Punkte vorgeschlagen, sieben davon zum Bauen. Ben: „Setze alles nach deinen Empfehlungen um. Entscheide selber.“

Bisher fehlte:
- ein Blick auf das, was ausfällt, ohne dass es jemand merkt: Backup, Zertifikat, Speicher, ablaufende Zugangsdaten bei Anbietern;
- ein Weg, eine Datenquelle für alle anzuhalten;
- ein Ort für DSGVO-Vorgänge, die nicht über kindly selbst laufen.

## Entscheidung

### 1. Systemzustand (Seite „System“, jedes Verwaltungskonto)

| Was | Woher | Warnung in der Übersicht |
|---|---|---|
| Release und seit wann | `Release`, nach jedem `migrate` eingetragen | – |
| Letzte Sicherung, Fehlschläge | `deploy/backup.sh` meldet jeden Lauf mit `manage.py record_backup` (`BackupRun`): wann, ob fertig, wie groß, nie der Inhalt | älter als `KINDLY_BACKUP_MAX_HOURS` (Release: 26 h; Staging: 0, keine erwartet) oder zuletzt fehlgeschlagen |
| Kopie außer Haus | `record_backup --offsite`, sobald es sie gibt | erst, wenn einmal eine verzeichnet wurde |
| TLS-Zertifikat | Der Webprozess fragt Caddy im internen Netz (`KINDLY_TLS_CHECK`, `caddy:443`) und liest nur das Ablaufdatum. Er braucht dafür kein Internet. Eine Stunde zwischengespeichert. | unter 14 Tagen (Caddy erneuert 30 Tage vorher) |
| Speicher | belegter Anteil der Platte, Größe beider Datenbanken | ab 85 % (`KINDLY_DISK_WARN_PERCENT`) |
| Fristen | `Deadline`, von Hand eingetragen: Client-Secrets (Microsoft höchstens 24 Monate), Domain, Verträge | je Frist eine eigene Vorwarnzeit, Standard 30 Tage |
| Einwilligung | wie viele Personen der aktuellen Fassung zugestimmt haben (ADR-0103) | – |

Die Übersicht zeigt oben einen Kasten „Zu tun“ mit allen Warnungen, die das Konto sehen darf.

### 2. Datenquellen und Notbremse (Seite „Datenquellen“, ersetzt den Menüpunkt „Zeitplan“)

**Je Dienst zeigt die Seite:**
- die verbundenen Konten und wie viele davon Aufmerksamkeit brauchen. Das sind wöchentliche Summen aus der Nutzungszählung (ADR-0122), im Kontext jeder Person gezählt. Der Webprozess sieht die Verbindungen anderer nie (RLS).
- Läufe und Fehler der letzten 24 Stunden mit den häufigsten Fehlerarten, aus dem Betriebsprotokoll.
- den letzten Erfolg.

**Notbremse:**
- **Was angehalten wird:** Ein Dienst lässt sich für alle anhalten (`Schedule.paused`). Dann fragt der Worker nichts mehr ab, prüft keine neue Verbindung und schreibt nichts hinein, etwa in Kalender.
- **Was bleibt:** Verbindungen, Schlüssel und Daten. Fortsetzen macht weiter, wo es aufgehört hat; angehaltene Aufträge schauen alle 15 Minuten nach.
- **Was Personen sehen:** „Vorübergehend angehalten“ mit einem Satz zum Grund.
- **Wer und wie:** Neues Recht `sources.pause_source`, als heikel markiert, in „Betrieb“ und „Verwaltung“. Nur nach frischer Anmeldung, mit Eintrag im Änderungsverlauf und damit im Audit-Log.
- **Dateiquellen** lassen sich nicht anhalten; dort wird kein Dienst gefragt.

### 3. Mails (unter „Betrieb“)

- **Vorschau:** Jede Mail, die kindly verschickt, in Du- und Sie-Form, mit erfundenen Beispielwerten.
- **Test-Mail:** „Test-Mail an mich senden“ geht nur an die eigene Adresse. So reicht das Recht `accounts.preview_mail` an niemanden sonst heran.

### 4. Datenschutz (Seite „Datenschutz“)

**Anfragen nach der DSGVO** (`DataRequest`), die per Mail, Brief oder Telefon kamen:
- Inhalt:
  - Art (Art. 15 bis 21, Widerruf);
  - Eingang;
  - Konto oder Anfragende;
  - „Identität geprüft“;
  - Stand;
  - beantwortet am;
  - was getan wurde.
- Frist: ein Monat, bei Verlängerung drei (Art. 12 Abs. 3). Am Monatsende zählt der letzte Tag des kürzeren Monats.
- Die Übersicht warnt eine Woche vorher und bei Überschreitung.

**Verzeichnis der Datenpannen** (`Breach`, Art. 33 Abs. 5):
- Inhalt: wann bekannt, was, welche Daten, wen, Risiko, Gründe, Maßnahmen, gemeldet am, Betroffene benachrichtigt am.
- 72-Stunden-Frist: Die Übersicht zählt die verbleibenden Stunden, solange eine Panne mit Risiko nicht gemeldet ist.
- Der Abschluss wird verweigert, wenn bei Risiko die Meldung fehlt oder bei hohem Risiko die Benachrichtigung. „Risiko unwahrscheinlich“ braucht eine Begründung.

**Rechte und Rollen:**
- Neue Rechte im neuen Bereich „Datenschutz“: `view/change_datarequest`, `view/change_breach`.
- Neue vordefinierte Rolle „Datenschutz“.
- „Sicherheit“ bekommt das Verzeichnis der Datenpannen.
- „Prüfung“ sieht beides, ändert nichts.

### 5. Vermerke am Konto

- **Inhalt:** Ein kurzer Vermerk zum Anlass, z. B. „bekannte Nummer zurückgerufen, Identität geprüft“. Das Audit-Log sagt nur, was getan wurde.
- **Recht:** `accounts.add_accountnote`, in „Support“. Vermerke an Verwaltungskonten schreiben nur Eigentümer (ADR-0141, E2).
- **Export:** Vermerke und Anfragen nach der DSGVO stehen im Export der Person (`administration_notes`, `requests_under_the_gdpr`, Art. 15). Deshalb weist das Feld darauf hin: nie Gesundheitsdaten.

### 6. Rollen auf Zeit

- **Vergabe:** Bei der Rollenvergabe kann jede Rolle einen letzten Tag bekommen (`RoleExpiry`), etwa für eine Vertretung. Ein Tag in der Vergangenheit wird abgelehnt.
- **Ablauf:** Der Housekeeping-Dienst nimmt die Rolle nach diesem Tag weg, innerhalb von fünf Minuten nach Mitternacht. Er trägt das ins Sicherheitsprotokoll und ins Audit-Log ein (Akteur „housekeeping“). Rechte werden bei jeder Anfrage neu gelesen; sie gehen also sofort, ohne dass Sitzungen enden.
- **Eigentümer** lässt sich nicht auf Zeit vergeben.

### Bewusst nicht gebaut

- **„Als Person anmelden“:** Die Verwaltung sähe Gesundheitsdaten (ADR-0141).
- **Massenmails:** Dafür gibt es die Ankündigungen (ADR-0146).

## Konsequenzen

- **Neue Tabellen:**
  - in der Datenbank `kindly_accounts`: `accounts_release`, `accounts_backup_run`, `accounts_deadline`, `accounts_data_request`, `accounts_breach`, `accounts_account_note`, `accounts_role_expiry`;
  - in `kindly_data` eine neue Spalte `schedule_setting.paused`.
- **Produktion:** Der nächtliche Backup-Timer meldet sich nach dem Update von selbst. Ohne Sicherung warnt die Übersicht nach 26 Stunden.
- **Für Ben nach dem Update:** Unter „System → Fristen“ die Ablaufdaten der Client-Secrets eintragen, sobald Google und Microsoft registriert sind.
- **Tests:** `tests/test_administration_additions.py`.

## Regulatorik

- **DSGVO:**
  - Das Verzeichnis der Datenpannen erfüllt Art. 33 Abs. 5.
  - Die Anfragen belegen Art. 12 Abs. 3 und Art. 5 Abs. 2 (Rechenschaft).
  - Vermerke und Anfragen sind personenbezogen und stehen deshalb im Export.
  - Verarbeitungsverzeichnis: neue Tätigkeit 16 „Betroffenenanfragen, Datenpannen, Vermerke der Verwaltung“ (Art. 6 Abs. 1 lit. c). Der Datenarten-Katalog hat eine Zeile je neuer Tabelle.
  - **Fristen:**
    - Anfragen bleiben drei Jahre nach der Antwort als Nachweis (regelmäßige Verjährung, § 195 BGB); danach löscht sie der Housekeeping-Dienst.
    - Pannen bleiben unbefristet. Sie enthalten keine Namen.
    - Die verzeichneten Sicherungsläufe bleiben ein Jahr.
    - Vermerke gehen mit dem Konto.
- **MDR:** nicht berührt.
