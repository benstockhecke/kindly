# Meine Daten (`health`)

Das gemeinsame Modell der Werte (ADR-0015): Begriffe (`Concept`), Messwerte je Tag (`Observation`), Episoden. Schicht „data“ (ADR-0098): importiert nur `core`, `contacts`, `sources`.

## Einstieg

- `catalog.py`: alle Begriffe mit Einheit und Bereich. Neue Werte kommen hier dazu.
- `mapping.py`: wie Rohdaten zu Werten werden (die Mapper liegen bei den Quellen).
- `series.py`: ein Wert je Tag aus mehreren Quellen.
- `value_kinds.py`: Art eines Werts (Messwert, Ja/Nein, Stufe …).
- `api.py`: die API der App (ADR-0162). `nights.py`: die Liste der Nächte. `night.py`: die Daten des Nachtverlaufs.
- Verbinden und Trennen (ADR-0016): `views.join_groups` und `views.separate_record`, von den Seiten und der API gemeinsam genutzt.
- `views.py`, `templates/`: die Seiten, die noch nicht in die App umgezogen sind.

## Regeln

- Alles läuft im Kontext der Person (Row-Level Security). Nie Daten ohne `subject_id` der angemeldeten Person lesen.
- Die API liefert Rohwerte und ISO-Zeiten; formatiert wird in der App.
- Nach einer Änderung an `api.py`: `manage.py api_schema > shared/openapi.json`, dann in `frontend/` `npm run gen`.

## Prüfen

```
docker --context kindly-dev compose run --rm -T test pytest -q -p no:cacheprovider tests/test_night_course.py tests/test_app_shell.py
```
