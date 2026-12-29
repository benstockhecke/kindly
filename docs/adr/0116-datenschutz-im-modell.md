# ADR-0116: Systemschnitt und Datenschutz im Modell

- Status: Angenommen
- Datum: 2026-12-08
- Auftrag: [auftrag-datenarchitektur-2026-12-08.md](../auftrag-datenarchitektur-2026-12-08.md), AP 5 (DA-14, DA-16, DA-17, DA-18, DA-23 bis DA-26), Entscheidung E5

## Kontext

ADR-0008 trennt zwei Datenbanken: In `kindly_accounts` steht, wer jemand ist, in `kindly_data` die Gesundheitsdaten unter einem Pseudonym. Das Review fand die Trennung im Code sauber, im Inhalt aber durchlässig:
- **Klartext in der Daten-DB:** Namen und E-Mail-Adressen von Kolleginnen standen im Label einer Teamfreigabe. Dokumenttitel waren der Dateiname, etwa „Arztbrief_Nachname_Vorname“. Kontaktnotizen, Namen von Reitern und Zeiträumen („Klinikaufenthalt“) und eigene Skills standen ebenfalls im Klartext.
- **Gesundheitshinweise in der Konten-DB:** Pakete wie „depression“, CPAP, Frauengesundheit und Geschlecht standen neben der E-Mail.
- **Stufe 3:** Getrennte Server waren keine reine Konfigurationsänderung.
- **Fehlende Fristen:** für Grabsteine, Rückmeldetexte und Wissensmarken.
- **Konto-IDs der Quellen:** Sie standen im Klartext.

## Entscheidung

1. **Freitext verschlüsselt (DA-14):**
   - `core.sealed.SealedTextField` hält die Box von `core.notes` in einer JSON-Spalte. Sie ist an Person, Tabelle und Spalte gebunden. Der Code liest und schreibt weiter Klartext am Attribut.
   - Verschlüsselt sind: `documents_document.title`, `contacts_contact.note`, `analysis_board.name`, `analysis_named_period.name`, `share.label` sowie die Namen eigener Skills in `mind_settings.skills`.
   - Ein Dokument ohne Titel heißt jetzt „Art, Datum“, nie wie die Datei.
   - Eine Teamfreigabe übernimmt nur das eigene Label. Den Namen der Kollegin zeigen die Listen aus der Konten-DB. Die Migration entfernt vorhandene Namen aus Labels, aber nur, wenn der Zusatz genau dem damals angehängten Namen entspricht.
   - Alter Klartext bleibt lesbar (als JSON-Zeichenkette). Der Worker-Auftrag `core.seal` verschlüsselt ihn je Person; die Migration meldet ihn für jede Person an.
   - Ein Architekturtest prüft jedes Textfeld der Daten-Apps: verschlüsselt, mit festen Werten, oder mit Grund in einer Liste. Auf der Liste stehen Codes und Hashes, der Katalog, das Forschungswissen und, bewusst, das Adressbuch (ADR-0043).
2. **Profil unter dem Pseudonym (DA-16):**
   - `modules`, `packages`, `womens_health`, `body_formula` und `birth_year` stehen in `profile_settings` in `kindly_data`, zusammen mit der Zeitzone aus ADR-0113. Mit RLS und im Export.
   - Das Konto liest und schreibt sie wie bisher (`user.packages = …`, `user.save(update_fields=[…])`). Eigenschaften am Modell leiten das in die Daten-DB um.
   - Die Migration kopiert die Werte und leert die alten Spalten.
   - **Abweichung vom Auftrag:** Die Spalten selbst entfallen erst im nächsten Release (Expand/Contract nach Sadalage/Ambler), damit ein Rücksprung noch startet. Bis dahin sind sie leer.
3. **Stufe 3 vorbereitet (DA-17):**
   - Jede Verbindung kann eigene Werte haben (`POSTGRES_ACCOUNTS_HOST/PORT/USER/PASSWORD_FILE`, `POSTGRES_DATA_*`), mit Rückfall auf die gemeinsamen.
   - Das Init-Skript legt nur die Datenbanken an, die `KINDLY_DATABASES` nennt.
   - `backup.sh` sichert jede Datenbank aus ihrem Dienst (`KINDLY_ACCOUNTS_DB_SERVICE`, `KINDLY_DATA_DB_SERVICE`).
   - `compose.split.yaml` startet zwei Server. Der Server der Konten-DB hängt in einem eigenen Netz, in dem Worker und Assistent nicht sind. Ergebnis der Testsuite dort: siehe Nachtrag.
