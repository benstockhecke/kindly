# ADR-0179: Ratschläge kennen die Umstände

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Hatte eine Person eingetragen, dass sie krank ist, riet der Assistent zur Schonung, die Seite „Analysen“ zeigte zugleich „150 Minuten Bewegung pro Woche“ und „Mehr Schritte im Alltag“. Die Empfehlungen (ADR-0034) prüften nur Messwerte der letzten sieben Tage. Messwerte können aber nicht unterscheiden, ob jemand wenig geht, weil er bequem ist oder weil er mit Fieber im Bett liegt.

Die Prüfung aller regelbasierten Ratschläge (ohne Assistent) am 2026-12-14 ergab: 16 Stellen geben Ratschläge, nur der „übliche Bereich“ lässt Krankheitstage aus und rechnet den Zyklus heraus. Schwangerschaft, Wochenbett, Schichtarbeit, Pacing und Alter prüfte keine Stelle.

## Entscheidung

- **Eine Stelle für die Umstände:** `core/circumstances.py`, `of(subject_id)` liefert, was heute gilt. Die Bausteine, die es wissen, melden es an (`core.contributions.circumstances`, ADR-0098):

  | Umstand | Gilt, wenn | Quelle |
  |---|---|---|
  | krank | eine Krankheitsphase ist offen (und in den letzten 21 Tagen angesehen) | `illness` |
  | gerade gesund | die letzte Phase endete vor höchstens 7 Tagen (wie in den Analysen, ADR-0165) | `illness` |
  | schwanger | Phase „Schwangerschaft“ gewählt, Termin nicht länger als 3 Wochen vorbei | `women` |
  | nach der Geburt | Phase „Nach der Geburt“, Geburt höchstens 12 Wochen her (ohne Datum: solange die Phase gewählt ist) | `women` |
  | Schichtarbeit | Nachtschicht oder wechselnde Schichten in den letzten 4 Wochen oder der nächsten | `shifts` |
  | Energie einteilen | Modul „Energie im Blick“ ist an (ME/CFS, Long Covid und Ähnliches) | `energy` |
  | unter 18 | aus dem Geburtsjahr | Profil |

- **Nur Eingetragenes zählt.** kindly schließt nie aus Messwerten auf einen Umstand (das wäre eine Diagnose).
- **Jede Empfehlung nennt, wann sie ruht** (`analysis/advice.py`, `QUIET`):

  | Empfehlung | ruht bei |
  |---|---|
  | Sieben Stunden Schlaf | krank, nach der Geburt, unter 18 |
  | Regelmäßige Schlafzeiten | krank, nach der Geburt, Schichtarbeit, unter 18 |
  | Mehr Schritte | krank, gerade gesund, schwanger, nach der Geburt, Energie einteilen, unter 18 |
  | 150 Minuten Bewegung | wie „Mehr Schritte“ |
  | Zeit zum Erholen | krank, gerade gesund, schwanger, nach der Geburt, unter 18 |

- **Nicht stumm:** Ruht eine Empfehlung, die die Messwerte sonst ausgelöst hätten, sagt die Seite in einem Satz, warum („Du hast eingetragen, dass du krank bist. Empfehlungen zu Bewegung und Schlaf ruhen …“). „Was helfen kann“ nennt bei jeder Empfehlung unter „Nicht:“ die Umstände.
- **Dieselbe Quelle an den anderen Stellen:**
  - „Was dir heute guttun könnte“ (`health/readiness.py`): krank → nur „Ein Ruhetag“ (und ein Spaziergang, wenn man sich danach fühlt), nie Training; gerade gesund, nach der Geburt, Energie einteilen → nie „Dein Training wie geplant“; der Grund „Dein letztes Training ist n Tage her“ entfällt in all diesen Fällen und in der Schwangerschaft.
  - Trainingsbelastung (`health/trainings.py`): krank oder gerade gesund → statt „Gut erholt; die Fitness sinkt langsam, wenn das Training ausbleibt“ der Satz, dass eine Pause jetzt richtig ist.
  - Hinweis „mehrere Werte außerhalb des üblichen Bereichs“ auf der Seite „Analysen“: entfällt in Schwangerschaft und nach der Geburt (höherer Ruhepuls und niedrigere HRV sind dann zu erwarten).

## Alternativen

