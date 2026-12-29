# Nächte (`features/night`)

Zwei Seiten in einem Rahmen (`frame` „night“), der Wechsel zwischen ihnen lädt keine Seite:

- **Liste** `/values/nights/`: je Nacht und Quelle eine Zeile mit Zeitbalken 18–12 Uhr, Verbinden und Herausnehmen (ADR-0016).
- **Verlauf** `/values/nights/<Tag>/`: eine Nacht mit CPAP-Gerät und Uhr auf einer Zeitachse (ADR-0161). Der Tag ist der Tag des Aufwachens.

## Dateien

- `api.ts`: alle Aufrufe. Vertrag: `GET /api/v1/health/nights`, `POST …/nights/join`, `POST …/nights/separate`, `GET …/nights/{day}` (Server: `src/health/api.py`; Daten: `src/health/nights.py` und `night.py`).
- `NightsPage.tsx`: die Liste. `NightsFix.tsx`: „Korrigieren“ in den Worten der Nächte (der Baustein: `ui/FixBox.tsx`). `bars.ts`: Lage eines Intervalls auf dem Zeitbalken.
- `NightPage.tsx`: Seite mit Kennzahlen, Blättern, Vorabruf der Nachbarnächte.
- `NightChart.tsx`: Zeilen auf einer Zeitachse und Fadenkreuz.
- `NightTable.tsx`: Stundenmediane als Tabelle.
- `scale.ts`: reine Geometrie (Skala, Linien, nächster Punkt).
- `messages.ts`: alle Texte. `night.css`: alle Stile.

## Regeln

- **Nur Darstellung:** keine Grenzlinien, nichts aus einer Quelle über die andere berechnen (Medizinprodukt-Grenze, `docs/zweckbestimmung.md`). Neue Kennzahlen brauchen Bens Entscheidung.
- **Zeiten:** Die API liefert ISO-Zeiten; gezeigt wird in der Zeitzone der Person (`app/format.ts`), nie in der des Browsers.
- **Farben:** Gerät blau, Uhr orange. Die Art eines Ereignisses steht im Namen seiner Zeile, nicht in einer Farbe.
- **Server rechnet, App zeichnet:** Neue Werte kommen über den Vertrag (`shared/openapi.json`), danach `npm run gen`.

## Prüfen

```
cd frontend && npx vitest run src/features/night
```