4. **Datenarten-Katalog (DA-18):**
   - `docs/recht/datenarten.md` enthält je Modell Tätigkeit, Zweck, Rechtsgrundlage, Frist und Durchsetzung, mit Adressbuch (Betroffene: Dritte), Grabsteinen und Freigabe-Protokoll.
   - `tests/test_datenarten.py` vergleicht ihn mit den Modellen. Dafür kommt die Datei mit ins Test-Image.
   - Er ist nicht anwaltlich geprüft. Offene Rechtsfrage: Art. 14 für das Adressbuch.
5. **Fristen (DA-23, DA-25, DA-26):**
   - **Grabsteine:** Der Inhalt eines an der Quelle gelöschten Rohdatensatzes wird nach 30 Tagen geleert. Die Zeile bleibt, damit nichts neu importiert wird. Das macht der Worker beim Abruf der Verbindung.
   - **Rückmeldungen:** Text und interne Notiz einer erledigten oder abgelehnten Rückmeldung werden nach 12 Monaten geleert (Housekeeping).
   - **Wissensmarken:** Sie entstehen aus Schlüssel und Pseudonym und werden geleert, sobald ein Eintrag bestätigt ist. Nach einer Kontolöschung weist eine Marke auf niemanden mehr. Vorhandene bestätigte Einträge verlieren ihre Marken per Migration.
6. **Konto-IDs als HMAC (DA-24):**
   - Der Worker bildet `external_account_id` als HMAC mit einem eigenen Schlüssel (`account_id_key`; `secrets-init` legt ihn an, nur der Worker bekommt ihn). Das gilt auch für FDDB.
   - Alte IDs rechnet `core.seal` um, an der Verbindung und an allen Rohdaten.
   - **Ausnahme:** ResMed-Seriennummern bleiben. Die Person sieht und tippt sie selbst, und sie sind das Gerät, nicht ein Konto bei einem Anbieter.

## Abnahme (2026-12-08)

- `compose.split.yaml`: Die volle Testsuite lief gegen zwei Server (1077 grün; die 13 roten Tests waren Fehler im neuen Code, keine der Trennung, und sind behoben). Im Worker-Container löst der Name des Konten-Servers nicht auf, der Daten-Server ist erreichbar.
- kindly-dev nach dem Deploy: alle Profile umgezogen, die alten Spalten leer, kein Klartext mehr in Titeln und Labels, alle Konto-IDs als HMAC, die Aufträge `core.seal` abgearbeitet.

## Alternativen

- **Ganze Zeilen verschlüsseln oder eine verschlüsselte Datenbank:** Das schützt nicht vor dem, der den Schlüssel des Servers hat. Die Trennung ist die Absicht von ADR-0008.
- **Namen über Auswahllisten statt Freitext:** Das geht an der Nutzung vorbei („Hausärztin Müller“ ist genau das, was man schreibt).
- **Profilspalten sofort entfernen:** Ein Rücksprung auf die Vorversion fände sie dann nicht mehr.

## Konsequenzen

- Verschlüsselte Felder lassen sich in der Datenbank weder filtern noch sortieren. Sortiert wird in Python (Listen sind klein).
- Nach dem Deploy läuft `core.seal` einmal je Person.
- Ein Rücksprung auf eine ältere Version kann in die JSON-Spalten nicht schreiben. Die Daten bleiben erhalten, aber Speichern dieser Felder scheitert bis zum erneuten Update.
- Nächstes Release: `accounts` 0026 entfernt die leeren Profilspalten.

## Regulatorik

- **Zweck und Empfänger:** unverändert.
- **Art. 32 DSGVO:** Pseudonymisierung und Verschlüsselung gestärkt.
- **Verzeichnis:** Der Datenarten-Katalog ergänzt `docs/recht/verarbeitungsverzeichnis.md`. Das Adressbuch (Dritte) und die Fristen sind dort nachzutragen, wenn die Anwältin den Katalog gesehen hat.
