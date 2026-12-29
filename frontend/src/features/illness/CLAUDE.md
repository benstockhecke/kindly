# Krank (`features/illness`)

Die Seite `/ill/` (ADR-0164): Krankheitsphase, Symptome eines Tages in vier Gruppen, Temperatur, Verlauf, Hinweise, wann man ärztlich abklären sollte. `?d=<Tag>` wählt den Tag des Formulars (bis 14 Tage zurück).

## Dateien

- `api.ts`: `GET /api/v1/illness?d=`, `POST /illness/day`, `/illness/temperature`, `/illness/phase` (Server: `src/illness/api.py`; Logik: `src/illness/views.py`: `page`, `act`; Regeln: `src/illness/service.py`; Gruppen und Symptome: `src/illness/mappers.py`).
- `IllnessPage.tsx`: Phase, Formulare, Verlauf, frühere Phasen. `SymptomForm.tsx`: Uhrzeit, erst Gruppen wählen, dann je Symptom 0–3 (`ui/Segments.tsx`); `?e=<id>` ändert einen Eintrag. `Records.tsx`: alle Einträge der Phase mit Ändern und Löschen (`DELETE /illness/entry/{id}?kind=`).

## Regeln

- **Keine Diagnose.** Gruppen, Symptome und Hinweise kommen als Texte vom Server; die Hinweise folgen festen Grenzen.
- Gesendet werden nur Symptome mit gewählter Stärke und nur aus gewählten Gruppen.
- Ohne Netz warten `day` und `temperature` verschlüsselt (ADR-0163, `app/offline/outbox.ts`, Art `illness`).

## Prüfen

```
cd frontend && npx vitest run src/features/illness
```
