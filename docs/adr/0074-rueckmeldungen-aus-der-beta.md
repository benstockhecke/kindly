# ADR-0074: Rückmeldungen aus der Beta mit Seitenabbild

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben: „Wir benötigen ein Bugtracking und Meldungssystem, welches es nicht technisch affinen Nutzern ermöglicht, Fehler und Verbesserungen zu melden … via Beta-Test-Banner auf der Seite einfach ein Kommentarfeld … ein Screenshot soll ohne Zutun des Nutzers mitgeliefert werden … nach dem KISS-Prinzip … sichtbarer Banner, aber er soll nicht behindern.“

## Entscheidung

### Für die Nutzer: eine Zeile, ein Feld

- **Banner:** Auf jeder Seite steht unter der Kopfzeile eine ruhige Zeile: „**Beta** · Klappt etwas nicht, oder fehlt dir etwas? [Sag es uns]“.
  - Sie ist nicht fixiert und scrollt mit weg. Sie verdeckt nichts und erscheint nur bei angemeldeten Personen und Fachpersonen, nicht bei Verwaltungskonten.
  - Abschalten geht mit `KINDLY_BETA=false`.
- **Fenster:** Der Knopf öffnet ein kleines Fenster mit einem Textfeld („Ein paar Worte reichen“), einem Häkchen und „Senden“. Danach erscheint „Danke! Wir schauen es uns an.“ und das Fenster schließt sich.
- **Was automatisch mitgeht:** Seite (Pfad), Fenstergröße, Scrollposition, Browser, kindly-Version und einfache oder ausführliche Ansicht.

### Das Seitenabbild

- **Kein Pixelbild, sondern die Seite selbst:**
  - Beim Öffnen des Fensters kopiert `feedback.js` die Seite, so wie sie gerade aussieht (HTML samt geöffneter Bereiche, Häkchen und Auswahlen).
  - Entfernt werden Skripte, versteckte Felder (darunter das CSRF-Token), Passwortwerte und alles, was in Felder getippt wurde.
  - Die Kopie wird im Browser mit gzip gepackt.
  - Ein Pixelbild ohne Rückfrage des Browsers ginge nur mit einer zusätzlichen Bibliothek (html2canvas), die die Seite nachzeichnet und dabei Fehler macht. Die Seite selbst ist genauer, Text bleibt durchsuchbar, und es braucht keine neue Abhängigkeit.
- **In der Verwaltung** erscheint das Abbild in einem abgeschotteten Rahmen:
  - Breite wie auf dem Gerät der Person, an der Stelle, bis zu der sie gescrollt hatte.
  - Die Antwort trägt `Content-Security-Policy: sandbox; default-src 'none'; …`. Sie führt keine Skripte aus, schickt keine Formulare ab, lädt nichts von außerhalb und hat keinen Zugriff auf die Sitzung der Verwaltung.
  - Nur die Detailseite einer Rückmeldung darf einen Rahmen von kindly selbst einbetten (`frame-src 'self'`). Sonst bleibt alles bei `frame-ancestors 'none'`.
  - Grenze: Erst später gezeichnete Diagramme und Symbole können fehlen.

### Datenschutz: ein Häkchen beim ersten Mal, danach automatisch

- **Das Problem:** Das Abbild zeigt, was die Person sieht, also auch ihre Gesundheitswerte. Bisher galt, dass die Verwaltung keine Gesundheitsdaten sieht. Für Gesundheitsdaten braucht es eine ausdrückliche Einwilligung (Art. 9 Abs. 2 lit. a DSGVO). Ein vorausgefülltes Häkchen zählt nicht als Einwilligung (EuGH, Planet49).
- **Deshalb:**
  - Beim ersten Mal ist „Ein Abbild dieser Seite mitschicken“ nicht angehakt.
  - Daneben steht: „Es zeigt, was du gerade siehst, auch deine Werte. Nur das kindly-Team sieht es; nach 90 Tagen wird es gelöscht. Deine Wahl wird gemerkt.“
  - Wer es einmal anhakt, hat es danach bei jeder Meldung automatisch an. Die Wahl liegt im Browser. Abwählen geht jederzeit.
  - Damit ist Bens „ohne Zutun“ ab der zweiten Meldung erfüllt, und die Einwilligung ist eine echte.
