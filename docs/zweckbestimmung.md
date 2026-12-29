# Zweckbestimmung von kindly (Entwurf)

- Stand: 2026-12-08. **Entwurf, nicht anwaltlich geprüft.** Grundlage: Testbericht `testbericht-2026-12-07/recht.md`, Abschnitt 4.2; [ADR-0106](adr/0106-abgrenzung-medizinprodukt.md).
- Gilt sinngemäß für Nutzungsbedingungen, Datenschutzerklärung und jede Außendarstellung.

## Zweck

kindly ist ein persönliches Tagebuch für Gesundheits-, Fitness- und Lebensstildaten.

- Es sammelt Daten aus Geräten und Apps, die die Person selbst verbindet, und aus ihren eigenen Einträgen.
- Es zeigt sie verständlich an und vergleicht sie mit dem eigenen Verlauf der Person.
- Es stellt allgemeine, für alle gleiche Informationen zu gesundem Lebensstil bereit.
- Die Person kann Daten mit Menschen ihrer Wahl teilen.

## Nicht der Zweck

kindly ist **nicht** dazu bestimmt,

- Krankheiten zu erkennen, vorherzusagen, zu überwachen, zu behandeln oder zu lindern,
- Therapien zu steuern,
- die Wirksamkeit von Medizinprodukten zu beurteilen.

kindly ersetzt keine ärztliche oder psychotherapeutische Untersuchung oder Behandlung.

## Was daraus folgt

- Eine Zweckbestimmung wirkt nur, wenn Funktionen und Texte zu ihr passen. Ein Haftungsausschluss allein reicht nicht.
- Funktionen mit wahrscheinlich medizinischer Zweckbestimmung sind abgeschaltet, bis eine Anwältin sie geprüft hat (Betreiberschalter, ADR-0106):
  - `KINDLY_ASSISTANT_CLINICAL_AREAS`: Labor, Medikamente, Atemtherapie, Stimmung, Tagebuchnotizen, Zyklus und Prostata für den Assistenten;
  - `KINDLY_MIND_EARLY_HINTS`: Hinweise auf mögliche Frühwarnzeichen;
  - `KINDLY_PRO_ALERTS`: die Liste der Personen außerhalb ihres üblichen Bereichs und die Pfeile für Fachkonten.
  - `KINDLY_HEADACHE_TRIGGER_HINTS` (Zielgruppen Z3, ADR-0125): Hinweise im Kopfschmerz-Tagebuch, was vor Attacken anders war (Schlaf, Stress, Luftdruck, Periode). Beschreibend, keine Vorhersage; ohne Schalter nur die allgemeinen Zusammenhänge der Analyse-Seite.
  - `KINDLY_MED_EFFECT_VIEWS` (Zielgruppen Z6, ADR-0128): Tage mit und ohne Einnahme eines Medikaments nebeneinander (Schlaf, Ruhepuls, Stimmung), weil das nahe an der Bewertung einer Therapie liegt. Ohne Schalter stehen Einnahmezeiten und Werte nur nebeneinander.
  - `KINDLY_PACING_HINTS` (Zielgruppen Z7, ADR-0129): „Vielleicht tut dir heute weniger gut“ nach einem Tag großer Belastung, wenn die Energie nach solchen Tagen schon öfter niedriger war. Ohne Schalter nur die beschreibende Liste der Tage nach großer Belastung.
  - `KINDLY_RECOVERY` (Zielgruppen Z10, ADR-0132): das ganze Thema „Sucht mit Beratungsstelle“, bis Datenschutz-Folgenabschätzung und Rechtsprüfung vorliegen. Auch eingeschaltet nur zusammen mit einer Freigabe an ein Fachkonto der Suchtberatung; keine Rückfall-Vorhersage.
  - `KINDLY_GLUCOSE` (Zielgruppen Z11, ADR-0133): das ganze Thema Glukose mit den Quellen Dexcom und LibreView, bis die MDR-Einordnung anwaltlich geklärt ist (eine Sekundäranzeige von CGM-Daten kann selbst ein Medizinprodukt sein). Nie: Hinweise zu Insulin, Korrekturen, Unterzucker-Warnungen, Vorhersagen.
  - `KINDLY_LICENSED_QUESTIONNAIRES` (ADR-0134): die Fragebögen ASRS-v1.1 Teil A, HIT-6 und MIDAS, deren Lizenz für kindly nicht geklärt ist. Erst einschalten, wenn die Rechteinhaber zugestimmt haben (NYU, QualityMetric, Innovative Medical Research).
  - `KINDLY_TRAINING_ADAPT` (Stufe C, ADR-0135): kindly passt die Menge eines Trainingsplans Woche für Woche an, im Rahmen einer Fachperson oder auf eigene Entscheidung der Person (ADR-0136). **Dient der Plan einer Behandlung, steuert das eine Therapie und wäre, anderen bereitgestellt, ein Medizinprodukt** (MDR, Regel 11, voraussichtlich Klasse IIa). In der Produktion nie ohne Konformitätsbewertung und CE-Kennzeichnung einschalten. Gebaut nur, um zu sehen, was möglich wäre.
  - `KINDLY_UNCERTIFIED_MEDICAL` (ADR-0144): medizinische Bausteine ohne Zertifikat (`medical="candidate"` im Baustein-Vertrag). Auf kindly-dev und Staging an, damit sie gebaut und erprobt werden können; in der Produktion lässt die Verwaltung sie weder installieren noch aktivieren, und schon aktive sind dort aus. Zertifizierte Bausteine (`medical="certified"`, mit Zertifikat und Version) brauchen den Schalter nicht.
