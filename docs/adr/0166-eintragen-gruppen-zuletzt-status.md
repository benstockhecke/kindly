# ADR-0166: Seite Eintragen: Gruppen, Zuletzt, Status

- Status: Angenommen
- Datum: 2026-12-12
- Ergänzt: ADR-0059 (Navigation, „+ Eintragen“), ADR-0162 (React-App)
- Grundlage: `docs/auftrag-eintragen-ui-2026-12-12.md` (Review mit Bens Bildschirmfotos; die Entscheidungen E1–E7 hat Ben delegiert)

## Kontext

„+ Eintragen“ zeigte bis zu 22 Kacheln in fester Reihenfolge ohne Gruppen. Am Handy war die Seite über vier Bildschirmhöhen lang. Häufiges stand nicht vorn, und die Seite zeigte nicht, ob heute schon eingetragen wurde. Uploads erschienen für alle, auch ohne CPAP oder Sensor (Befunde EUI-01 bis EUI-10 im Auftrag).

## Entscheidung

1. **Feste Gruppen (E1)** in fester Reihenfolge (`home/hubs.py`: `GROUPS`, `ENTRIES`):
   - Wie es dir geht
   - Messen
   - Behandlung und Alltag
   - Lebensphase
   - Ablegen und planen
   - Aus einem Gerät oder einer App (die Uploads)

   Leere Gruppen entfallen. Bei höchstens 8 Kacheln gibt es eine Liste ohne Überschriften (`grouped: false`). Neue Module ordnen ihre Kachel einer Gruppe zu; eine neue Gruppe braucht eine ADR.
2. **„Zuletzt“ (E2)** als Zusatz: bis zu 4 Kacheln, die in den letzten 14 Tagen am häufigsten eingetragen wurden (bei Gleichstand die zuletzt benutzte). Sie bleiben zusätzlich an ihrem festen Platz. Die Zeile erscheint ab 2 genutzten Kacheln und bei mehr als 8 Kacheln.
3. **Status „heute“ (E3)** für tägliche Routinen: Wie es mir geht, Medikament, Blutdruck, Schlaftagebuch, Zyklus, Hitzewallungen und Männergesundheit. Angezeigt wird „heute ✓ 07:40“; beim Medikament gilt „✓“ nur, wenn alles Fällige abgehakt ist, sonst „2 von 3“. Upload-Kacheln zeigen „zuletzt 3. Dez“ aus dem letzten erfolgreichen Datei-Import (`ImportRun`).
4. **Quelle ist, was ohnehin gespeichert ist** (`home/usage.py`): eigene Rohdaten der Quelle „kindly“ (Zuordnung über den Datentyp, beim Blutdruck über den systolischen Wert, bei den Wechseljahren über Hitzewallungen und Nachtschweiß) und die genommenen Medikamente. Maßgeblich ist, wann der Eintrag gemacht wurde (`first_seen_at`), in der Zeitzone der Person. Es wird nichts gezählt, was die Person anklickt, weder auf dem Server noch im Browser.
5. **Darstellung (E4):** unter 48 rem eine Liste (Symbol, Titel, Status, Pfeil, ohne Beschreibung, Zeile ≥ 3 rem); ab 48 rem ein dichtes Raster mit einzeiliger Beschreibung. Der Linkname enthält immer Titel, Beschreibung und Status. Variante `compact` von `ui/Tiles.tsx`; „Meine Themen“ bleibt unverändert.
6. **Uploads nur, wenn sie passen (E5):**
   - `FileSource.needs`: ResMed mit `cpap`, LibreView mit `glucose`, Apple Health immer.
   - Die Upload-Seite bleibt per Adresse erreichbar.
7. **Eindeutige Symbole (E6):** Hitzewallungen `thermometer-sun`, Männergesundheit `mars`, Apple Health `file-heart`, ResMed `bed-double`, LibreView `droplets`. Ein Test prüft, dass kein Symbol doppelt vorkommt.
8. **Keine Suche (E7)**, solange eine Person höchstens etwa 25 Kacheln haben kann.

### Ziele der Kacheln (AP1)

| Kachel | Ziel | Landet bei |
|---|---|---|
| Wie es mir geht | `/mind/diary/` | Tagebuch, „Wie geht es dir gerade?“ oben |
| Schmerz | `/mind/diary/#now-pain.now` | Regler „Wie stark ist dein Schmerz gerade?“ (neu: feste Kennung, Fokus darauf) |
| Stress | Stress-Seite `#checkin` | Check-in |
| Akute Beschwerden | `/ill/` | Formular des Tages |
| Fragebogen | Fragebögen | Auswahl |
| Blutdruck | Messseite `#measure` (mit Modul), sonst eigene Werte `?open=vitals` | Formular |
| Gewicht und Körper | eigene Werte `?open=body` | Formular |
| Laborbefund | neuer Laborbefund | Formular |
| Ein anderer Wert | eigene Werte | Formular |
| Medikament genommen | `/medications/#today` | Liste „Heute“ zum Abhaken (neu: Kennung `today`) |
| Schlaftagebuch | `#night` | letzte Nacht |
| Periode und Zyklus, Hitzewallungen, Männergesundheit | jeweilige Seite `#day` | Formular des Tages |
| Dokument, Termin | Unterlagen, Woche im Kalender | Seite |

Den Sprung auf eine Kennung nach dem Laden übernimmt `app/arrive.ts` (`useArrival`).

## Alternativen

- **Sich selbst umsortierende Liste:** zerstört das räumliche Gedächtnis (Findlater & McGrenere 2004).
- **Klicks zählen:** wäre neue Speicherung über das Verhalten der Person; die eigenen Einträge sagen dasselbe.
- **Suchfeld:** bei bis zu 25 Kacheln langsamer als Abtasten.

## Begründung

Split-Menüs (Sears & Shneiderman 1994): Die adaptive Kopie oben spart Wege, der feste Platz bleibt verlässlich. Gruppen kürzen die Suche, der Status verhindert Doppeleinträge.

## Konsequenzen

- Die API `GET /api/v1/home/entry` liefert `grouped`, `groups`, `recent` statt `tiles` und `uploads`.
- Die Seite braucht vier Abfragen mehr: eigene Einträge der letzten 14 Tage, genommene Medikamente, Medikamentenplan von heute (2). Gemessen auf kindly-dev mit einem Jahr synthetischer Einträge: Median 19 ms vorher, 30 bis 34 ms nachher (Vorgabe: höchstens 50 ms mehr).
- Messungen und Bildschirmfotos: `docs/eintragen-ui-2026-12-12/messungen.md`.

## Regulatorik

- Zweckbestimmung unverändert: Navigation und Status, keine Bewertung.
- Kein Medizinprodukt (grün).
- Keine neuen Empfänger, keine neue Speicherung.
