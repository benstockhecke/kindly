# ADR-0041: Psychische Gesundheit – Tagebuch, Themen als Module, Fragen als Objekte

- Status: Angenommen
- Datum: 2026-12-04
- Baut auf: [ADR-0007](0007-gemeinsames-datenmodell.md) (alles über Rohdaten), [ADR-0030](0030-quellenmodule-abschalten-reihenfolge.md) (Module), [ADR-0033](0033-kontoarten-und-freigabewege.md) (Freigaben), [ADR-0040](0040-manuelle-eingaben-profil-offizieller-name.md) (eigene Eingaben)
- Ersetzt: [ADR-0018](0018-tagebuch-eigene-angaben.md) (zurückgenommen, weil es damals zu früh war)

## Kontext

Ben möchte neben der körperlichen die psychische Gesundheit als zweiten großen Bereich:
- allgemein, etwa ein einfaches Stimmungstagebuch;
- spezifisch, etwa ein Anspannungstagebuch nach DBT.

Themen wie Depression oder Borderline wählt jede Person selbst aus, wie die Quellen. Fragebögen (WHO-5, PHQ-9, GAD-7) kommen später.

Später soll ein KI-Assistent für Selbstfürsorge dazukommen, den die Person freiwillig einschaltet. Er soll gezielt Fragen stellen können, etwa beim täglichen Check-in oder Check-out, und Notizen lesen können.

Als Vorbilder dienten Day One und Journiv:
- **Day One:** einfaches Schreiben, Vorlagen, Rückblick „An diesem Tag“. Eine Stimmungsskala hat es nicht.
- **Journiv:** „Moment“ als Grundeintrag mit Stimmung, Aktivitäten und optionalem Text. Lizenz PolyForm Noncommercial; wir übernehmen nur Ideen, keinen Code.

### Forschung (Stand 12/2026; meist aus Zusammenfassungen, nicht aus Volltexten)

