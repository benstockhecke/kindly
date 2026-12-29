# ADR-0141: Grenzen der Verwaltung

- Status: Angenommen
- Datum: 2026-12-09
- Ergänzt ADR-0012 und ADR-0014, ändert in ADR-0012 die „Regeln für jede Aktion“

## Kontext

Die Funktionsprüfung des Verwaltungsbereichs vom 2026-12-09 (`docs/auftrag-verwaltung-2026-12-09.md`, Belege in `docs/verwaltung-2026-12-09/tests.md`) ergab: Die Alltagsabläufe funktionieren, aber die Grenzen der Verwaltung haben Lücken.

- **Sperrliste:** Die Trennung von Verwaltung und Nutzung war eine Sperrliste vom 2026-12-01. Verwaltungskonten kamen deshalb in Medikamente, Erinnerungen, Fragebögen, Plan, Ziele und die Zielgruppen-Module und konnten dort Gesundheitsdaten anlegen (VER-01). Fachkonten kamen in die Zielgruppen-Module (VER-02).
- **`/admin/`:** Djangos Admin ließ jedes Verwaltungskonto hinein. Seine Aktionen „Sitzungen abmelden“ und „Einladung erneut senden“ standen sogar der Nur-lesen-Rolle „Prüfung“ offen, ohne frische Anmeldung und ohne Protokoll (VER-03). Die Sicherheitseinstellungen ließen sich dort ohne frische Anmeldung ändern (VER-06).
- **Keine Rangfolge:** Rollen kannten keine Rangfolge. Ein Support-Konto konnte ein eingeladenes Verwaltungskonto mit mehr Rechten übernehmen (VER-04) und Verwaltungskonten sperren oder ihnen den zweiten Faktor nehmen (VER-05).
- **Abweichende Regeln:** Fachkonten ließen sich ohne frische Anmeldung freigeben, und die Freigabe ließ sich nicht zurücknehmen. Wissen ließ sich ohne Eintrag im Änderungsprotokoll freigeben (VER-07, VER-08).

Ben hat die Entscheidungen delegiert. Getroffen sind sie im Auftrag, Abschnitt 5. Diese ADR hält sie fest, zusammen mit den Details, die beim Umsetzen entschieden wurden.

## Entscheidung

### E1: Freigabeliste statt Sperrliste

Was nicht ausdrücklich erlaubt ist, ist verboten (fail-closed). `accounts/middleware.py` prüft jede aufgerufene Seite gegen eine Liste.

**Ein Verwaltungskonto erreicht:**
- die Namespaces `administration` und `admin`;
- die Seiten des eigenen Kontos, nämlich:
  - alle Seiten von allauth (`account_*`, `mfa_*`, `usersessions_*`): Anmeldung, Abmeldung, Passwort, E-Mail, zweiter Faktor, Sitzungen, frische Anmeldung;
  - das eigene Sicherheitsprotokoll (`security_log`);
  - das Profil (`personal_settings`, `profile_picture`) und die Anrede (`address_choice`);
  - die Rechtstexte und Einwilligung (`privacy`, `imprint`, `consent`);
  - `version`, `favicon` und `session_keep_alive`.

Alles andere führt zur Übersicht der Verwaltung. Eine Adresse, die es nicht gibt, bleibt 404.

**Details, die beim Umsetzen entschieden wurden:**
- **Profil (`/settings/`):** Für ein Verwaltungskonto zeigt das Profil schon seit ADR-0012 nur Name, Bild, Sprache, Zeitzone und Anrede. Größe, Geburtsjahr, Frauengesundheit und der volle Name fallen weg. Es ist damit eine Kontoseite und steht in der Liste. Eine eigene Seite für die Sprache gibt es nicht, die Sprache wird im Profil gewählt. Ein Test sichert, dass dort keine Gesundheitsfelder erscheinen.
- **Nicht erreichbar sind:**
  - Export und Kontolöschung, wie bisher;
  - Ansicht und Rückmeldeformular;
  - Gast-Links (`/s/…`), denn auch ein Gast-Link zeigt Gesundheitsdaten;
  - die öffentlichen Seiten (`/fuer/…`).

