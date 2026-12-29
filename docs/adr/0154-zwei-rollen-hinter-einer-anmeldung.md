# ADR-0154: Zwei Rollen hinter einer Anmeldung – eigener Bereich und Pflege von Angehörigen

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0153 (Angehörigenkonto), ADR-0142 (Kontoart steht fest)

## Kontext

**Bisher (ADR-0153):** Pflegende Angehörige hatten ein eigenes Konto. Jedes Konto braucht in allauth eine eigene E-Mail-Adresse. Wer auch ein Personenkonto hat, hätte also eine zweite Adresse gebraucht.

**Ben (2026-12-10):** „Ein Wechsel der Rolle soll möglich sein. Privatpersonen haben oftmals nur eine Mailadresse und nutzen die sowohl als Angehöriger, als auch als Nutzer.“

**Ziel:** Eine Anmeldung, zwei Rollen. Die Rollen dürfen sich nicht vermischen: Die Daten der gepflegten Person dürfen nie neben den eigenen stehen (ADR-0153: kein Vergleich).

## Entscheidung

**Verknüpfte Profile** (Bens Wahl unter zwei Möglichkeiten).

**Datenmodell:**
- Die zweite Rolle ist ein eigenes Konto (`User`) mit eigener Kontoart, eigenem Pseudonym und eigenen Daten.
- Es hat keine E-Mail-Adresse und kein Passwort. Das Feld `User.login` zeigt auf das Konto, mit dem man sich anmeldet.
- Die gespeicherte Adresse ist ein Platzhalter `profile-…@profiles.invalid`. Die Domain ist reserviert, an sie kommt nie eine Mail an.
- **Erlaubt:** Ein Profil ist ein Personen- oder Angehörigenkonto. Je Anmeldung gibt es höchstens eins von jeder Art, nie dieselbe Art wie die Anmeldung, nie bei Verwaltungskonten. Zwei Constraints in der Datenbank sichern das.

**Wechsel:**
- Im Menü unter dem Namen steht „Rolle wechseln“, mit der aktiven Rolle.
- Die Seite `settings/role/` zeigt beide Rollen: „Mein eigener Bereich“ und „Pflege von Angehörigen“.
- Der Wechsel steht im Sicherheitsprotokoll der Anmeldung (`profile_switched`).
- Jede Anmeldung beginnt in der eigenen Rolle der Anmeldung. Wer gerade für jemanden handelt (ADR-0057), hört beim Wechsel damit auf.

**Technik:**
- `accounts.profiles.ProfileMiddleware` gibt den Seiten das aktive Profil als `request.user` und die Anmeldung als `request.login_user`.
- Row-Level Security, Kontoart und alle Seiten arbeiten dadurch wie bei jedem Konto dieser Art. Die Sitzung und ihre Anmeldung bleiben dieselben.
- Die Middleware läuft nach allauth und vor „für jemanden handeln“ und dem RLS-Kontext.

**Was bei der Anmeldung bleibt:**
- **Anmeldungsseiten:** Die allauth-Seiten unter `/accounts/` (Passwort, zweiter Faktor, E-Mail-Adresse, Sitzungen, Bestätigung, Abmelden) und das Sicherheitsprotokoll sehen immer die Anmeldung.
- **Zweiter Faktor:** Die Pflicht dazu wird an der Anmeldung geprüft.
- **Erneute Bestätigung:** Seiten, die eine frische Bestätigung verlangen, prüfen sie an der Anmeldung (`core.reauth`). Eine Bestätigung gilt für beide Rollen der Sitzung.

**Mails:**
- Mails an ein Profil gehen an die Adresse der Anmeldung (`User.mail_to`): Erinnerungen, Export, Freigaben.
- Wo sonst die Adresse als Name dient, steht auch die Adresse der Anmeldung.

**Wie eine zweite Rolle entsteht:**
- **Einladung als pflegende Angehörige:** Eine Person teilt mit „Pflegende Angehörige“, und unter der Adresse meldet sich schon ein Personen- oder Fachkonto an. Dann bekommt diese Anmeldung das Angehörigenprofil. Die Mail sagt, dass es eine zweite Rolle ist und wo man wechselt.
- **Eigener Bereich für Angehörige:**
  - Lädt die Verwaltung eine Adresse ein, die sich als Angehörigenkonto anmeldet, entsteht ein Personenprofil; die Mail sagt Bescheid.
  - Dasselbe geschieht, wenn ein angemeldetes Angehörigenkonto einen Einladungslink für Personen öffnet.
  - In der Beta gibt es also auch für die zweite Rolle nur Einladungen.

**Freigaben:**
- `claim_shares` nimmt für ein Profil die bestätigten Adressen seiner Anmeldung.
- Beim Anmelden nehmen beide Rollen ihre Freigaben an, jede nach ihrer Art (ADR-0153). Die Personenrolle nimmt nie eine an.

**Löschen:**
- In einer Profilrolle löscht „Konto löschen“ nur diese Rolle mit ihren Daten. Die Anmeldung bleibt.
- Wer die Anmeldung löscht, löscht ihre Profile mit. `accounts.signals.delete_subject` löscht sie zuerst, jedes mit seinen Daten.
- Das Feld `login` ist deshalb `DO_NOTHING`, denn Django erlaubt neben Fremdschlüsseln mit Datenbank-Löschregel auf `User` keine Python-Kaskade.

## Alternativen

- **Ein Konto, zwei Modi:** Ein Schalter am selben Konto. Eigene Daten und die Sicht auf die gepflegte Person hingen am selben Pseudonym. Jede Prüfung der Kontoart müsste den Modus beachten. Das sind viele Stellen und ein höheres Risiko, dass sich die Sichten mischen.
- **Zweite E-Mail-Adresse** (Stand ADR-0153): ohne Umbau, aber an Bens Ziel vorbei.
- **Echter Neu-Login beim Wechsel** (`django.contrib.auth.login` auf das Profil): Er hätte die Sitzung geleert, darunter die Nachweise von Passwort und zweitem Faktor. Dazu hätte allauth für das Profil ohne Passwort keine Bestätigung gekannt.

## Begründung

**Getrennte Pseudonyme:** Sie trennen die Rollen genauso streng wie zwei Konten. Row-Level Security, Kontoart und alle bestehenden Prüfungen bleiben unverändert.

**Was neu ist:** Neu ist nur, wem die Anmeldung gehört. Das ist eine kleine, gut prüfbare Stelle (Middleware, Bestätigung, zweiter Faktor, Mails).

## Konsequenzen

- **Verwaltung:**
  - Ein Profil erscheint in der Kontenliste mit der Adresse seiner Anmeldung und dem Zusatz „zweite Rolle“.
  - Passwort-Link, zweiter Faktor und Sitzungen eines Profils sind dort ohne Bedeutung. Sie gehören zur Anmeldung.
  - Sperren wirkt: Ein gesperrtes Profil lässt sich nicht mehr wählen.
- **Selbst-Registrierung:** Die Registrierung mit einer Adresse, die schon ein Angehörigenkonto hat, scheitert wie bisher an „Adresse vergeben“. Der Weg ist die Einladung, solange die Beta nur Einladungen kennt.
- **Tests:** `tests/test_profiles.py`.

## Regulatorik

- **DSGVO:**
  - Keine neuen Empfänger. Die Rollen bleiben getrennte Verantwortungsbereiche mit eigener Einwilligung zur Verarbeitung von Gesundheitsdaten (die Personenrolle fragt sie selbst ab).
  - Das Löschen ist je Rolle möglich (Art. 17).
- **MDR:** nicht berührt.
