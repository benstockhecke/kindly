# ADR-0092: Habitify als Quelle für Gewohnheiten

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Ben hat gefragt, ob sich Habitify einbinden lässt. Antwort: ja. Seit März 2026 gibt es eine offizielle REST-API (V2). Den Schlüssel erzeugt die Person in der App unter Einstellungen → API. Die API braucht Habitify Pro und erlaubt 500 Anfragen pro Minute. Ein neuer Schlüssel macht den alten ungültig.

Empfohlen und von Ben freigegeben („setze alles so um wie von dir empfohlen, kleinere Entscheidungen treffe selbst“): ein eigener Bereich „Gewohnheiten“. Gewohnheiten sind frei benannt („Meditieren“, „Kein Zucker“) und passen nicht auf feste Werte im Katalog.

## Entscheidung

- **Quelle** `sources/habitify` mit zwei Datentypen:
  - **Gewohnheiten** (vollständige Liste): Name, aufbauen oder ablegen, aktives Ziel (Rhythmus, Wert, Einheit), eigene Einheit, Bereiche. Beschreibung, Erinnerungen und Symbole werden verworfen.
  - **Tagesübersicht** (`/habits/journal`, ein Tag je Anfrage): je Tag und Gewohnheit der Status (erledigt, ausgelassen, nicht geschafft, offen), Fortschritt und Serie.
    - Habitify kennt keinen Änderungsverlauf. Deshalb werden die letzten drei Tage bei jedem Abruf erneut geholt.
- **Neuer Bereich** `habits` („Gewohnheiten“) für Teilen, Bausteine und Assistent.
- **Werte je Tag:**
  - `kindly:habits.due`: fällig (erledigt, nicht geschafft oder offen; ausgelassen zählt nicht);
  - `kindly:habits.kept`: eingehalten.
  - Bei einer Gewohnheit zum Ablegen heißt „erledigt“: vermieden.
- **Neuer Baustein „Gewohnheiten“** mit einer Seite unter Verlauf → Werte:
  - je Gewohnheit eine Zeile, die letzten 7 Tage als Spalten (14 waren auf Tablet und Handy zu breit); Serie, Quote und Bereiche stehen klein unter dem Namen;
  - Zeichen statt nur Farbe (✓ ✗ – ○), dazu Text für Screenreader;
  - aktuelle Serie und Anteil eingehalten über 30 Tage. Ausgelassene Tage und der laufende Tag zählen dabei nicht.
- **Assistent:** Bereich „Gewohnheiten“ im Paket „Alltag“ mit dem Werkzeug `get_habits` (höchstens 30 Tage). Die Namen gehen durch `foreign.clean`.
- **Notizen** (Text, Stimmung, Fotos) werden nicht abgeholt. Die Stimmung führt kindly im eigenen Tagebuch. Eine zweite Quelle dafür würde eher verwirren.

## Konsequenzen

- **Kontoprüfung:** Habitify sagt nicht, zu welchem Konto ein Schlüssel gehört. kindly kann beim Schlüsselwechsel also nicht prüfen, ob es dasselbe Konto ist.
- **Erster Abruf:** Er holt die gewählte Tiefe Tag für Tag. Bei einem Jahr sind das gut 700 Anfragen, verteilt auf mehrere Läufe.
- **Ungetestet gegen ein echtes Konto.** Die Tests nutzen einen nachgebauten Server nach der offiziellen OpenAPI-Beschreibung.
