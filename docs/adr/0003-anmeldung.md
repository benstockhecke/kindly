# ADR-0003: Anmeldung und Konten

- Status: Angenommen (2026-11-30; Ben hat die Entscheidung an Claude delegiert: „Entscheidungen optimal treffen“)
- Datum: 2026-11-30

## Kontext

Die Anforderungen an die Anmeldung (siehe `docs/anforderungen-baustein-1.md`):

- **Konten und Login:**
  - Einladung durch einen Admin; Selbstregistrierung später zuschaltbar.
  - E-Mail und Passwort, E-Mail-Bestätigung, Passwort zurücksetzen.
- **MFA und Passkeys:**
  - TOTP mit Wiederherstellungscodes, für Admins Pflicht.
  - Passkeys einplanen.
- **Sitzungen:**
  - Sitzungen einsehen und beenden.
  - Erneut anmelden vor heiklen Aktionen.
- **Oberfläche und Prüfmaßstab:**
  - Eigenes Branding, übersetzbare Texte.
  - Prüfmaßstab OWASP ASVS Stufe 2.
- **Die Anmeldelogik wird nicht selbst gebaut**, nur die Oberfläche ist eigen.

Diese Entscheidung legt zugleich die Grundlage des Stacks fest: Welche Anmeldekomponente passt, hängt an Sprache und Framework.

## Optionen

### 1. Django + django-allauth, eingebettet (Empfehlung)

Anmeldung als Bibliothek in der eigenen Django-Anwendung.

- django-allauth (MIT) bringt mit:
  - Login, Registrierung (abschaltbar), E-Mail-Bestätigung, Passwort zurücksetzen.
  - MFA: TOTP, Wiederherstellungscodes, WebAuthn/Passkeys.
  - Erneute Anmeldung (*reauthentication*) vor heiklen Aktionen.
  - Liste der eigenen Sitzungen mit Abmelden (`usersessions`).
  - Eingebaute Rate Limits gegen Passwortraten.
- Django bringt mit: sichere Sitzungen, CSRF-Schutz, Passwort-Hashing (Argon2 möglich), Übersetzungen (i18n), Admin-Oberfläche.
- **Eigenes Branding:** Wir überschreiben allauths Templates mit eigenen.

### 2. Eigener Identity-Provider als separater Dienst

Beispiele: Keycloak (Apache-2.0), authentik, Ory Kratos (Apache-2.0); kindly meldet Nutzer per OpenID Connect an.

- Vorteile:
  - Sehr vollständige Funktionen.
  - Später auch Anmeldung für weitere Apps.
  - Die Anmeldung ist ein eigener Prozess, sauber getrennt.
- Nachteile:
  - Ein weiterer Dienst samt Datenbank, Updates und Härtung.
  - Branding heißt Theme-Bau in fremder Technik (Keycloak: FreeMarker/Java) oder eine eigene Oberfläche gegen deren API (Kratos), also JavaScript-nahe Arbeit.
  - Konten liegen in zwei Systemen. Kontolöschung und Export müssen beide umfassen.
  - Deutlich mehr Betriebsaufwand für wenige Nutzer.

### 3. Anderes Python-Framework (z. B. FastAPI) mit eigener Anmeldung

- Bräuchte für Sitzungen, Bestätigungs-E-Mails, MFA, Passkeys und Reauth mehrere Einzelbibliotheken. Zusammen wären sie ein Eigenbau.
- **Widerspricht der Anforderung** „nicht selbst bauen“.

## Empfehlung: Option 1, **ohne** Headless-Modus

Die Übergabe nannte allauth „im Headless-Modus“. Der Headless-Modus ist für Oberflächen gedacht, die in JavaScript (React o. ä.) oder als Mobile-App laufen und die Anmeldung über eine JSON-API ansprechen.

Wenn die Oberfläche aus **serverseitigen Django-Templates** besteht (Tendenz aus der Übergabe), erfüllt allauth **im normalen Modus mit eigenen Templates** dasselbe Ziel:

- Die Sicherheitslogik bleibt komplett bei allauth.
- Das Aussehen ist komplett eigen.
- Es gibt keine zweite Sprache und keinen Frontend-Build.

Der Headless-Modus lässt sich später **zusätzlich** einschalten, etwa für eine Mobile-App. Beide Modi können parallel laufen.

**Passkeys:** Die Anmeldeseite braucht ein kleines Stück JavaScript, das die Browser-Funktion WebAuthn aufruft. allauth liefert dieses Skript mit, wir müssen es nicht schreiben.

### Was allauth nicht fertig mitbringt (wir schreiben es, aber auf allauths Bausteinen)

1. **MFA-Pflicht für Admins:** Eine kleine Prüfung über allauths Erweiterungspunkt (*Adapter*) oder Middleware. Staff-Konten ohne aktive MFA kommen nach dem Login nur noch zur MFA-Einrichtung.
2. **Einladungen:** Der Admin legt ein Konto ohne Passwort an. Das System schickt einen Link „Passwort festlegen“ über allauths Passwort-Zurücksetzen-Ablauf.
   - Die bekannte Bibliothek django-invitations steht unter **GPL-3.0** und ist damit ausgeschlossen.
3. **Selbstregistrierung zuschaltbar:** eine Einstellung, die allauths `is_open_for_signup` steuert.
4. **Reauth vor „Quelle verbinden“, „Export“, „Löschen“:** allauths Decorator an unseren eigenen Views.

