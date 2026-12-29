# ADR-0126: „Was heute gut tun könnte“, ganzheitliches Training Stufe A (Zielgruppe Z4)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z4

## Kontext

Menschen, die trainieren, möchten wissen, was ihnen heute guttut. Dafür sollen Belastung, Erholung und das eigene Befinden zusammen betrachtet werden. Es soll keine Ampel und kein Verbot geben, und die Software steuert kein Training. Stufe C (Software passt das Training für Menschen mit Depression an) wäre ein Medizinprodukt und wird nicht gebaut (Abschnitt 4.1).

## Entscheidung

- **Karte im Thema „Training“** (nur mit dem Baustein Training):
  - Zuerst kommt die Frage „Wie fühlst du dich heute?“ (0 erschöpft bis 4 voller Energie, `kindly:training.feel`, ein Tipp).
  - Danach folgen zwei oder drei Möglichkeiten: Ruhetag, Spaziergang, leichte Einheit, Training wie geplant.
- **Gründe aus den eigenen Daten:**
  - HRV und Ruhepuls als Wochenmittel gegen den eigenen Bereich (ADR-0028);
  - Schlaf der Woche;
  - Form aus der Trainingsbelastung (TSB unter −10, ADR-0055);
  - deutlicher Muskelkater heute (ADR-0081);
  - seit wann kein Training.
- **Die eigene Antwort hat Vorrang:**
  - Bei 0–1 werden Ruhetag und Spaziergang angeboten, auch wenn die Werte gut aussehen.
  - Bei 3–4 steht „wie geplant“ vorn, auch wenn die Werte zur Ruhe neigen.
  - Weichen Antwort und Messwerte voneinander ab, sagt die Karte das und nennt die Antwort als maßgeblich.
- **Sprache:**
  - „Möglichkeiten, keine Anweisungen“; kein „du darfst nicht“, keine Ampel, keine Krankheitswörter.
  - Ein Test prüft das an der gerenderten Karte.
- **Assistent:**
  - Das Werkzeug `get_training_options` braucht den Bereich „Training“ und erklärt die Karte.
  - Es gibt nur die Gründe der Bereiche weiter, die die Person dem Assistenten erlaubt hat. Ohne „Schlaf“ und „Herz“ nennt er keine HRV und keinen Schlaf.
  - Stimmung und Tagebuch liest es nie; die nutzt der Assistent nur mit dem Bereich „Stimmung“ (ADR-0083).
- **Krise:** Enthält eine Frage zum Training Hinweise auf eine Krise, erscheint zuerst die Krisenhilfe (Telefonseelsorge, 112), vor jeder Antwort. Das war schon so; der Test für diesen Fall ist ergänzt.

## Alternativen

- **Ein „Bereitschaftswert“ 0–100 wie bei Uhren:** verworfen. Das wäre eine Ampel in Zahlen und nähme der eigenen Einschätzung den Vorrang.
- **Konkrete Trainingsvorgaben (Puls, Dauer):** verworfen. Sie stehen dem Plan von Fachleuten zu (Stufe B, Z5).

## Konsequenzen

- Die Karte braucht nichts außer dem Baustein Training. Fehlen Daten, bleiben nur die eigene Antwort und die Möglichkeiten.

## Regulatorik

- **Zweckbestimmung:** passt: anzeigen und mit dem eigenen Verlauf vergleichen. Die Möglichkeiten sind allgemeine Alltagsoptionen, keine Therapie.
- **Medizinprodukt:** grün. Es gibt keine Diagnose, keine Steuerung und keine Dosis; Stufe C bleibt ausgeschlossen (Abschnitt 4.1).
- **Neue Empfänger:** keine. Der Assistent nutzt den bestehenden Anbieter nur mit Einwilligung und nur für die erlaubten Bereiche.
- **DSFA:** keine Änderung.
