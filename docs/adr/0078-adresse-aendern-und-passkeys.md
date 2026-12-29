# ADR-0078: E-Mail-Adresse ändern mit zweitem Faktor, Passkeys zum Anmelden

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

1. **E-Mail-Adresse:** Ben bekam „Sie können keine E-Mail-Adresse zu einem Konto hinzufügen, das durch die Zwei-Faktor-Authentifizierung geschützt ist.“ Er will die Adresse ändern können, aber nur nach einer zusätzlichen Abfrage des zweiten Faktors.
   - allauth sperrt das grundsätzlich. Eine unbestätigte Adresse neben einem zweiten Faktor könnte sonst ein Weg ins Konto sein.
2. **Passkeys:** Ben: „lass uns auch Passkeys als Anmeldungsmethode zulassen“.

## Entscheidung

### Adresse ändern

- **Eine Adresse pro Konto** (`ACCOUNT_CHANGE_EMAIL`). Eine neue ersetzt die alte erst, wenn sie per Mail bestätigt ist. Bis dahin bleibt die alte gültig.
- **Mit zweitem Faktor** führt die Seite „E-Mail-Adressen“ zuerst zur Abfrage des zweiten Faktors (allauths Seite „Mit dem zweiten Faktor bestätigen“). Das gilt, wenn er länger her ist als das Fenster für erneute Anmeldung (5 Minuten, `accounts/fresh_mfa.py`). Dazu kommt wie bisher das Passwort, denn allauth verlangt für Änderungen am Konto eine frische Anmeldung.
- **Ohne zweiten Faktor** bleibt es bei der erneuten Anmeldung mit Passwort.
- **allauths Sperre** ist dafür ausgeschaltet (`MFA_ALLOW_UNVERIFIED_EMAIL`). Den Schutz übernimmt die frische Abfrage des Faktors, die Bestätigung der neuen Adresse per Mail und das Sicherheitsprotokoll („E-Mail geändert“).

### Passkeys

- **Schon da, wo kindly eine Domain hat:** In der Produktion (`KINDLY_WEBAUTHN=true`, kindly.example.org) sind Passkeys an:
  - Die Anmeldeseite bietet „Mit einem Passkey anmelden“.
  - Unter „Zwei-Faktor-Authentifizierung“ heißt der Bereich jetzt „Passkeys und Sicherheitsschlüssel“ statt nur „Sicherheitsschlüssel“.
- **Beim Hinzufügen** ist „Auch zum Anmelden ohne Passwort verwenden (Passkey)“ schon angehakt, mit einer Erklärung ohne Fachwörter. Ohne Häkchen dient der Schlüssel nur als zweiter Faktor nach dem Passwort.
- **Ein Passkey zählt als zweiter Faktor.** Verwaltungskonten können ihn statt einer Authenticator-App nutzen.
- **Nur mit Domain:** In Entwicklung und Staging bleiben Passkeys aus. WebAuthn braucht eine Domain, beide laufen auf einer IP-Adresse.
- **Technik:** allauth legt die Adressen der Passkey-Seiten beim Start einmal fest. Der Test lädt sie deshalb mit eingeschalteten Passkeys neu.

## Alternativen

- **Bestätigung der neuen Adresse per Code** (`ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED`): Damit hebt allauth die Sperre auch auf. Es würde aber auch die Bestätigung bei der Registrierung auf einen Code umstellen, der nur im selben Browser funktioniert. Für nicht technikaffine Menschen ist der Link verständlicher.
- **Registrierung nur mit Passkey, ohne Passwort** (`MFA_PASSKEY_SIGNUP_ENABLED`): Nicht verlangt. Später möglich.

## Konsequenzen

- **Nicht mit echtem Gerät getestet:** Den Ablauf mit einem echten Passkey kann nur Ben in der Produktion prüfen, mit Face ID, Touch ID oder 1Password. Ohne Domain gibt es keine Testumgebung dafür.
- **Nebenbei behoben:** ein seltener Testfehler. Ein Einmalcode, der in den letzten Sekunden seiner 30 Sekunden entstand, galt beim Prüfen schon nicht mehr.
