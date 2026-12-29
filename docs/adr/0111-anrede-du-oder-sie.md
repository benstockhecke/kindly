# ADR-0111: Anrede wählbar, du oder Sie

- Status: Angenommen
- Datum: 2026-12-08
- Auftrag: [auftrag-designreview-2026-12-08.md](../auftrag-designreview-2026-12-08.md), Entscheidung 5.2 (DR-29)

## Kontext

kindly duzt alle, auch Ärztinnen und Ärzte. Im Gesundheitswesen ist im beruflichen Kontakt das Sie üblich. Ben hat entschieden, dass jedes Konto seine Anrede selbst wählt. Fachkonten werden bei der Einrichtung gefragt, Personen haben „du“ als Vorgabe.

## Entscheidung

- **Feld:**
  - `User.address` hat die Werte `du` und `sie`. Es wird mit `db_default="du"` angelegt, damit ein Rücksprung auf eine ältere Version nicht scheitert (DB-15).
  - `User.address_asked` merkt sich, ob das Konto schon gewählt hat.
  - Einstellbar unter „Profil und Einstellungen“.
- **Ein zweiter deutscher Katalog:**
  - `src/locale/de_Formal` (Sprachcode `de-formal`) ist eine vollständige Sie-Fassung aller Meldungen.
  - `accounts.middleware.UserLanguageMiddleware` aktiviert ihn je Anfrage über `core.address.language_for`. Jede Meldung behält eine Quelle im Code; kein `pgettext` an jeder Stelle.
  - `<html lang>` bleibt `de`.
- **Fachkonten:**
  - Die Registrierung fragt Pflicht und ohne Vorauswahl: „Wie möchtest du angesprochen werden? · Wie möchten Sie angesprochen werden?“
  - Bestehende Fachkonten fragt `AskAddressMiddleware` einmal beim nächsten Besuch.
- **E-Mails:**
  - `AccountAdapter.send_mail` und die Erinnerungen schreiben in der Sprache und Anrede des Kontos, an das sie gehen.
  - Ein eingeladenes Konto, das noch nicht gewählt hat, wird nach Rolle angesprochen: Fachkonten, Ärztin, Arzt, Therapie, Praxis und Labor mit Sie, alle anderen mit du.
- **Texte über andere Personen** folgen der Anrede der lesenden Person: Es ist der Katalog dieser Person.
- **Assistent:** Er bekommt „German, address them formally with Sie“ und antwortet entsprechend.
- **Herstellung:**
  - Den Katalog haben sechs Agenten parallel erstellt, jeder Eintrag geprüft (884 von 4.078 geändert).
  - Geprüft wurde maschinell: Platzhalter, HTML, Zeilenumbrüche, kein „du“.
  - Ich habe Stichproben gelesen.
- **Pflege:**
  - `src/core/formal_catalogue.py` baut den Sie-Katalog aus dem deutschen. Vorhandene Sie-Texte bleiben. Neue Texte ohne Anrede werden übernommen. Neue Texte mit Anrede (du, dein, Imperativ am Satzanfang) bleiben leer und werden gelistet.
  - Mit `--apply datei.json` trägt man sie ein.
  - `tests/test_address.py` schlägt fehl, solange eine Meldung fehlt oder ein Sie-Text „du“ enthält.

## Alternativen

- **`pgettext` mit Kontext „formal“ an jeder Stelle:** Jede der etwa 1.000 betroffenen Stellen im Code hätte zwei Aufrufe gebraucht, und es gäbe zwei Quellen je Text.
- **Neutrale Formulierungen überall** (Infinitiv, „Bitte … eingeben“): Das klingt amtlich und verliert den ruhigen, persönlichen Ton, den Ben für Personen will.
- **Nur Fachkonten siezen:** Das war die ursprüngliche Empfehlung des Reviews. Ben wollte die Wahl für alle.

## Konsequenzen

- Jede neue Meldung mit Anrede braucht eine Sie-Fassung. Der Test erzwingt das.
- Meldungen von Django und allauth, die nicht in unserem Katalog stehen, kommen in deren deutscher Fassung. Die verwendet teils „du“ (allauth), teils „Sie“ (Django). Die sichtbaren Mails und Seiten von allauth haben eigene Vorlagen.
- Englisch hat nur eine Form; dort ändert die Einstellung nichts.

## Regulatorik

- Keine Änderung am Zweck. Keine neuen Empfänger von Daten.
- Die Anrede ist ein Profilmerkmal ohne Gesundheitsbezug. Sie kommt in den Export (Feld des Kontos).
