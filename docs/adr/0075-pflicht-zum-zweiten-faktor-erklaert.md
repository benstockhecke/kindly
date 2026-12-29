# ADR-0075: Fehlt ein vorgeschriebener zweiter Faktor, sagt die Seite warum

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben meldete aus der Produktion, die Links in der Verwaltung schienen „ohne Funktion“.

Ursache:
- **Pflicht zum zweiten Faktor:** Verwaltungskonten müssen einen zweiten Faktor haben. Das gilt für alle Konten, sobald in den Sicherheitseinstellungen „MFA für alle“ an ist (ADR-0012, `RequireMFAMiddleware`).
- **Stille Umleitung:** Fehlt der Faktor, führt jede Seite zurück zu „Zwei-Faktor-Authentifizierung“.
- **Menü ohne Wirkung:** Die Seite zeigte trotzdem das volle Menü der Verwaltung bzw. die Einstellungsleiste. Jeder Klick landete wieder auf derselben Seite, ohne Erklärung.

Nachgestellt auf Staging mit einem synthetischen Verwaltungskonto. Mit zweitem Faktor funktionieren alle Links, ohne führt jeder zurück.

Der Fehler ist allgemeiner Art: Mit „MFA für alle“, das vor dem echten Betrieb eingeschaltet werden soll, hätte jede Nutzerin dasselbe erlebt.

## Entscheidung

- **Zustand wird markiert:** Die Middleware merkt sich den Zustand „Faktor vorgeschrieben, fehlt“ (`request.kindly_mfa_pending`). Die Kontextvariable `mfa_pending` gibt ihn an die Vorlagen.
- **In diesem Zustand zeigt jede Seite:**
  - **eine Kopfzeile nur mit „Abmelden“**, ohne Menü, Einstellungsleiste und Beta-Zeile;
  - **einen Hinweis über dem Inhalt:** „Richte zuerst einen zweiten Faktor ein“. Darunter steht der Grund: Verwaltungskonto oder Vorgabe für alle. Dazu kommt, was zu tun ist: Authenticator-App oder Passkey wählen, danach ist alles wie gewohnt erreichbar.
- **Die Sperre selbst bleibt unverändert.**

## Nachtrag: Verwaltungskonto ohne Rechte (v0.2.6)

- **Befund:** Das erste Verwaltungskonto in der Produktion zeigte nur „Übersicht, Mein Konto, Abmelden“.
- **Ursache:** `invite_user --superuser` legte das Konto an, sein erster Versuch brach aber beim Mailversand ab (vor v0.2.2). Die Rechte wurden erst danach gesetzt, also nie. `--resend` setzte sie nicht nach.
- **Korrektur:**
  - Die Rechte entstehen jetzt in derselben Transaktion wie das Konto.
  - `invite_user <adresse> --grant --superuser` gibt einem bestehenden Konto die Rechte. Seit ADR-0142 nur einem Verwaltungskonto, seit ADR-0143 nur, solange sich kein Konto mit allen Rechten anmelden kann.
  - Die Übersicht sagt einem Verwaltungskonto ohne Rechte, warum das Menü so kurz ist und wie es Rechte bekommt.
- **Fußzeile der Übersicht:** Sie nennt jetzt die Ausnahme aus ADR-0074.

## Alternativen

- **Die Sperre lockern** (Verwaltung ohne zweiten Faktor lesen lassen): Das widerspräche ASVS und ADR-0012. Verworfen.
- **Nur eine Meldung bei jeder Umleitung:** Das Menü hätte weiter so ausgesehen, als funktioniere es. Verworfen.

## Konsequenzen

- **Allgemeine Regel:** Eine Umleitung, die man nicht erwartet, muss auf der Zielseite erklärt werden. Seiten fehlender Bausteine machen das schon (`?missing=`).
- **Andere stille Umleitungen** gibt es nur bei Adressen, die man von Hand eintippt:
  - ein Verwaltungskonto auf Seiten des Nutzerbereichs;
  - eine Fachperson auf persönlichen Seiten.
  Dort führt kein Link hin. Sie bleiben, wie sie sind.