- **Stimmung beobachten:** kleiner Nutzen über mehr Gefühlsbewusstsein ([Kauer 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3414872)); Studienlage schwach, im Mittel kein Schaden belegt.
- **Mehrmals täglich und Tagesrückblick:**
  - Der Abendrückblick bewertet negative Gefühle stärker, trennt gute und schlechte Tage aber trotzdem ([Neubauer 2020](https://www.pedocs.de/volltexte/2021/22888/pdf/JPSP_2020_1_Neubauer_et_al_How_was_your_day_A.pdf)).
  - Belastung entsteht durch lange Abfragen, nicht durch häufige ([Metaanalyse 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC9999286), [Eisele 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9374628)).
- **Einzelwert und zweite Achse:** Ein einzelner Stimmungswert ist ausreichend gültig ([Song 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10248304)). Eine zweite Achse (Energie bzw. Aktivierung) trennt „ruhig“ von „angespannt“.
- **Regler:** 0–100 leicht besser als 7 Stufen ([Haslbeck 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12222338/)). Ein voreingestellter Wert verzerrt.
- **Gefühle benennen:** dämpft sie ([Lieberman 2007](https://pubmed.ncbi.nlm.nih.gov/17576282/)). Dass Apps die Unterscheidung von Gefühlen verbessern, ist nicht belegt.
- **Aktivitäten:** Verhaltensaktivierung ist gut belegt (SMD −0,74, [Ekers 2014](https://pubmed.ncbi.nlm.nih.gov/24936656/)). Schlagwörter allein sind nur für Auswertungen nützlich.
- **Freies Schreiben und Dankbarkeit:** kleine Effekte ([Frattaroli 2006](https://pubmed.ncbi.nlm.nih.gov/17073523/), [Cregg 2021](https://link.springer.com/article/10.1007/s10902-020-00236-6)).
- **Fragen nach Suizidgedanken:** erhöhen das Risiko im Mittel nicht ([Coppersmith](https://nocklab.fas.harvard.edu/resource/effect-frequent-assessment-suicidal-thinking-its-incidence-and-severity-high-resolution)). Einzelne empfinden sie aber als auslösend ([Kivelä 2024](https://journals.sagepub.com/doi/10.1177/10731911231216053)). Viele Apps nennen falsche Notrufnummern ([Martinengo 2019](https://bmcmedicine.biomedcentral.com/track/pdf/10.1186/s12916-019-1461-z)).
- **Serien und Erinnerungen:** Nutzen von Serienzählern nicht belegt, Druck plausibel. Erinnerungen wirken gemischt bis leicht positiv.

## Entscheidung

1. **Hauptmenü „Tagebuch“** (`/diary/`, App `mind`), nur für persönliche Konten.
   - **Momentaufnahme**, jederzeit und beliebig oft:
     - zwei Regler 0–100, Stimmung und Energie;
     - aufklappbar: Gefühle benennen (Wortliste in vier Gruppen nach angenehm/unangenehm × lebhaft/ruhig), „Was war los?“ (Schlagwörter), Notiz, anderer Zeitpunkt zum Nachtragen.
   - **Rückblick auf den Tag**, einmal pro Tag (erneutes Speichern ersetzt ihn):
     - Regler „Tag insgesamt“ und „erholt aufgewacht“;
     - „Was hat dir heute gutgetan?“ und eine Notiz.
     - Ab 18 Uhr ist er aufgeklappt.
   - **Liste der letzten zwei Wochen** mit Löschen.
   - **Hilfe-Hinweis** unten: Telefonseelsorge 0800 111 0 111 / 0800 111 0 222, Notruf 112. Dazu der Satz, dass niemand mitliest.
2. **Regler ohne Startwert:** Ein Regler zählt nur, wenn die Person ihn berührt hat; „keine Angabe“ nimmt das zurück. Technisch ein verstecktes Feld je Regler (`diary.js`). Eine Lücke bleibt eine Lücke.
3. **Themen als Module** (`mind/topics.py`):
   - Ein Thema bringt eigene Fragen, später Werkzeuge und Fragebögen.
   - „Befinden“ ist die immer aktive Grundlage. Die Seite „Themen“ zeigt die Themen.
   - Ein- und Ausschalten mit gespeicherter Auswahl kommt mit dem ersten weiteren Thema (Depression oder DBT). Anspannung (0–100) gehört dann ins DBT-Thema.
4. **Fragen sind Objekte:**
   - Jede Frage hat Schlüssel, Version, Text, Antwortart (Regler oder Text), Zeitpunkt (Moment oder Tag) und, bei Reglern, den Katalogwert.
   - Jede Antwort speichert Schlüssel, Version, Fragetext und Herkunft (`topic:general`, später `assistant:<modell>`). So bleiben geänderte Fragen und Fragen eines späteren Assistenten lesbar und zuordenbar.
5. **Speicherung über die Rohdaten** (Quelle „kindly“, ADR-0007):
   - **Werte:** Datenart je Thema (`mind_general`, Bereich „Befinden“); die Regler werden Katalogwerte (`kindly:mind.mood`, `.energy`, `.day`, `.rested`). Mehrere Momente am Tag ergeben in Auswertungen den Tagesmittelwert.
   - **Notizen und Textantworten** liegen in einem eigenen Datensatz (`mind_note`) **ohne Bereich**: Sie lassen sich nicht teilen, auch nicht mit „Befinden“.
6. **Notizen verschlüsselt, aber für den Server lesbar** (`mind/notes.py`):
   - ChaCha20-Poly1305 mit eigenem Schlüssel (`note_key`), gebunden an Pseudonym und Eintrag. Ein kopierter Geheimtext lässt sich nicht entschlüsseln.
   - Web-Prozess und Worker haben den Schlüssel. Der Worker braucht ihn, weil nur er ins Internet darf und so ein späterer Assistent dort laufen wird.
   - Bewusst keine Ende-zu-Ende-Verschlüsselung, damit ein Assistent Notizen lesen kann, wenn die Person es erlaubt.
   - Der Datenexport enthält die Notizen im Klartext.
7. **Freigaben:** neuer Bereich „Befinden“, von der Rolle „Therapie“ vorgeschlagen. Empfänger sehen nur die Werte.
8. **Startseite:** Widget „Wie geht es dir?“ mit den beiden Reglern.
9. **Bewusst nicht jetzt:**
   - Serienzähler (auch später nicht);
   - Erinnerungen (eigener Schritt; kindly verschickt bisher nichts);
   - Rückblick „An diesem Tag“ (nur auf Wunsch, vorher aus);
   - Fragebögen;
   - KI-Assistent.

## Später: KI-Assistent

- Er wird ein **Freigabe-Empfänger als Dienstkonto**: Die Person gibt Bereiche frei und entscheidet, ob er Notizen lesen darf. Das ist widerrufbar und erscheint unter „zuletzt angesehen“.
- Er läuft im Worker. Anbieter:
  - Claude über das offizielle SDK, mit API-Schlüssel aus der Console; ein Pro-Abo enthält keinen.
  - oder ein Modell mit OpenAI-kompatibler Schnittstelle (Ollama, vLLM, RunPod).
- Seine Fragen speichern sich als Antworten mit Herkunft `assistant:<modell>`. Was er selbst schreibt, ist gekennzeichnet und vermischt sich nie mit eigenen Angaben.
- Vorher nötig:
  - eigene ADR;
  - Einwilligung;
  - Auftragsverarbeitung und Datenschutzerklärung für weitere Nutzer;
  - Umgang mit Krisenhinweisen.

## Alternativen

- **Feste Stufen (1–5):** einfacher, ohne JavaScript. Aber leicht schlechter und mit Startwert-Problem.
- **Ende-zu-Ende-Verschlüsselung der Notizen** (wie Day One): stärkster Schutz. Ohne Schlüssel sind die Notizen aber verloren, und kein Assistent kann sie lesen.
- **Notizen im selben Datensatz wie die Werte:** einfacher, aber dann gingen sie mit „Befinden“ an Freigaben.
- **Eigene Tabellen statt Rohdaten:** würde Freigaben, Löschung, Export und Zeilenschutz neu bauen.

## Konsequenzen

- **Neues Geheimnis `note_key`** für web, worker und test. `secrets-init` legt es beim nächsten Start an. Geht es verloren, sind die Notizen nicht mehr lesbar; es muss in die Datensicherung der Geheimnisse.
- **Der Hilfe-Hinweis** braucht regelmäßige Prüfung der Nummern.
- **Ohne JavaScript** lassen sich die Regler nicht setzen; Notizen, Gefühle und Schlagwörter gehen trotzdem.

## Nachtrag 2026-12-21: Unruhe als eigener Regler

Für Langeweile mit Bewegungsdrang passte kein Regler: „Anspannung“ hatte bei 45 und 55 die Beispiele „unruhig“ und „kaum stillsitzen“, „Energie“ bei 95 „fast unruhig“.

- **Neu:** Regler „Unruhe“ (`general.restless`, Wert `kindly:mind.restless`) in Wohlbefinden. Er misst den Bewegungsdrang, von „ruhig, sitze gern still“ bis „kann nicht stillsitzen, muss mich bewegen“, mit eigenen Beispielen je Schritt (`mind/anchors.py: RESTLESS`, neutrale Farben).
- **Anspannung** misst das innere Erleben. Die Beispiele zu Bewegung sind ersetzt (45: „innerer Druck baut sich auf“, 55: „starker innerer Druck · Bauch oder Brust eng“). Die Skala selbst bleibt, die bisherigen Werte bleiben vergleichbar.
- **Energie:** 85 „will loslegen“, 95 „fast zu viel Energie“.
- **Langeweile** bleibt das Gefühl „gelangweilt“. Beispiel: Unruhe hoch, Anspannung nach innerem Druck, dazu „gelangweilt“.
- **Assistent:** Er bekommt die Unterscheidung als Arbeitsdefinition von kindly, ausdrücklich nicht als Forschungsbefund (`assistant/prompt.py`). Eine Leitlinie oder Übersichtsarbeit dazu ist uns nicht bekannt. Genannte Studien sind nicht geprüft und stehen nirgends in kindly.

