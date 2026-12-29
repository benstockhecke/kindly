# 7. Medizinische Funktionen

**Lies zuerst [kindly und das Medizinprodukterecht](../ueber-kindly.md#kindly-und-das-medizinprodukterecht).**
kindly ist nicht als Medizinprodukt bestimmt. Die Funktionen in diesem Kapitel gehen über Beschreiben hinaus. Sie sind
gebaut und erprobt, aber **nicht klinisch bewertet und von keiner Stelle geprüft**. Sie können falsch liegen.

Kurz gesagt:

- **Für dich selbst** kannst du sie auf eigene Verantwortung einschalten.
- **Für andere in einem beruflichen oder geschäftlichen Rahmen** nicht ohne Rechtsrat und nicht ohne
  Konformitätsbewertung, auch wenn du kein Geld nimmst.
- **Triff keine Entscheidung über Medikamente oder Behandlung auf dieser Grundlage.**

## Zwei Ebenen

1. **Der Server erlaubt** (Datei `.env`). Jede Funktion hat einen Schalter des Betreibers. Nach der
   Installation stehen alle auf „aus“. Steht ein Schalter auf „aus“, kann die Verwaltung die Funktion nicht
   einschalten, es sei denn, ein Konto mit allen Rechten erlaubt sie dort ausdrücklich.
2. **Die Verwaltung schaltet** (Verwaltung → Medizinische Funktionen). Jede erlaubte Funktion einzeln, für
   alle oder nur für **Gruppen** von Personen. Ein **Not-Aus** schaltet alle zusammen ab („nur Wellness“).

Zu jeder Funktion steht in der Verwaltung, was sie tut und was ohne sie bleibt.

## Die Funktionen

| Funktion | Was sie tut | Warum sie hier steht | Schalter in `.env` | Nach der Installation |
|---|---|---|---|---|
| **Assistent: persönliche Empfehlungen** | Der Assistent bezieht Leitlinien und Studien auf die eigenen Werte der Person und empfiehlt, auch zu Training, Ernährung, Medikamenten und Behandlung. Aus: Er beschreibt die Werte und informiert nur allgemein. | Persönliche Empfehlungen zu Training, Ernährung, Medikamenten und Behandlung sind Rat im Einzelfall. | – | aus |
| **Assistent: klinische Daten** | Labor, Medikamente, Atemtherapie, Stimmung, Tagebuchnotizen, Zyklus und Prostata für den Assistenten. | Der Assistent arbeitet dann mit klinischen Angaben. | `KINDLY_ASSISTANT_CLINICAL_AREAS` | aus |
| **Gemeinsame Veränderungen** | Ein Hinweis, wenn sich Schlaf, Stimmung und Anspannung zusammen verändern (mögliche Frühwarnzeichen). | Ein Hinweis auf mögliche Frühwarnzeichen liegt nahe an Überwachung und Vorhersage. | `KINDLY_MIND_EARLY_HINTS` | aus |
| **Auffällige Werte für Fachkonten** | Die Liste der Personen außerhalb ihres üblichen Bereichs und die Pfeile auf der Startseite der Fachkonten. | Fachpersonen auf auffällige Werte hinzuweisen liegt nahe an Überwachung. | `KINDLY_PRO_ALERTS` | aus |
| **Kopfschmerz: was vorher anders war** | Was an den Tagen vor Attacken anders war (Schlaf, Stress, Luftdruck, Periode). | Beschreibend, aber nahe an der Suche nach Auslösern einer Erkrankung. | `KINDLY_HEADACHE_TRIGGER_HINTS` | aus |
| **Tage mit und ohne Medikament** | Schlaf, Ruhepuls und Stimmung an Tagen mit und ohne Einnahme nebeneinander. | Tage mit und ohne Einnahme zu vergleichen liegt nahe an der Bewertung einer Therapie. | `KINDLY_MED_EFFECT_VIEWS` | aus |
| **Energie: heute vielleicht weniger** | Ein Hinweis nach einem Tag großer Belastung, wenn die Energie nach solchen Tagen schon öfter niedriger war. | Ein Rat für den heutigen Tag aus dem eigenen Verlauf. | `KINDLY_PACING_HINTS` | aus |
| **Trainingsplan anpassen** | Die Menge eines Trainingsplans wird Woche für Woche angepasst. | **Steuert eine Maßnahme.** Dient der Plan einer Behandlung, ist das nach Einschätzung des Projekts ein Medizinprodukt (Regel 11, voraussichtlich Klasse IIa), sobald es anderen bereitgestellt wird. | `KINDLY_TRAINING_ADAPT` | aus |
| **Fragebögen: Schweregrad** | Die Einstufung eines Punktwerts (z. B. „mittelgradig“ bei PHQ-9, GAD-7, EPDS). Aus: nur der Punktwert. | Gibt die veröffentlichten Stufen eines Fragebogens wieder; eine Stufe wie „mittelgradig“ liegt nahe an einer diagnostischen Aussage. | – | aus |
| **Atemtherapie: Einordnung des AHI** | Der AHI des CPAP-Geräts im Vergleich mit dem eigenen üblichen Bereich und der Satz, ab wann er als gut behandelt gilt. Aus: nur der Wert und sein Verlauf. | Zu beurteilen, wie gut ein Medizinprodukt wirkt, liegt nahe an dessen Überwachung. | – | aus |
| **Blutdruck: Schwelle der Leitlinien** | Die Schwelle der Leitlinien für Messungen zu Hause, unter dem Mittelwert der Woche. Aus: nur der Mittelwert. | Ein Mittelwert neben einer Schwelle liest sich leicht als Beurteilung. | – | aus |
| **Mit der Suchtberatung** | Baustein und Thema für Konsum und Suchtdruck zusammen mit einer Beratungsstelle. | Ein Thema, das nur zusammen mit einer Beratungsstelle gedacht ist. | `KINDLY_RECOVERY` | aus |
| **Glukose** | Baustein und Thema mit den Werten des Glukosesensors (eine Zweitanzeige). | Die Zweitanzeige von Werten eines Glukosesensors kann selbst ein Medizinprodukt sein. | `KINDLY_GLUCOSE` | aus |

Die vier Funktionen ohne eigenen Schalter bleiben aus, bis die Verwaltung sie erlaubt
(`KINDLY_MEDICAL_START_OFF=assistant_advice,questionnaire_bands,cpap_rating,pressure_threshold`).

Einige Funktionen, die nach der Installation an sind, liegen nach Einschätzung des Projekts nahe an der Grenze,
zum Beispiel der übliche Bereich für Ruhepuls und Schlaf und der Mittelwert der Blutdruck-Messwoche. Sie stehen
unter [Wo die Grenze auch im Auslieferungszustand nahe liegt](../ueber-kindly.md#was-kindly-ist-und-was-nicht).

## Weitere Schalter

| Schalter | Bedeutung |
|---|---|
| `KINDLY_LICENSED_QUESTIONNAIRES` | Fragebögen, deren Wortlaut Rechteinhabern gehört (ASRS, HIT-6, MIDAS). Ihr Wortlaut liegt dem veröffentlichten Stand **nicht** bei; der Schalter bewirkt dort nichts. |
| `KINDLY_UNCERTIFIED_MEDICAL` | Medizinische Bausteine ohne Zertifikat (unten). |

## Medizinische Bausteine

Ein Baustein kann als medizinisch gekennzeichnet sein: „Kandidat“ (gebaut, nicht zertifiziert) oder
„zertifiziert“ (mit Zertifikat und Version). Kandidaten gibt es nur, wo der Server sie mit
`KINDLY_UNCERTIFIED_MEDICAL` erlaubt. Zertifizierte Bausteine gibt es derzeit keine.

Derzeit ist kein Baustein so gekennzeichnet.

## Was nie gebaut wurde

Unabhängig von allen Schaltern gibt kindly keine Hinweise zu Insulin oder Korrekturen, warnt nicht vor
Unterzucker und sagt keine Rückfälle vorher.