**Ein Fachkonto erreicht:**
- `care`: die Personen, die es begleitet;
- die eigene Startseite (`home`) und ihr Anordnen (`home:save`, `home:add`, `home:settings`). Schnelleintrag und Muskelkater unter demselben Präfix bleiben gesperrt;
- dieselben Kontoseiten wie ein Verwaltungskonto, dazu Praxis und Team (`practice`), Datendownload (`export_data`, `export_download`) und Kontolöschung (`delete_account`);
- Gast-Links (`guest`), weil eine Person ihrer Ärztin auch einen Link schicken kann;
- das Rückmeldeformular der Beta (`feedback`). Es erscheint bei Fachkonten.

Alles andere führt zur Startseite. Die Prüfung vor der Freigabe (ADR-0035) bleibt wie sie war.

Zum Adressbuch: Der Auftrag nennt es für Fachkonten. Das Adressbuch (`contacts`) ist aber das persönliche Adressbuch einer Person. Fachkonten pflegen ihren Eintrag im Fachverzeichnis (ADR-0043) im Profil und unter „Praxis und Team“. `contacts` bleibt deshalb für Fachkonten gesperrt, wie bisher.

**Absicherung:** `tests/test_admin_boundaries.py` ruft jedes URL-Muster des Projekts ohne Pflichtparameter auf, einmal als Verwaltungskonto und einmal als Fachkonto. Dort steht die Freigabeliste bewusst noch einmal ausgeschrieben, nicht aus der Middleware übernommen. Ein neues Modul ohne Eintrag lässt den Test also nicht scheitern, es ist einfach zu. Erst wer die Liste in der Middleware erweitert, muss das im Test nachziehen.

**Bestandsdaten:**
- `python manage.py count_admin_data` zählt je Tabelle, wie viele Zeilen unter den Pseudonymen von Verwaltungskonten liegen. Inhalte zeigt der Befehl nie, und er ändert nichts.
- Nicht mitgezählt werden das Pseudonym selbst, das Profil (Zeitzone, Module) und die Auftragswarteschlange.
- Über das Löschen entscheidet Ben.

### E2: Verwaltungskonten verwaltet nur „alle Rechte“

Jede Aktion an einem Konto mit `is_staff` oder `is_superuser` verlangt ein Konto mit allen Rechten. Das betrifft:
- Einladung erneut senden und Einladungslink zeigen;
- sperren und entsperren;
- Sitzungen abmelden;
- zweiten Faktor entfernen.

Ausgenommen bleibt „eigene andere Sitzungen abmelden“. Die Seite eines Verwaltungskontos zeigt Konten ohne alle Rechte keine Knöpfe.

### E3: `/admin/` nur mit allen Rechten und ohne Nebenwege

- **Zugang:** `admin.site.has_permission` verlangt `is_active and is_superuser`. Andere Verwaltungskonten bekommen 403.
- **Aktionen:** Die Admin-Aktionen „Einladung erneut senden“ und „Sitzungen abmelden“ entfallen. Beides gibt es in kindlys Verwaltung mit frischer Anmeldung und Protokoll.
- **Sicherheitseinstellungen:** Sie sind in `/admin/` schreibgeschützt.
- **Nutzer:** `is_active`, `is_staff`, `is_superuser`, `groups` und `user_permissions` sind im Nutzer-Admin schreibgeschützt.
- **Rückfallebene** für Notfälle bleibt der Server: `manage.py invite_user … --grant --superuser`.

### E4: Frische Anmeldung nach Art der Aktion, Protokoll immer

- **Mit frischer Anmeldung:**
  - alles an Konten, Rechten, Rollen und Einladungen;
  - die Sicherheitseinstellungen;
  - der Zeitplan, der schon so gebaut war;
  - das Freigeben, Ablehnen und Zurücknehmen von Fachkonten. Eine Freigabe öffnet geteilte Gesundheitsdaten.
- **Ohne frische Anmeldung, aber immer mit Eintrag im Änderungsprotokoll:** Katalog, Wissen und Rückmeldungen.

ADR-0012 ist entsprechend geändert.

### E5: Freigabe eines Fachkontos zurücknehmbar

