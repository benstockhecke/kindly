# ADR-0073: In der Beta nur mit Einladung, verwaltet in der Verwaltung

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben: „Müssen wir sicherstellen, dass Anmeldungen aktuell nur via Einladelink funktionieren. Diese sollen über den Admin Bereich von Kindly verwaltet werden können und sowohl via Mail als auch einfach via Link nutzbar sein.“

Ausgangslage:
- **Personen-Konten:** Die freie Registrierung war schon aus (`KINDLY_SIGNUP_OPEN`).
- **Persönliche Einladung:** Sie gab es per Mail. Konto anlegen, Link zum Passwort setzen, auf dem gehärteten Passwort-Reset von allauth aufgebaut (ADR-0003).
- **Fachpersonen:** Sie konnten sich frei registrieren (ADR-0033, `KINDLY_PROFESSIONAL_SIGNUP_OPEN` an). Das war eine Lücke für „nur mit Einladung“.
- **Anmeldeseite:** Sie bot „registriere dich zuerst“ an und führte dann auf „Registrierung geschlossen“.

## Entscheidung

### Zwei Wege, beide in der Verwaltung unter „Einladungen“

1. **Persönlich, für eine bekannte Adresse** (wie bisher, erweitert):
   - kindly legt das Konto ohne Passwort an.
   - Neu ist die Wahl der Zustellung: „kindly schickt sie per E-Mail“ oder „Zeig mir den Link, ich gebe ihn selbst weiter“.
   - Der Link wird einmal angezeigt und nirgends gespeichert. Auf der Kontoseite gibt es jederzeit einen frischen („Einladungslink anzeigen“).
   - Der Link gilt einen Tag und funktioniert einmal.
2. **Per Einladungslink, ohne Adresse** (neu, Modell `InviteLink`):
   - Felder: Name (nur für die Verwaltung), Kontoart (Person oder Fachperson), wie viele Personen (1–500), gültig für (1–90 Tage).
   - Wer den Link öffnet, landet auf der Registrierung, mit dem Hinweis „Du bist zur Beta eingeladen“. Er registriert sich mit der eigenen Adresse und bestätigt sie per Mail, wie bei allauth üblich.
   - Die Verwaltung sieht je Link: verwendet x von y, gültig bis, Status (aktiv, aufgebraucht, abgelaufen, zurückgezogen). Dazu kommen ein Kopierknopf und „Zurückziehen“.
   - Konten, die schon mit dem Link entstanden sind, bleiben beim Zurückziehen.
   - Welches Konto mit welchem Link entstand, steht in `InviteLinkUse`.

### Wie die Sperre funktioniert

- **Link öffnen** (`/invite/<token>/`) merkt den Link nur in der Sitzung und leitet zur passenden Registrierung.
- **`AccountAdapter.is_open_for_signup`** öffnet die Registrierung nur, wenn ein brauchbarer Link gemerkt ist und die Kontoart passt. Ein Link für Fachpersonen öffnet die persönliche Registrierung nicht und umgekehrt.
- **`AccountAdapter.save_user`** zählt die Nutzung unter einer Zeilensperre. Zwei gleichzeitige Registrierungen können einen Link für eine Person also nicht zweimal nutzen. Ist er inzwischen aufgebraucht oder zurückgezogen, gibt es kein Konto.
- **Ohne Link** gibt es keine Registrierung, auch nicht für Fachpersonen: `KINDLY_PROFESSIONAL_SIGNUP_OPEN` steht jetzt standardmäßig aus. Fachpersonen, die per Einladungslink kommen, werden trotzdem geprüft (ADR-0035), denn ihre Berufsangabe bleibt eine eigene Angabe.
- **Weiterhin erlaubt:** Wer Daten mit einer Fachperson teilt, lädt sie per Mail ein (ADR-0033). Das ist auch eine Einladung, an eine bestimmte Adresse.
- **Anmeldeseite:** Statt „registriere dich zuerst“ steht dort: „kindly ist in einer geschlossenen Beta: Ein Konto gibt es mit einer Einladung.“ Der Hinweis auf die Registrierung als Fachperson erscheint nur, wenn sie offen ist.

### Rechte

Alles unter dem vorhandenen Recht `accounts.invite_user`, mit erneuter Anmeldung wie bei den anderen Aktionen der Verwaltung. Anlegen und Zurückziehen stehen in der Änderungshistorie.

## Alternativen

- **django-invitations:** Das Paket steht unter GPL, das schied schon in ADR-0003 aus.
- **Einladungscode zum Abtippen statt Link:** Für nicht technikaffine Menschen ist ein Link einfacher. Ein Code ließe sich später ergänzen, er wäre derselbe Token.
- **Token nur als Prüfsumme speichern:** Das wäre sicherer gegen einen Datenbank-Diebstahl, dann aber nicht mehr kopierbar. Wer die Datenbank hat, hat ohnehin mehr als Einladungen. Deshalb bleibt der Token lesbar, nur für Verwaltungskonten mit diesem Recht.

## Konsequenzen

- **Ende der Beta:** Dann `KINDLY_SIGNUP_OPEN` bzw. `KINDLY_PROFESSIONAL_SIGNUP_OPEN` einschalten. Die Einladungslinks funktionieren weiter.
- **Sitzung nötig:** Ein Link wirkt nur im selben Browser, in dem er geöffnet wurde. Wechselt jemand das Gerät, öffnet er den Link dort einfach noch einmal.
