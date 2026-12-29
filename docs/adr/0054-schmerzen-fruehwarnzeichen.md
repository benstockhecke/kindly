# ADR-0054: Thema „Schmerzen und Beschwerden“, Frühwarnzeichen

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Schmerz, Kopfschmerz und Bauchbeschwerden interessieren Ärztinnen und Physiotherapeuten; sie lassen sich wie das Befinden im Tagebuch erfassen. Rückfälle bei Depression und Krisen kündigen sich oft an (kürzerer Schlaf, sinkende Stimmung, hohe Anspannung); kindly sieht diese Daten.

## Entscheidung

1. **Thema „Schmerzen und Beschwerden“** im Themen-Register (ADR-0041), einschaltbar:
   - Schmerz jetzt als Moment, 0–100 als visuelle Analogskala;
   - im Rückblick der stärkste Schmerz des Tages, die Beeinträchtigung, Kopfschmerz oder Migräne (ja/nein) sowie Magen und Darm (0–5).
   - Themen haben jetzt einen **Bereich** (`Topic.domain`). Schmerz gehört zu „Körper“, nicht zu „Befinden“; so teilt man ihn mit der Physiotherapie, ohne das Tagebuch zu teilen.
2. **Frühwarnzeichen** (`mind/early.py`): Die letzten drei Tage werden mit den vier Wochen davor verglichen.
   - Zeichen:
     - Schlaf mindestens 1 Stunde kürzer;
     - Stimmung mindestens 15 Punkte tiefer;
     - an 3 von 4 Tagen höchste Anspannung ab 70;
     - der letzte PHQ-9 deutlich schlechter.
   - Ein Hinweis erscheint erst bei zwei Zeichen zugleich oder beim PHQ-9 allein, damit kein Alarm aus einer schlechten Nacht entsteht.
   - Er steht auf der Übersicht „Psyche“ und auf der Startseite, **nur für die Person**, mit Verweis auf die eigenen Warnzeichen im Krisenplan.
   - Die Person kann die Hinweise abschalten (`MindSettings.early_hints`, Schalter in der ausführlichen Ansicht).

## Alternativen

- **Benachrichtigung der Therapeutin:** abgelehnt. Das wäre Überwachung, und niemand ist erreichbar. Das passt zum Grundsatz aus ADR-0042: kein Alarm.
- **Statistisches Modell** (z. B. Abweichung in Standardabweichungen): Feste, verständliche Schwellen sind leichter zu erklären. Sie lassen sich später anpassen.

## Konsequenzen

- Die Schwellen sind Annahmen und sollten mit Erfahrung oder Fachleuten überprüft werden.
