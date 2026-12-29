# Auswertungen (`features/analysis`)

Die Seiten unter `/analysis/` (ADR-0017, ADR-0020, ADR-0021, ADR-0023, ADR-0026): Übersicht „Analysen“, alle Empfehlungen, Energie und Gewicht, eine Analyse mit eigener Auswahl, das Ergebnis einer Analyse (ein Rahmen); dazu je ein eigener Rahmen: Trends, Erkunden, ein Tab der Arbeitsfläche.

- `api.ts`: `/api/v1/analysis` (Server: `src/analysis/api.py`; Logik: `src/analysis/views.py`, gerechnet wird in `src/analysis/boards.py`).
- `Frame.tsx`: was die Seiten teilen: `Html` (Text des Servers), `Tabs`, `Back`, `useInFrame` (Links zwischen den Seiten ohne Neuladen), `open` (geht dorthin, wo der Server sagt).
- `OverviewPage.tsx`, `Pages.tsx`, `SuggestionCard.tsx`: Übersicht und die kleineren Seiten.
- `TrendsPage.tsx`: Trends; der Satz je Karte entsteht aus den Zahlen des gezeichneten Diagramms.
- `boards.ts`: die Formen der Arbeitsfläche (Einstellungen eines Tabs, was die Diagramme zeigen).
- `BoardPage.tsx`, `ChartEditor.tsx`, `PeriodEditor.tsx`: ein Tab der Arbeitsfläche; jede Änderung wird sofort gespeichert.
- `explore.ts` (ohne Bildschirm: Startzustand, Zeitfenster, Anfrage an den Server), `ExplorePage.tsx`, `ExploreWindow.tsx`, `ExploreSettings.tsx`: Erkunden.

## Regeln

- **Was eine Auswertung sagt, formuliert der Server** (ADR-0162, Nachtrag 6): Sätze zu Zusammenhängen, Mustern, Trends und Ergebnissen kommen als fertiges HTML aus den Vorlagen unter `src/analysis/templates/analysis/_*.html` und werden mit `Html` gezeigt. Nie hier nachformulieren: Es sind Hypothesen mit festem Vorbehalt („zeigt nicht, dass das eine das andere verursacht“).
- **Nie etwas mit `Html` zeigen, das ein Mensch getippt hat.** Nur Felder, die der Vertrag als HTML der Vorlagen ausweist.
- **Diagramme zeichnet die Diagramm-Bibliothek der Seite** (`ui/Chart.tsx`) in einen Kasten fester Höhe (`page-chart`).
- **Ein Ergebnis in Arbeit** fragt alle fünf Sekunden nach (`runQuery`), bis es fertig ist.
- Ein neuer Tab der Arbeitsfläche ist ein anderer Rahmen: Die Seite wird geladen (`open`).
- **Gerechnet wird nur auf dem Server.** Mittelwerte, Abweichungen, Filter, Trendgeraden, Tabellen kommen aus `analysis/boards.py`; die App sammelt Einstellungen (`Settings`) und lässt zeichnen (`ui/Drawn.tsx`). Die Einstellungen prüft der Server (`boards.clean`); was er zurückgibt, gilt.
- **Nie zwei y-Achsen.** Mehrere Werte bekommen eigene Felder oder eine gemeinsame Skala. Farben: bei mehreren Zeiträumen je Zeitraum, sonst je Wert; feste Plätze 1–4, nie nach Rang.
- **Erkunden speichert nichts auf dem Server**, bis die Ansicht als Tab behalten wird. Was angehakt ist und wie man schaut, merkt sich der Browser (`app/storage.ts`), nie ein Wert.
- Das Zeitfenster ist nie kürzer als eine Woche und bleibt in den Daten der Person (`explore.ts: clampWindow`).

## Prüfen

```
cd frontend && npx vitest run src/features/analysis
```
