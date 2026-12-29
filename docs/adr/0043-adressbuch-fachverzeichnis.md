# ADR-0043: Adressbuch und Fachverzeichnis

- Status: Angenommen
- Datum: 2026-12-04
- Baut auf: [ADR-0033](0033-kontoarten-und-freigabewege.md) (Fachkonten), [ADR-0042](0042-themen-anspannung-antrieb-krisenplan.md) (Krisenplan)
- Ändert: ADR-0033 – Fachkonten sind auffindbar

## Kontext

Ben wünscht ein Adressbuch für Psychotherapie, Ärztinnen, Ärzte und Ähnliche, damit sie im Bedarfsfall direkt genannt werden.
- **Live-Suche:** Beim Eintippen eines Namens soll ein vorhandenes Fachkonto erscheinen und sich auswählen lassen; sonst legt man den Kontakt nur für sich an.
- **Verknüpfung:** Ein verknüpfter Kontakt soll Änderungen der Kontaktdaten weitergeben, und die Person erfährt davon.
- **Schutz:** Die Kontaktdaten müssen nicht verschlüsselt werden, aber die Beziehung muss geschützt sein.
- **Fachkonten:** Sie sind geschäftlich; der Datenschutz ist dort weniger kritisch.

## Entscheidung

1. **Adressbuch** (`/contacts/`, App `contacts`, im Profilmenü):
   - **Felder:** Name, Rolle (Psychotherapie, Psychiatrie, Hausarztpraxis, Fachärztin/Facharzt, Klinik, Labor, Apotheke, andere Therapie, Krisendienst, Privatperson, Sonstiges), Praxis, Telefon, E-Mail, Adresse, eigene Notiz, „im Krisenplan zeigen“.
   - **Speicherung:** in der Gesundheitsdatenbank, nicht verschlüsselt, mit Zeilenschutz (nur die eigenen Zeilen). Die Beziehung „diese Person hat diese Psychiaterin“ ist so geschützt wie alle Gesundheitsdaten und für die Verwaltung unsichtbar.
   - **Ausnahme im Pseudonym-Test:** Die Gesundheitsdatenbank enthält jetzt E-Mail-Adressen, aber nur die der Kontakte, nie die der Person.
2. **Fachverzeichnis:**
   - **Wer erscheint:** nur freigegebene Fachkonten (ADR-0035), die „Menschen können mich in kindly finden“ nicht abgeschaltet haben (voreingestellt an).
   - **Suche:** ab drei Buchstaben nach Name, Praxis oder Ort, höchstens acht Treffer, nur für persönliche Konten.
   - **Antwort:** Name, Beruf, Praxis, Telefon, E-Mail für Patientinnen und Patienten, Adresse, dazu ein signiertes Kennzeichen, das eine Stunde gilt. Keine Anmelde-E-Mail, kein Pseudonym.
   - **Persönliche Konten** erscheinen nie.
   - **Neu im Profil der Fachkonten:** Telefon, E-Mail für Patientinnen und Patienten, Adresse, Auffindbarkeit.
3. **Verknüpfung:**
   - Ein gewählter Eintrag speichert das Pseudonym der Fachperson (wie bei Freigaben) und die zuletzt gesehenen Angaben.
   - **Anzeige:** Name und Kontaktdaten kommen dann immer aus ihrem Konto.
   - **Bei Änderungen:**
     - Die Startseite weist darauf hin.
     - Das Adressbuch zeigt alt und neu.
     - „Verstanden“ übernimmt den neuen Stand als gesehen.
   - **Konto weg oder nicht mehr freigegeben:** Die zuletzt gesehenen Angaben bleiben.
   - **„Verknüpfung lösen“** macht den Kontakt zu einem eigenen Eintrag.
4. **Nutzung:**
   - Der Krisenplan zeigt die markierten Kontakte mit anklickbarer Nummer.
   - „Daten mit diesem Kontakt teilen“ öffnet eine neue Freigabe mit passender Beziehungsart, E-Mail und Bezeichnung vorausgefüllt.

## Begründung

- **Suche nach Name statt nach E-Mail:** ADR-0033 verspricht, nie zu verraten, ob es zu einer E-Mail-Adresse ein Konto gibt. Das gilt für persönliche Konten weiter. Fachkonten sind geschäftlich, wie ein Praxisschild; ihre Auffindbarkeit ist ihre eigene Einstellung.
- **Ungeprüfte Fachkonten** erscheinen nicht. So kann sich niemand vor der Prüfung als Fachperson ausgeben und in Adressbüchern landen.

## Konsequenzen

- Die Datenschutzerklärung muss das Verzeichnis und die Weitergabe der Praxisangaben an Nutzende nennen; bestehende Fachkonten sind voreingestellt auffindbar.
- Eine Drosselung der Suche (Anfragen pro Minute) fehlt noch. Mindestlänge und Trefferzahl begrenzen das Auslesen nur.
- Später möglich: Nachrichten oder Termine mit verknüpften Fachleuten.
