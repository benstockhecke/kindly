# Wie kindly die Daten liest (`features/rules`)

Drei Seiten unter „Meine Daten“, auf denen die Person etwas festlegt oder pflegt:

- **Laborwerte** `/values/lab/`: die selbst eingetragenen Werte mit dem Referenzbereich des Befunds; löschen. Eintragen `/values/lab/new/` (erst der Wert, dann sein Formular; `?concept=<Code>` geht direkt ins Formular) und Ändern `/values/lab/<id>/`: alle drei in einem Rahmen (`lab`), Wechsel ohne Neuladen.
- **Reihenfolge der Datenquellen** `/values/source-order/` (ADR-0030): welche Quelle zählt, wenn mehrere dasselbe messen.
- **Zusammengehörende Aufzeichnungen** `/values/links/settings/` (ADR-0016): das Verfahren je Art (Schlaf, Training) mit seinen Zahlen.

## Dateien

- `api.ts`: `GET`/`DELETE /api/v1/health/lab`, `GET`/`POST /health/source-order`, `GET /health/linking`, `PUT /health/linking/{kind}` (Server: `src/health/api.py`; Logik: `src/health/views.py`: `lab_rows`, `drop_lab`, `source_areas`, `order_sources`, `linking_sections`, `choose_linking`).
- `LabPage.tsx`, `LabFormPage.tsx` (`GET /health/lab-choices`, `GET /health/lab-form`, `POST /health/lab`, `PUT /health/lab/{pk}`; Logik: `views.lab_form`, `views.save_lab`), `SourceOrderPage.tsx`, `LinkingPage.tsx`; `Shared.tsx`; `messages.ts`.

## Regeln

- **Keine Bewertung von Laborwerten:** „unter/über dem Bereich“ bezieht sich nur auf den Referenzbereich, den die Person vom Befund abgetippt hat (neutrale Marke).
- **Der Server prüft und sagt, was gilt:** Grenzen der Zahlen, erlaubte Verfahren, was nach einer Änderung neu berechnet wird (`ui/Said.tsx`).
- Eine Änderung der Reihenfolge gilt rückwirkend; der Hinweis darauf bleibt über der Liste stehen.

## Prüfen

```
cd frontend && npx vitest run src/features/rules
```