- **Angepasste Empfehlungen statt Ruhe** (etwa die WHO-Empfehlung für Schwangere): Jede bräuchte eigene geprüfte Quellen und Schwellen (ADR-0034), und „was passt“ hängt in der Schwangerschaft von der Person ab. Schweigen mit Begründung ist ehrlich; eigene Empfehlungen können später je Umstand dazukommen.
- **Die Prüfung in jede Stelle einzeln einbauen:** So ist der Fehler entstanden. Eine Stelle, die alle fragen, lässt sich testen.
- **Aus Messwerten auf Krankheit schließen** (Ruhepuls hoch, Temperatur): wäre eine Aussage über eine Krankheit (MDR) und oft falsch.
- **Empfehlungen wortlos ausblenden:** Dann wirkt die Seite kaputt, und niemand erfährt, dass kindly den Umstand kennt.

## Begründung

Ein Ratschlag, der dem Zustand der Person widerspricht, schadet im besten Fall dem Vertrauen und im schlechtesten der Person (Belastung bei Infekt, „mehr Bewegung“ bei ME/CFS). Die Quellen der Empfehlungen gelten für gesunde, nicht schwangere Erwachsene; außerhalb davon hat kindly keine Grundlage.

## Konsequenzen

- **Neue Empfehlung oder neuer regelbasierter Ratschlag:** in `QUIET` eintragen bzw. `core.circumstances.of` fragen. Der Test verlangt für jede Empfehlung einen Eintrag.
- **Neuer Umstand** (Verletzung, Operation, Reise über Zeitzonen, Fasten): im Baustein, der ihn kennt, anmelden und in `QUIET` und `NOTES` aufnehmen.
- Wer krank ist und es nicht einträgt, bekommt die Empfehlungen weiter. Der Satz unter den Empfehlungen („Nimm, was zu dir passt“) bleibt.
- **Nachtrag 2026-12-14** (Ben: „Setze alles um“): Die sieben Befunde der Prüfung sind umgesetzt.
  1. Akute Beschwerden: In der Schwangerschaft gilt schon Fieber ab 38 °C als Anlass, heute Ärztin, Arzt oder Hebamme anzurufen (`illness.service.warnings`: `fever_pregnant`).
  2. Trainingsanpassung (`careplan/adapt.py`): Eine Woche mit Krankheit oder direkt danach zählt nicht; die Stufe bleibt (Grund `ill`).
  3. Selbstversuche (`goals/presets.py`, Feld `quiet`): „Jeden Tag ein Spaziergang“ wird bei Krankheit und Pacing nicht angeboten, „Jeden Tag zur selben Zeit aufstehen“ nicht bei Krankheit, Schichtarbeit und nach einer Geburt. Die Schlafpflege sagt in diesen Fällen in einem Satz, warum die Schritte gerade nicht alle passen.
  4. Wechseljahre: Der Vorschlag „Krafttraining an zwei Tagen“ wird bei Krankheit, in der Woche danach und bei Pacing nicht angeboten.
  5. Gewichtsziele: In Schwangerschaft und den Wochen nach einer Geburt steht statt des Hinweises zum Tempo, dass Abnehmen dann kein Ziel ist.
  6. Startseite: Der Satz „kürzer als die empfohlenen 7 Stunden“ ruht wie die Empfehlung (krank, nach einer Geburt, unter 18).
  7. Medikamente: neuer Umstand `PULSE_MEDS`. Steht ein Medikament im Plan, dessen Name oder Wirkstoff ein Betablocker, Ivabradin, Verapamil oder Diltiazem ist (`meds.service.PULSE_SLOWING`), ruht „Zeit zum Erholen“, weil sie Ruhepuls und HRV liest. Bewusst eine kurze Liste; andere Wirkstoffgruppen und chronische Erkrankungen bleiben offen.

## Regulatorik

- Zweckbestimmung: Die Empfehlungen bleiben allgemeine Hinweise für Erwachsene (ADR-0034); neu ist nur, wann sie schweigen. Kein Schluss auf Krankheit aus Daten.
- Medizinprodukt: grün. Zurückhalten eines Wellness-Hinweises auf eigene Angabe ist keine Diagnose oder Therapie.
- Keine neuen Daten, keine neuen Empfänger. Gelesen werden vorhandene Einträge (Krankheitsphase, Phase der Frauengesundheit, Schichtplan, Module, Geburtsjahr) der Person selbst. DSFA und Verarbeitungsverzeichnis bleiben.
