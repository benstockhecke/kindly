# ADR-0066: Stress und Achtsamkeit

- Status: Angenommen (Ben 2026-12-05: „setze deine Empfehlungen um“)
- Datum: 2026-12-05

## Kontext

kindly dreht sich um Selbstfürsorge und Erkenntnisse über sich selbst. Ben möchte Stress und Achtsamkeit einbringen. Die Recherche vom 2026-12-04 ergab:

- 8-wöchige Achtsamkeitskurse (MBSR) senken bei Gesunden den empfundenen Stress mäßig bis deutlich (Khoury 2015; Metaanalyse 2026).
- MBCT senkt bei wiederkehrender Depression das Rückfallrisiko (Kuyken 2016).
- Achtsamkeits-Apps wirken schwächer, mit einem mittleren Effekt auf Stress (Gál 2021).
- Langsames Atmen wirkt leicht bis mäßig auf Angst (Metaanalyse 2023). „Cyclic Sighing“ ist vielversprechend, die Wiederholung steht aber aus.
- Unerwünschte Wirkungen von Meditation treten bei etwa 8 % auf, in kontrollierten Studien bei 3,7 % (Farias 2020).
- Der Garmin-Stresswert misst die körperliche Aktivierung, nicht den erlebten Stress.

## Entscheidung

1. **Modul „Stress und Achtsamkeit“** im Bereich Psyche. Es braucht das Tagebuch und bringt ein Tagebuch-Thema mit:
   - „Wie gestresst fühlst du dich gerade?“ (0–100, Moment), Wert `kindly:mind.stress`;
   - „Wie gestresst warst du heute insgesamt?“ (Rückblick), Wert `kindly:mind.stress_day`.
2. **Stressquellen:** Die Liste „Was war los?“ im Tagebuch bekommt Zeitdruck, Geldsorgen sowie Pflege oder Betreuung dazu.
3. **Seite „Mein Stress“** (Reiter „Stress“ unter Hilfen), in dieser Reihenfolge:
   - der Check-in, also Regler und eingeklappte Stressquellen;
   - drei Übungen zum Antippen;
   - „Die letzten vier Wochen“: erlebter Stress gegen die vier Wochen davor, der Stresswert der Uhr daneben (Erklärung eingeklappt), was los war, wenn der Stress hoch war, und was hilft;
   - Vorlagen für den Selbstversuch.
4. **Sieben kurze Übungen** (2–10 Minuten), Texte von kindly selbst: 3-Minuten-Atemraum (aus MBCT), langsam atmen mit Atemkreis, doppelt einatmen und lang ausatmen, den Atem beobachten, kurzer Body-Scan, achtsam gehen, 5-4-3-2-1.
   - Jede Übung hat Schritte, einen stillen Timer ohne Ton und vorher und nachher „Wie angespannt?“ (0–10, freiwillig).
   - Die Herkunft jeder Übung steht dabei, bei Cyclic Sighing auch, dass die Wirkung noch nicht bestätigt ist.
5. **„Was dir hilft“:** Ab zwei bewerteten Übungen zeigt kindly, um wie viele Punkte die Person danach im Mittel ruhiger war. Das ist ihre eigene Erfahrung, keine allgemeine Wirksamkeit.
6. **Sicherheit:**
   - keine Serien, kein Druck;
   - „Ohne Speichern beenden“ jederzeit;
   - der Hinweis, bei mehr Unruhe oder Angst aufzuhören, und bei Traumafolgen oder starker Angst mit einer Therapeutin oder einem Therapeuten zu üben.
   - Bei einem Check-in ab 70 erscheint ein ruhiger Hinweis auf die Übungen.
7. **Selbstversuche:**
   - „10 Minuten Achtsamkeit am Tag“ (28 Tage; erlebter Stress, Schlaf, HRV, Stress laut Uhr);
   - „Kein Handy in der letzten Stunde vor dem Schlafen“;
   - „Jeden Tag ein Spaziergang draußen“.

   Vorlagen können jetzt eine eigene Dauer haben.
8. **Paket „Stress und Balance“:** Tagebuch, Stress und Achtsamkeit, Schlaf, Ziele und Selbstversuche.
9. **Speicherung:** Übungen werden als eigene Einträge (`mind_practice`) im Bereich „Wohlbefinden“ gespeichert und mit ihm geteilt.

Nebenbei behoben: Das Tagebuch fasste die Einträge eines Moments nur für die Themen Anspannung und Antrieb zusammen. Schmerz- und jetzt Stress-Antworten erschienen sonst als eigene Einträge ohne „Was war los?“.

## Alternativen

- **8-Wochen-Programm nach MBSR-Aufbau:** später, mit selbst geschriebenen Texten; Name und Material von MBSR sind geschützt.
- **Gesprochene Anleitungen:** brauchen eigene Aufnahmen oder eine Sprachausgabe. Erst einmal Text mit Timer.
- **Perceived Stress Scale (PSS-10):** Vor einer kommerziellen Nutzung muss die Lizenz geprüft werden. Bis dahin gilt die eigene 0–100-Skala.

## Konsequenzen

- Das Modul ist Wohlbefinden und Selbstbeobachtung, kein Medizinprodukt.
- Die Übungen und ihre Begründungen sollten vor der Kommerzialisierung fachlich gegengelesen werden.