- Für freigegebene Fachkonten gibt es auf der Seite „Fachkonten“ und auf der Kontoseite die Aktion „Freigabe zurücknehmen“. Sie verlangt eine Bestätigung und eine frische Anmeldung.
- Danach steht das Konto auf „abgelehnt“. Es gibt einen Eintrag `professional_rejected` im Sicherheitsprotokoll und einen im Änderungsprotokoll, und die Sitzungen des Kontos werden beendet.
- Der Zugriff auf geteilte Daten endet sofort, weil die Ansicht der Fachkonten `professional_approved` prüft.
- Ein Konto mit allen Rechten kann es wieder freigeben.

### E6: Gespeicherte Kennungen im Änderungsverlauf bleiben

Kennungen wie „locked“ oder „sessions ended“ bleiben gespeichert, wie sie sind. Übersetzt wird nur die Anzeige über eine Zuordnung (`accounts/administration.py`, `CHANGE_TEXTS`). Unbekannte Kennungen erscheinen unverändert.

### Kleinere Korrekturen (VER-09 bis VER-13)

- **Knöpfe:** Die Kontoseite zeigt nur Aktionen, für die das Recht vorhanden ist.
- **Übersicht:** Sie zeigt den Link zu fehlgeschlagenen Anmeldungen nur mit Leserecht für das Sicherheitsprotokoll.
- **Zahlen der Übersicht:**
  - „Offene Einladungen“ zählt nur aktive Konten.
  - „Ohne zweiten Faktor“ zählt nur Konten mit Passwort.
  - Fehlgeschlagene Anmeldungen stehen getrennt nach falschem Passwort und falschem Code, je mit eigenem Link.
- **Konto in Löschung:** Es lässt sich nicht entsperren. Konten mit allen Rechten können die Löschung abschließen, mit Bestätigung.
- **Gesperrte eingeladene Konten:** Für sie gibt es weder erneute Einladung noch Einladungslink. Der Hinweis lautet „Erst entsperren“.

## Alternativen

| Alternative | Warum nicht |
|---|---|
| Sperrliste ergänzen | Schlägt bei jedem neuen Modul wieder fehl. Seit 2026-12-01 fehlten 17 Bereiche. |
| Rangfolge der Rollen (z. B. Sicherheit > Support) | Komplizierter, und jede neue Rolle bräuchte einen Rang. Die einfachste sichere Regel ist: Verwaltungskonten verwaltet nur „alle Rechte“. |
| `/admin/` ganz abschalten | Er bleibt als Rückfallebene für ungewöhnliche Fälle nützlich. Schreibgeschützt bei Rechten und Sicherheit schadet er nicht. |
| Frische Anmeldung für jede Aktion | Inhaltspflege alle 5 Minuten mit Passwort zu unterbrechen bringt wenig Schutz und viel Reibung. Das Protokoll zeigt, wer was geändert hat. |

## Begründung

- Die Grenzen, die ADR-0012 und ADR-0014 zusagen, gelten jetzt auch für Neues und auf Nebenwegen.
- **Geringste Rechte, serverseitig geprüft:** OWASP ASVS 5.0 V8.
- **Sicherheitsrelevante Ereignisse protokolliert:** V16.
- **Schutz durch Technikgestaltung, Zugriff nur für Befugte:** DSGVO Art. 25 und 32.

## Konsequenzen

- **Neue Kontoseiten:** Jede neue Kontoseite für Verwaltungs- oder Fachkonten muss bewusst in die Liste in `accounts/middleware.py` und in den Test.
- **Verlorenes Handy:** Ein Support-Konto kann einem Verwaltungskonto mit verlorenem Handy nicht mehr helfen. Das macht ein Konto mit allen Rechten.
- **Ungewöhnliche Fälle an Rechten** löst man in kindlys Verwaltung oder auf dem Server, nicht mehr in `/admin/`.
- **Für Ben:** Bis diese Änderungen in der Produktion sind, keine weiteren Verwaltungskonten einladen und keine Rollen vergeben. Die Zahlen von `count_admin_data` für Staging und Produktion legt die Entwicklungssitzung vor.

## Regulatorik

- **Zweckbestimmung:** unverändert. Es geht um Betrieb und Zugriffsschutz, keine medizinische Funktion.
- **MDR:** grün.
- **Neue Empfänger:** keine. Der Kreis derer, die Gesundheitsdaten erreichen, wird kleiner.