- **Seit [ADR-0145](adr/0145-medizinische-funktionen-schalten.md)** sind die Schalter oben die Obergrenze des Servers. In der Verwaltung („Medizinische Funktionen“) schaltet ein Konto mit allen Rechten jede dieser Funktionen einzeln, für alle oder nur für Gruppen von Personen, und mit einem Not-Aus alle zusammen aus („nur Wellness“). Dazu kommen dort Teile ohne Server-Schalter: die persönlichen Empfehlungen des Assistenten, die Einstufung von Fragebögen und seit 2026-12-22 die Einordnung des AHI und die Leitlinien-Schwelle beim Blutdruck.
- Staging hat alle Schalter an (`deploy/staging.env`, nur synthetische Daten). Die Produktion lässt sie aus.
- Paket- und Modulnamen nennen keine Krankheiten, Texte versprechen keine Behandlung. `tests/test_legal_wording.py` prüft das gegen `tests/legal_terms.txt`.
- Neue Bausteine: Die ADR-Vorlage fragt nach Zweckbestimmung, MDR-Einschätzung, neuen Empfängern und DSFA.

## Persönliche Nutzung und Assistent (2026-12-09)

Im ursprünglichen Betrieb diente kindly nur dem persönlichen Gebrauch. Der Assistent ist seit [ADR-0144](adr/0144-themen-bausteine-medizinische-module.md) frei in Rat und Entscheidung und gibt auch persönliche Empfehlungen zu Training, Ernährung, Medikamenten und Behandlung. Damit erfüllt er in der Funktion einen medizinischen Zweck; anderen bereitgestellt wäre er ein Medizinprodukt mit KI. Im eigenen, rein persönlichen Gebrauch ist das eine bewusste Entscheidung der Person. Vor jeder Öffnung für andere Personen mit echten Daten sind MDR, AI Act und Haftung zu klären.

## Der veröffentlichte Stand (2026-12-22)

kindly wird als Quelltext veröffentlicht (ADR-0193). Dieses Dokument stammt aus dem ursprünglichen Betrieb und
beschreibt auch dessen Entscheidungen. Für eine frische Installation aus dem veröffentlichten Stand gilt:

- Alle Betreiberschalter oben stehen auf „aus“.
- Auch die persönlichen Empfehlungen des Assistenten, die Einstufung von Fragebogen-Punktwerten, die Einordnung
  des AHI und die Leitlinien-Schwelle beim Blutdruck sind aus,
  bis die Verwaltung sie erlaubt (`KINDLY_MEDICAL_START_OFF`); der Assistent selbst arbeitet nur mit einem Schlüssel des Betreibers.
- Der Wortlaut der Fragebögen ASRS, HIT-6 und MIDAS liegt nicht bei.
- In welchem Rahmen sich kindly nutzen lässt, beschreibt [ueber-kindly.md](ueber-kindly.md).

## Offen

- Anwaltliche Prüfung (Fragen in `testbericht-2026-12-07/recht.md`, Abschnitt 3).
- AHI- und CPAP-Werte (R-07): Die Einordnung ist seit 2026-12-22 ein eigener Teil und lässt sich abschalten; Anzeige und Verlauf bleiben.
- Blutdruck-Messwoche (R-11): Die Leitlinien-Schwelle ist seit 2026-12-22 ein eigener Teil; ohne ihn steht nur der Mittelwert da.
