# Analysen (`src/analysis`)

Statistik für die Daten **einer** Person. Architektur: [ADR-0165](../../docs/adr/0165-analysearchitektur.md); Grundlagen: ADR-0017, ADR-0105, ADR-0156.

## Schichten

1. **Merkmale** (`features.py`): ein Wert je Tag und Merkmal (`data.matrix`). Jedes Merkmal beschreibt Bereich (`family`), berechnet aus (`inputs`, `window`), vom Gerät oder Fragebogen gemittelt (`recall`).
2. **Paare** (`pairs.py`): was gar nicht getestet wird (gleiche Messung, gleiches Signal am selben Tag, Doppelerfassung, berechnet aus, Mittel über ≥ 6 Tage, Wetter als Folge) und was „erwartet“ ist (eigene Familie).
3. **Störgrößen** (`confounders.py`): Krankheit (3 Tage davor bis 7 danach) fällt heraus; die Zyklusphase ist Kontrollgröße (Entdeckung) bzw. wird herausgerechnet (üblicher Bereich für Ruhepuls und HRV). Trend und Wochentag rechnet der Modellkern heraus.
4. **Modellkern** (`model.py`): `fit` (AR(1)-GLS, Kontrollgrößen, partielle Korrelation) und `lagged` (Versatz k unter Berücksichtigung der Tage 0 … k−1). Jede Frage über zwei Werte läuft hierüber.
5. **Testfamilien** (`methods.discover`, `methods.by_pairs`, `methods.shrink` für die gezeigte Stärke): belegt (Studien, `evidence.py`, einseitig, nur Tagesebene), erwartet, Entdeckung; Fehlerkontrolle je Paar (Simes über die Versätze, Benjamini-Hochberg über die Paare).
6. **Fragearten** (`recipes.py` → `methods.py`, `timing.py`): Entdecken, Zusammenhang, Vergleich, Trends, üblicher Bereich, Schlafregelmäßigkeit, Zeitmuster, Vorher und nachher (`events.py`: Ereignisse melden die Bausteine über `event_sources`), Jahreszeiten (ab zwei Jahren).

Anzeige: `present.py` (Sätze, Stufen der Stärke: 0,1 / 0,2 / 0,3 partielle Korrelation), `boards.py` (Arbeitsfläche).

## Regeln

- **Jede Schwelle braucht eine gemessene Zahl** in `tests/test_calibration.py` (Fehlalarme ohne Effekt, Trefferquote mit Effekt; feste Seeds; Autokorrelation 0,2–0,8).
- Neue Frage über zwei Werte: über `model.fit`/`model.lagged`, nie eine eigene Regression.
- Neue Störgröße: in `confounders.py`, dann in allen Rezepten.
- Ändert sich, was ein Rezept liefert: Version in `RECIPES` erhöhen.
- Neue Empfehlung (`advice.py`): in `QUIET` eintragen, bei welchen Umständen sie ruht (ADR-0179; `core.circumstances`).
- Nur synthetische Daten in Tests und Simulationen.

## Prüfen

```
docker --context kindly-dev compose run --rm -T test pytest -q tests/test_calibration.py tests/test_analysis.py tests/test_timing.py tests/test_evidence.py
```
