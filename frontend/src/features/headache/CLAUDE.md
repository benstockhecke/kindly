# Kopfschmerz-Tagebuch (`features/headache`)

Die Seite `/headache/` (Zielgruppen Z3, ADR-0125); `?d=<Tag>` wählt den Tag, dessen Attacken gelistet sind.

## Dateien

- `api.ts`: `GET /api/v1/headache?d=`, `POST /headache`, `DELETE /headache/{day}/{index}` (Server: `src/headache/api.py`; Logik: `src/headache/views.py`: `diary`, `act`; Regeln: `src/headache/service.py`).
- `HeadachePage.tsx`: Formular, Attacken des Tages, Monate, die letzten zwei Wochen, Muster.

## Regeln

- **Keine Bewertung, keine Vorhersage.** Die Monate werden schlicht gezählt (Tage mit Akutmittel: danach fragen Ärztinnen).
- **Muster rund um die Attacken** kommen als fertige Sätze vom Server, nur wenn der medizinische Teil eingeschaltet ist und genug Tage da sind. Der Satz „keine Ursache und keine Vorhersage“ steht immer dabei.
- Eine Attacke eines Tages ist ihre Stelle in der Liste des Tages (Entfernen über Tag und Index).

## Prüfen

```
cd frontend && npx vitest run src/features/headache
```
