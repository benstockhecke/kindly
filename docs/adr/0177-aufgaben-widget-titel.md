# ADR-0177: Aufgaben-Widget mit Titeln aus gewählten Spaces

- Status: Angenommen
- Datum: 2026-12-13
- Anlass: Ben am 2026-12-13: „Weiterhin will ich ein Widget haben, welches mir die aktuellsten Aufgaben aus dem gewählten Space anzeigt.“ Auf die Wahl zwischen drei Varianten: „A“.
- Ändert: ADR-0091 (dort: Titel werden nie gespeichert).

## Entscheidung

1. **Widget „Aufgaben“** (`tasks`):
   - Einstellbar sind ein Space aus ClickUp oder ein Projekt aus Todoist und die Anzahl (3, 6, 10 oder 15).
   - Es zeigt die offenen Aufgaben dort: zuerst das Fällige, dann die neuesten. Überfälliges ist markiert, jede Aufgabe ist ein Link zur Aufgabe beim Dienst. Unteraufgaben bleiben weg.
2. **Titel nur von dort** (Variante A):
   - kindly behält den Titel einer offenen Aufgabe nur, wenn ihr Space oder Projekt in einem Aufgaben-Widget gewählt ist. Welche das sind, steht an der Verbindung (`options["title_places"]`) und wird bei jedem Speichern der Startseite neu bestimmt. Die Aufgaben werden dann sofort neu abgerufen.
   - Wird das Widget entfernt oder ein anderer Space gewählt, fallen die Titel beim nächsten Abruf weg.
   - Der Titel liegt verschlüsselt mit dem Schlüssel für Notizen in den Rohdaten (`sources.tasks.title_box`), gebunden an Person, Dienst und Aufgabe. Offene Aufgaben ohne gewählten Space bleiben wie bisher ohne Titel.
3. **Stabile Verschlüsselung** (`core.notes.encrypt_stable`):
   - Die Nonce wird aus Schlüssel, Bindung und Text abgeleitet (synthetische IV wie bei SIV). Ein unveränderter Titel ergibt bei jedem Abruf denselben Geheimtext, die Aufgabe gilt also nicht als geändert.
   - Preisgegeben wird nur, ob zwei Geheimtexte derselben Aufgabe denselben Text haben.
4. **Der Assistent liest die Titel nicht.** Er bekommt wie bisher nur Zahlen und die Aufgaben, die kindly selbst angelegt hat (ADR-0091).

## Alternativen

- **B:** Der Assistent hätte die Titel lesen dürfen. Er läse aber auch, was andere in geteilte Listen schreiben (Prompt-Injection, Daten Dritter). Nicht gewählt.
- **C:** nur Zahlen je Space, ohne Titel. Nicht gewählt.
- **Titel bei jedem Anzeigen live beim Dienst holen:** Die Web-Anwendung darf nicht ins Internet (ADR-0094). Verworfen.

## Regulatorik

- Kein Medizinprodukt (grün). Neu gespeichert werden Titel von Aufgaben, oft über Arbeit oder andere Menschen. Sie sind verschlüsselt, nur aus gewählten Bereichen, und gehen an niemanden weiter, auch nicht an den Anbieter des Assistenten.
