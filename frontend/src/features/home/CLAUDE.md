# Startseite (`features/home`)

Die Startseite `/` (ADR-0024, ADR-0162). Konten, die andere begleiten (Fachkonten), bekommen unter derselben Adresse noch die Seite des Servers (`src/home/views.py`: `_pro_home`).

## Dateien

- `api.ts`: die Abfrage. Vertrag: `GET /api/v1/home/start` (Server: `src/home/api.py`).
- `StartPage.tsx`: Begrüßung, Hinweise, Raster der Widgets.
- `Grid.tsx`, `layout.ts`: Raster, beim Ansehen und Anpassen gleich (ADR-0167, WYSIWYG). Die Anordnung gibt Reihenfolge, Spalten, Breite und Zeilen; fließend (`layout.flowed`, request, 2026-12-18: jedes Widget hält den Abstand zum Widget darüber, wie angeordnet. Eine bewusst gelassene Lücke bleibt, Platz, den ein Inhalt nicht mehr braucht, schließt sich; angezeigt wird jedes Widget in ganzen Rasterzeilen (`layout.shownRows`): so viele, wie angeordnet, nie weniger, als der Inhalt braucht (gemessen), höchstens eine mehr; ein Diagramm so hoch wie angeordnet. Gleich viele Zeilen ergeben gleich hohe Widgets. Beim Anpassen zeigt `.home-cells` das Raster. Ziehen an der Leiste, Größe an der Ecke; Pfeile und Größe im ⚙-Dialog. Alle Regeln rein in `layout.ts`. Die Startseite der Fachkonten (`home.js`) behält ihr Raster; die Regeln gelten nur für `.home-grid--fitted`.
- `PhoneOrder.tsx`, `phoneMessages.ts`, `phone.css`: Reihenfolge auf dem Handy, getrennt vom großen Bildschirm (`PUT /api/v1/home/phone-order`, Feld `phone` je Widget, CSS `order`). Beim Anpassen auf dem Handy trägt jedes Widget ⚙ (Einstellungen, ohne Position und Größe) und ×, das einmal nachfragt (`Arrange.PhoneTools`, `useArranging.onPhone`; request, 2026-12-21. Auf dem Handy wird sonst nichts angeordnet.
- `useArranging.ts`, `Arrange.tsx`: „Seite anpassen“: Zustand, Speichern jeder Änderung (`PUT /api/v1/home/layout`), Hinzufügen (`POST /api/v1/home/widgets`), Leiste mit Pfeilen, Katalog.
- `ValueWidget.tsx`, `Spark.tsx`, `spark.ts`: Werte-Kachel mit kleiner Kurve (Geometrie rein in `spark.ts`).
- `MedsTodayWidget.tsx`, `medsMessages.ts`: Medikamente heute (request, 2026-12-15: geplante Einnahmen abhaken über `POST /api/v1/meds/{uid}/{action}`; „gilt als genommen“ bietet nur „Vergessen“.
- `TodayWidget.tsx`: Heute, mit Abhaken einer fälligen Erinnerung (`POST /api/v1/reminders/done`).
- `CheckinWidget.tsx`: ein Regler des Tagebuchs; nur ein bewegter Regler wird gesendet (`POST /api/v1/mind/moment`). Darunter auf Wunsch der Verlauf des Tages (`DayCourse.tsx`, Geometrie rein in `dayCourse.ts`, Texte `courseMessages.ts`; Einstellung `course`: none, table, chart; request, 2026-12-21. Die Werte (`today`) liefert der Server. Auf Wunsch ein Freitextfeld (`note`), gesendet mit dem Eintrag und verschlüsselt im Tagebuch.
- `QuickEntryWidget.tsx`: Schnelleintrag; Zahlen gehen wie getippt an den Server (`POST /api/v1/home/entry`).
- `SorenessWidget.tsx`: Muskelkarte mit Blättern durch die Tage (`GET`/`POST /api/v1/health/soreness`).
- `SettingsDialog.tsx`: Einstellungen eines Widgets (⚙) und die Pfeile für Touch-Geräte (`PUT /api/v1/home/widgets/{id}/settings`).
- `Notes.tsx`: Frühwarnzeichen (Worte des Servers), „Was du wo findest“, „Neu in …“.
- `AnalysisWidgets.tsx`: Diagramm, Normalbereich, Zusammenhänge, eigene Analyse. Diagramme zeichnet die Diagramm-Bibliothek der Seite (`ui/Chart.tsx`, `ui/charts.ts`); Befund-Sätze kommen als HTML aus den Vorlagen der Auswertungen.
- `TextWidgets.tsx`: Muster, Trends, Schlafregelmäßigkeit, Wochenrückblick, Freigaben, Datenquellen.
- `AdviceWidget.tsx`: Empfehlungen der morgendlichen Analyse, ein Zeitraum je Widget (ADR-0172).
- `GlanceWidgets.tsx`, `CalendarTimeline.tsx`, `GlanceFields.tsx`: Wetter und Kalender (Liste oder Zeitachse) mit ihren Einstellungen (ADR-0173).
- `AssistantWidgets.tsx`: Chat mit dem Assistenten (`GET`/`POST /api/v1/assistant/chat`) und sein eigenes Widget; Rückfragen mit Knöpfen oder Feld (`AskControls`, ADR-0176).
- `messages.ts`, `glanceMessages.ts`, `assistantMessages.ts`, `home.css`.

## Regeln

- **Aussagen kommen vom Server:** Bewertung, Hinweis zur Leitlinie und die Zahl als Text stehen in `health.assess` und kommen fertig über die API. Die App erfindet keine Bewertung und keine Grenze.
- **Nach dem Speichern** zeigt `ui/Said.tsx`, was der Server sagt (`core/said.py`): dieselben Meldungen wie die Seiten, auch der Hinweis auf Hilfe nach einem Tagebucheintrag. Die App prüft Eingaben nicht selbst.
- **HTML vom Server** nur an drei Stellen: Meldungen, die der Server als sicher markiert, die Zeichnung der Muskelkarte (Konstanten aus `health/soreness.py`) und die Sätze der Auswertungen (Vorlagen `analysis/_sentence.html`, `_finding.html`, dort maskiert). Nie etwas, das eine Person in die App getippt hat.
- **Die App zeichnet nur:** Kurve und Band des üblichen Bereichs aus den Rohwerten.
- **Der Server hat das letzte Wort über die Anordnung:** Die App schickt alle Plätze, der Server prüft und antwortet mit dem, was er gespeichert hat. Die einfache Ansicht ist fest (409).
- **Raster:** Die Klassen `gx-`, `gy-`, `gw-`, `gh-` und `.widget` stammen aus `kindly.css`. Kein `style`-Attribut im HTML; React setzt `--rows` über das DOM.

## Eine neue Widget-Art

1. In `src/home/api.py` ein Schema für den Inhalt (`kind: "<art>"`) und eine Funktion in `BODIES`; Test in `tests/test_home_api.py`.
2. Vertrag neu erzeugen, `npm run gen`.
3. Baustein hier schreiben, in `StartPage.tsx` (`Body`) eintragen, Test ergänzen.

## Noch offen

Die Startseite der Fachkonten (eigene Widget-Arten, `PRO_KINDS`); bis dahin bleiben `home/templates/home/` und `static/js/home.js` für sie bestehen. Sie bleibt eine Seite des Servers (ADR-0162, Nachtrag 2026-12-12).

## Prüfen

```
cd frontend && npx vitest run src/features/home
```
