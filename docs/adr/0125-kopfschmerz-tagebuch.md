# ADR-0125: Migräne und Kopfschmerz (Zielgruppe Z3)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z3

## Kontext

Menschen mit Kopfschmerzen oder Migräne führen oft ein Kopfschmerz-Tagebuch für die Neurologie. Die Ärztin fragt vor allem drei Dinge:
- wie oft und wie stark;
- an wie vielen Tagen im Monat Akutmittel genommen wurden;
- was davor anders war.

kindly hatte bisher nur die Tagebuchfrage „Kopfschmerz heute ja/nein“ im Thema Schmerz.

## Entscheidung

- **Neues Thema `headache`** („Kopfschmerzen“) mit dem Baustein „Kopfschmerz-Tagebuch“ in der neuen App `headache`. Es baut auf Schmerz, Medikamenten, Tagebuch und Bogen auf.
- **Je Attacke:** Beginn, Dauer, Stärke 0–10, Art in eigenen Worten (Migräne, drückend wie ein Band, anderes, weiß nicht: das ist keine Diagnose), Begleitsymptome, Akutmittel aus den eigenen Bedarfsmedikamenten und dessen Wirkung (gar nicht bis weg).
  - Ein Tag ist ein Datensatz mit höchstens 6 Attacken; Ändern ersetzt ihn (ADR-0007).
  - Ein gewähltes Medikament wird im Medikamentenplan als genommen notiert.
- **Tageswerte:** Zahl der Attacken, stärkste Attacke, Stunden, Akutmittel ja/nein (`kindly:headache.*`, Bereich „Körper“). Sie stehen damit in allen Analysen.
- **Tage mit Akutmitteln pro Monat** stehen schlicht gezählt in einer Tabelle, wie Ärztinnen danach fragen. Es gibt keinen Grenzwert und keine Warnung.
- **Mögliche Auslöser:**
  - Ohne Schalter zeigt die Seite nur den Weg zu den Zusammenhängen der Analyse-Seite. Schlaf, Zyklus, Stress und Wetter kommen dort ohnehin vor; das Wetter nur als Auslöser (Stand 120).
  - **`KINDLY_HEADACHE_TRIGGER_HINTS`** (aus) schaltet beschreibende Sätze frei, z. B. „In den Nächten vor Attacken hast du weniger geschlafen als in anderen Nächten.“
    - Grundlage: mindestens 5 Attacke-Tage und 10 andere Tage; der Unterschied muss mindestens eine halbe Standardabweichung betragen.
    - Geprüft werden Schlaf, Stress am Vortag, Luftdruck-Änderung und Periode.
    - Immer mit dem Satz „keine Ursache und keine Vorhersage“.
- **Keine Vorhersage von Attacken**, in keiner Einstellung.
- **Bogen „Neurologie“:** Attacken und Tage mit Akutmittel je Monat, mittlere Stärke, dazu Schlaf, Stress, Stimmung und Medikamente; Zeitraum 90 Tage.
- „Kopfschmerz notieren“ steht als Tageseintrag in „Heute“.

## Alternativen

- **Ein lizenzierter Kopfschmerz-Fragebogen (HIT-6, MIDAS):** Er ist nicht eingebaut; die Lizenzfrage liegt bei Ben (Abschnitt 4.4).
- **Die Attacke als Episode mit Beginn und Ende:** zurückgestellt. Der Tagesdatensatz reicht für Monatszahlen und Analysen und braucht keine neue Struktur.

## Konsequenzen

- Der neue Schalter steht in `docs/zweckbestimmung.md` und in `compose.release.yaml` (Voreinstellung aus).
- `docs/zweckbestimmung.md` kommt dafür ins Image, damit der Test die Schalter gegen die Doku prüfen kann.

## Regulatorik

- **Zweckbestimmung:** passt: sammeln, anzeigen, mit dem eigenen Verlauf vergleichen, teilen.
- **Medizinprodukt:**
  - Ohne Schalter: grün.
  - Mit Schalter: gelb. Hinweise auf mögliche Auslöser könnten als Beitrag zur Diagnose oder Therapie gelesen werden; deshalb ist der Schalter aus, bis eine Anwältin geprüft hat (Abschnitt 4.2).
- **Neue Empfänger:** keine.
- **DSFA:** keine Änderung. Es sind Gesundheitsdaten wie die übrigen Tagebuch-Einträge.