- **Lesen:** Nur mit dem neuen Recht „Rückmeldungen aus der Beta lesen (ihre Seitenabbilder können Gesundheitswerte zeigen)“. Das Abbild ist eingeklappt und trägt denselben Hinweis.
- **Löschen:**
  - Die Housekeeping löscht Abbilder nach 90 Tagen. Der Text bleibt.
  - Mit dem Konto verschwinden auch seine Rückmeldungen (Fremdschlüssel mit `DB_CASCADE`).

### Für das Team

- **Liste unter „Rückmeldungen“** in der Verwaltung, mit der Zahl neuer Meldungen im Menü.
- **Filter:** offen, neu, geplant, fertig, nicht geplant, alle.
- **Je Meldung:**
  - Status;
  - Art (Fehler oder Wunsch);
  - interne Notiz;
  - Antwort per Mail an die Person (mailto).
- Gespeichert wird in der Kontodatenbank, weil die Meldung zu einem Konto gehört.
- **Schutz vor Missbrauch:** höchstens 30 Meldungen pro Person und Tag; Abbild höchstens 3 MB gepackt bzw. 15 MB entpackt, mit Prüfung gegen gzip-Bomben.

### Übernahme als Forgejo-Issue (Nachtrag, Ben: „erledige das“)

- **Knopf:** Auf der Detailseite einer Rückmeldung öffnet „Als Issue übernehmen“ im Browser der Verwaltung ein neues Issue im Issue-Tracker des Betreibers (`KINDLY_ISSUE_URL`; leer: kein Knopf).
- **Vorausgefüllt:**
  - Titel = erste Zeile der Nachricht;
  - Text = Nachricht, „kindly-Rückmeldung #n“, Seite, Fenster, Browser, Version, Art.
  - **Nie** dabei sind Absender und Seitenabbild.
- **Mensch dazwischen:** Vor dem Speichern bereinigt die Verwaltung den Text: keine Gesundheitswerte, Namen oder sonstigen Hinweise auf eine Person. Alles im Repository kann in die Entwicklung gelangen, also auch zu Claude.
- **Rückweg:** Die Issue-Nummer wird in der Rückmeldung eingetragen. Die Liste zeigt „#n“, die Detailseite verlinkt das Issue.
- **Keine Verbindung von kindly zu Forgejo:** Das Issue legt der Browser an. Die Produktion braucht dafür weder Token noch Firewall-Regel.
- **Verworfen:** Automatisch weiterleiten. Freitext von Beta-Nutzern enthält leicht Gesundheitsdaten, und die gehören nicht ins Repository.

## Alternativen

- **Externes Werkzeug (Forgejo-Issues, Sentry, ein Feedback-Dienst):** Nicht technikaffine Nutzer bräuchten dort ein Konto. Gesundheitsdaten im Abbild gingen an Dritte, und das Web-Programm hat ohnehin keinen Internetzugang. Verworfen.
- **Echter Bildschirmfoto-Dialog des Browsers (`getDisplayMedia`):** Der Browser fragt jedes Mal und lässt den ganzen Bildschirm wählen. Das ist das Gegenteil von „ohne Zutun“.
- **Werte im Abbild schwärzen:** Gerade bei „Der Wert stimmt nicht“ wäre das Abbild dann nutzlos. Texte wie Medikamente bleiben ohnehin lesbar. Stattdessen gibt es Einwilligung, Zugriffsrecht und Löschfrist.

## Konsequenzen

- **Ausnahme vom Grundsatz:** Der Grundsatz „Die Verwaltung sieht keine Gesundheitsdaten“ hat jetzt eine eng begrenzte Ausnahme. Sie gilt nur mit Einwilligung, für 90 Tage und mit einem eigenen Recht. Sie muss in die Datenschutzerklärung und das Verarbeitungsverzeichnis.
- **Übertrag in die Entwicklung:** Rückmeldungen, die umgesetzt werden, überträgt Ben oder Claude von Hand, ohne Abbild, in den Arbeitsstand. Das Abbild verlässt die Produktion nicht. Claude sieht es nie.
- **Erste Meldung ohne Abbild:** Wer das Häkchen beim ersten Mal nicht setzt, schickt keines mit. Das ist gewollt.
