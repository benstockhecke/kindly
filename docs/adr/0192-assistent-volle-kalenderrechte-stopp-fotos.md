# ADR-0192: Volle Kalenderrechte des Assistenten, Stopp und Fotos im Chat

- Status: Angenommen
- Datum: 2026-12-17

## Kontext

Ben: „Ich möchte die Möglichkeit als Nutzer haben, dem Assistenten das Recht zu geben, Termine selbständig zu ändern, erstellen oder zu löschen, also volle Rechte geben. Er soll wissen, dass er alle möglichen Termine eintragen kann, allerdings nur sofern wirklich sinnvoll. Weiterhin soll er immer Termine eine Woche im Vorfeld eintragen, bzw. anpassen, falls sich etwas geändert hat. Das kann morgens bei der Analyse stattfinden. Ich möchte weiterhin die Möglichkeit haben den Assistent zu stoppen, sowie kamerabilder hochzuladen (entweder direkt per Kamera, aber auch aus der Galerie). Entscheide alle Fragen selber und setze um.“

Bisher konnte der Assistent nur vorschlagen. Jeder Eintrag und jedes Entfernen brauchte einen Knopfdruck. Einträge ändern konnte er gar nicht.

## Entscheidung

### Kalender

- **Schalter „Selbständig handeln, ohne Rückfrage“:** Er steht in den Assistent-Einstellungen beim Kalender und wird gespeichert als `AssistantSettings.calendars["auto"]`.
  - Er gilt nur, wo „Schreiben“ angehakt ist.
  - Ist er an, wirken `propose_appointment`, `change_entry` und `propose_removal` sofort.
  - Ist er aus, erscheint wie bisher ein Knopf.
- **Neues Werkzeug `change_entry`:** Es ändert kindlys eigene Einträge: Tag, Zeit, Titel, Details, Wege.
  - Ohne Schalter: Es kommt ein Knopf „Im Kalender ändern“.
- **Gemeinsamer Ablauf `assistant/actions.py`:** Knopf und selbständige Aktion laufen über dieselben Schritte.
  - Jeder Schritt prüft erneut Rechte, Tag und freie Zeit.
  - Höchstens 15 Änderungen je Antwort.
- **Grenzen:**
  - Termine in den eigenen Kalendern der Person kann er nur entfernen, nie ändern.
  - Nichts in der Vergangenheit.
- **Sichtbarkeit:** Was er getan hat, steht als Liste unter seiner Antwort. In der nächsten Runde weiß er es auch.
  - Bei Runden ohne Zuschauer (Morgenanalyse, Widget-Prüfung) schreibt kindly eine Nachricht „Ich habe deinen Kalender angepasst: …“ in den Chat.
- **Anweisung an den Assistenten:** „Jede Art von Eintrag ist erlaubt, aber nur, was wirklich sinnvoll ist, nie, weil er es kann.“ Das steht so in Prompt und Werkzeugtext.
- **Morgenanalyse:** Mit Schalter plant sie die nächsten 7 Tage.
  - Sie trägt ein, was fehlt.
  - Sie passt an, was nicht mehr passt, etwa nach einem verschobenen Termin, bei Krankheit oder nach einer schlechten Nacht.
  - Sie entfernt, was keinen Sinn mehr hat.
  - Wenn die Woche schon passt, tut sie nichts.
- **Datenbankrechte:** Der Assistent-Prozess (`kindly_worker`) bekommt `INSERT` und `DELETE` auf `planner_entry`. Die Zeilensicherheit (`subject_isolation`) begrenzt das auf die Person, in deren Kontext er läuft.

### Stopp

- Während eine Antwort entsteht, wird der Senden-Knopf zum Stopp-Knopf, im Chatfenster und im Chat-Widget.
- **Antwort wartet noch:** Sie wird gar nicht geschrieben.
- **Antwort läuft schon:** kindly setzt eine Markierung (`error = "stop"`). Der Assistent-Prozess sieht spätestens nach einer Sekunde nach, beim nächsten Text oder vor dem nächsten Werkzeug, und hört dann auf.
- Was bis dahin geschrieben und getan wurde, bleibt und ist als „Gestoppt.“ markiert.

### Fotos

- Im Chatfenster gibt es zwei Knöpfe:
  - Kamera (`capture="environment"`);
  - Galerie (mehrere Bilder).
- **Grenzen:** höchstens 3 Bilder je Nachricht, Text ist dabei freiwillig.
- **Verkleinern:** Die Seite verkleinert die Bilder auf höchstens 1568 Pixel. Das ist das, was die Modelle ohnehin nutzen.
- **Prüfen auf dem Server:** Der Server öffnet jedes Bild mit Pillow und schreibt es neu als JPEG.
  - Was kein Bild ist, wird abgelehnt.
  - Ort, Gerät und andere EXIF-Daten fallen weg.
- **Speichern:** Die Bilder liegen verschlüsselt in der Nachricht der Person. Nach 90 Tagen verschwinden sie mit dem Chat. Angezeigt werden sie nur der Person selbst, über `assistant:picture`.
- **An das Modell:** Es sieht die Bilder der letzten 6 Nachrichten. Ältere erscheinen nur als Hinweis „Foto, nicht mehr gezeigt“. Unterstützt sind Anthropic und OpenAI.

## Alternativen

- **Volle Rechte auch zum Ändern fremder Termine:**
  - Verworfen. Ein verschobener Arzttermin in Outlook wäre ohne Absprache mit der Praxis gefährlich.
  - Entfernen ist dagegen schon heute erlaubt, bestätigt oder mit Schalter.
- **Ein eigener Schalter je Kalender:** Verworfen, weil zu fein. Die Schreibrechte je Kalender bestehen schon. Der Schalter sagt nur „ohne Rückfrage“.
- **Stopp über Abbruch der Verbindung:** Geht nicht. Die Antwort entsteht im Assistent-Prozess, nicht im Browser.
- **Fotos als Dokument (Befunde):** Bleibt ein eigener Weg. Fotos im Chat sind Gesprächsinhalt und keine abgelegten Befunde.

## Konsequenzen

- Mit dem Schalter kann der Assistent den Kalender ohne Rückfrage füllen. Dagegen helfen nur:
  - die Anweisung „nur wenn sinnvoll“;
  - die Grenze von 15 Änderungen je Antwort;
  - dass jede Änderung sichtbar gemeldet wird.
- Fotos gehen an den KI-Anbieter der Person, wie der Text. Die Einwilligung zum Assistenten deckt das ab.
- Jedes Foto kostet beim Anbieter Rechenleistung, etwa 1.500 Tokens.

## Regulatorik

- **Zweckbestimmung:** Organisation des Alltags und Gespräch, keine Diagnose. Fotos werden nicht ausgewertet; was der Assistent dazu sagt, ist Gespräch. Passt zu `docs/zweckbestimmung.md`.
- **MDR:** Einschätzung grün. Private Nutzung.
- **Neue Empfänger:** keine. Die Fotos gehen an denselben KI-Anbieter wie der Chat.
