# Gemeinsame Bausteine (`ui`)

Bausteine, die mehrere Funktionen brauchen. Sie kennen keine Funktion und keine API (Regel als Test: `tests/rules.test.ts`).

- `Chart.tsx`, `Drawn.tsx`, `charts.ts`: Diagramme der Auswertungen, gezeichnet von der Diagramm-Bibliothek der Seite (`static/js/chartkit.js`, `boardcharts.js`). `Chart` passt ein Diagramm in einen Kasten fester Größe ein (Widget, Ergebnis), `Drawn` lässt die Funktion sagen, was gezeichnet wird (Trends, Erkunden, Arbeitsfläche). Die Hülle lädt die Bibliothek nur für Seiten mit Diagrammen (`spa.shell(charts=True)`).
- `Html.tsx`: ein Stück Text, das der Server mit seinen Vorlagen geschrieben und escaped hat (nie etwas, das ein Mensch getippt hat).
- `Modal.tsx`: ein Dialog über der Seite (`<dialog>`, Esc schließt), nur gerendert, solange er offen ist.
- `ServerForm.tsx`: ein Formular, dessen Felder der Server beschreibt (`core/formdesc.py`): `Field` zeigt ein Feld, die Seite ordnet an und schickt die Werte zurück; geprüft wird nur auf dem Server.
- `Said.tsx`: was der Server nach einer Änderung sagt (`core/said.py`).
- `useMedia.ts`: ob eine Media-Query gilt.
- `useWidth.ts`: Breite eines Elements, für Zeichnungen in SVG.
- `FixBox.tsx`: „Korrigieren“ unter einem verknüpften Eintrag (zusammenzählen, herausnehmen); die Worte reicht die Funktion herein.
- `Tiles.tsx`: große Kacheln, die weiterführen (Symbol, Titel, eine Zeile).
- `Slider.tsx`: ein Regler des Tagebuchs (0–100, „noch nichts gewählt“ bis er berührt wird); für das Check-in der Startseite und das Tagebuch.
- `Breath.tsx`: der Atemkreis (startet nie von selbst, jederzeit anzuhalten); für die Atemübung und die Übungen gegen Stress.
- `Example.tsx`: so sieht eine Seite mit Werten aus (erfundene Zahlen, deutlich markiert); für leere Seiten von „Meine Werte“ und den Themen.
- `Icon.tsx`: ein Symbol aus dem Sprite der Seite (`boot().icons`), rein schmückend.

Ein Baustein kommt erst hierher, wenn ihn eine zweite Funktion braucht. Farben und Abstände kommen bis Stufe 2 (ADR-0162) aus `kindly.css`.