### Was man mit Option 1 aufgibt

- Die Anmeldung läuft im selben Prozess wie die Webanwendung. Sie ist nicht als eigener Dienst isoliert.
- Wer später viele Apps unter einer Anmeldung bündeln will (Single Sign-on), kann das mit allauths OpenID-Connect-Provider (`allauth.idp`, Extra `idp-oidc`) nachrüsten. Er ist jünger und weniger umfangreich als Keycloak. *(Korrigiert: Der Entwurf behauptete, allauth sei kein Identity-Provider.)*
- Feste Bindung an Django. Das ist ohnehin die Stack-Empfehlung.

## Neue Abhängigkeiten (Zustimmung nötig)

Lizenzen werden beim Installieren nochmals geprüft.

| Paket | Zweck | Lizenz |
|---|---|---|
| Django | Web-Framework, Sitzungen, i18n, Admin | BSD-3-Clause |
| django-allauth (mit `mfa`) | Anmeldung, MFA, Passkeys, Reauth, Sitzungsliste | MIT |
| fido2 (Yubico, von allauth für Passkeys genutzt) | WebAuthn | BSD / Apache-2.0 / MPL-2.0 (laut PyPI) |
| cryptography | Verschlüsselung der TOTP-Geheimnisse (Fernet), ohnehin von fido2 benötigt | Apache-2.0 OR BSD-3-Clause |
| qrcode (von allauth für den TOTP-QR-Code genutzt) | QR-Code für die Authenticator-App | BSD |
| argon2-cffi | Passwort-Hashing mit Argon2 (Empfehlung nach OWASP) | MIT |
| psycopg (v3) | PostgreSQL-Treiber | LGPL-3.0 (erlaubt) |
| gunicorn | Anwendungsserver im Container | MIT |
| pytest, pytest-django | Tests | MIT / BSD |

Dazu als Dienste in Docker Compose, nicht im Code eingebunden: PostgreSQL, Caddy (Apache-2.0) und Mailpit (MIT).

## Konsequenzen

- Der Stack ist damit faktisch **Python + Django + serverseitige Templates**. Die volle Abwägung Templates vs. React aus Schritt 3 wäre damit vorentschieden. Ein späterer React-Teil bleibt über den Headless-Modus möglich.
- Ein eigenes, separates ADR zum Gesamt-Stack ist sinnvoll; es kann knapp ausfallen, weil die Anmeldung der stärkste Treiber war.
- ASVS L2: Wir legen eine kurze Checkliste der relevanten Punkte (V2 Authentication, V3 Session Management) an und hinterlegen pro Punkt einen Test oder eine Begründung.
- Passkeys brauchen eine feste Domain mit HTTPS, keine IP-Adresse. Die Domain ist an die Passkeys gebunden und lässt sich später nicht ändern, ohne dass alle Passkeys neu registriert werden.

## Umsetzung (2026-11-30)

- Versionen: Django 6.1, django-allauth 65.23 (`mfa`), Python 3.13. Django 6.1 statt 5.2 LTS, weil es die eingebaute Content Security Policy und die neue Mail-Konfiguration `MAILERS` mitbringt. Im April 2027 steht der Wechsel auf die nächste LTS-Version 6.2 an.
- Eigenes Benutzermodell `accounts.User`: Anmeldung per E-Mail, kein Benutzername, Feld `language`.
- **TOTP-Geheimnisse und Wiederherstellungscodes werden verschlüsselt gespeichert** (Fernet, Schlüssel als Secret-Datei). allauth legt sie sonst im Klartext ab; ein Datenbankabzug hätte dann für den zweiten Faktor gereicht.
- MFA-Pflicht für Admins: `accounts.middleware.RequireStaffMFAMiddleware`. Nur TOTP oder Passkey zählt, Wiederherstellungscodes allein nicht. Der Django-Admin hat keinen eigenen Login mehr, er läuft über allauth.
- Einladungen: Verwaltungsbefehl `invite_user` und Admin-Seite „Nutzer einladen“. Der Link nutzt allauths Token zum Zurücksetzen des Passworts. Wer ihn erfolgreich nutzt, gilt als E-Mail-bestätigt.
- „Diesem Browser vertrauen“ (MFA überspringen) ist abgeschaltet.
- Sitzungen: 12 Stunden absolute Laufzeit, Cookies `__Host-`, Secure, HttpOnly, SameSite=Lax.
- Strenge CSP ohne `unsafe-inline`. allauths Seiten kommen ohne Inline-Skripte aus, das ist geprüft.
- Tests: `tests/test_auth.py`, `tests/test_security.py`.

## Nachtrag 2026-11-30: Passkeys vorerst aus

Ben hat entschieden, Passkeys für die Zeit der Entwicklung zurückzustellen, weil sie einen festen DNS-Namen brauchen.

- **Ausgeschaltet:** WebAuthn (Passkeys und Sicherheitsschlüssel) ist aus. Wieder einschalten lässt es sich mit `KINDLY_WEBAUTHN=true`, sobald kindly eine Domain hat.
- **MFA für Nutzer:** freiwillig. Jeder Nutzer aktiviert MFA selbst und wählt die Art. Vorerst gibt es nur die Authenticator-App (TOTP) mit Wiederherstellungscodes, später kommen Passkeys und Sicherheitsschlüssel dazu.
- **MFA für Admins:** bleibt Pflicht.
