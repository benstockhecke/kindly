# ADR-0042: Themen „Anspannung und Gefühle“ und „Antrieb und Stimmung“, Krisenplan, Wochenkarte (Entwurf)

- Status: Entwurf zur Ansicht (Ben schaut ihn an, bevor er gilt)
- Datum: 2026-12-04
- Baut auf: [ADR-0041](0041-psychische-gesundheit-tagebuch-themen.md)

## Kontext

Es soll zwei Themen-Module geben, Depression und Borderline, mit Hilfsmitteln nach Stand der Forschung, dazu Werte, die für Psychotherapeutinnen und Psychotherapeuten interessant sind.

## Forschung (Stand 12/2026)

Die Zahlen stammen meist aus Abstracts und Zusammenfassungen, nicht aus Volltexten. Die NVL-Aussagen stammen aus der Kurzfassung 3.1; vor der Entscheidung gegen Version 3.2 prüfen.

**Allgemein**
- **Kein Ersatz für Therapie:** Die NVL Depression sieht Internet- und App-Programme nur eingebettet in eine Behandlung und therapeutisch begleitet. Wer Behandlung oder Diagnose verspricht, fällt unter das Medizinprodukterecht (MDR). kindly bleibt deshalb Selbsthilfe zur Begleitung, ohne Heilversprechen.
- **Dranbleiben ist das Hauptproblem:** Nach 15 Tagen nutzen im Median nur 3,9 % eine Mental-Health-App noch ([Baumel 2019](https://www.jmir.org/2019/9/e14567)). Ermutigung senkt Abbrüche ([Furukawa 2021](https://eprints.whiterose.ac.uk/id/eprint/173776/)).
- **Sicherheitspläne:** weniger suizidale Handlungen, aber nicht weniger Suizidgedanken ([Nuij 2021](https://www.doi.org/10.1192/bjp.2021.50), [Stanley 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6142908)).
  - Die Vorlage von Stanley und Brown ist urheberrechtlich geschützt; wir nutzen nur die allgemeinen Bausteine in eigenen Worten.
  - NICE rät von Risiko-Scores ab ([NG225](https://nice.org.uk/guidance/ng225)).

**Depression**
- **Verhaltensaktivierung** ist der am besten belegte Baustein:
  - SMD −0,74 ([Ekers 2014](https://pubmed.ncbi.nlm.nih.gov/24936656/));
  - in der Analyse der Einzelbausteine der wirksamste (Furukawa 2021);
  - wirksam auch in RESiLIENT.
- **Entspannung** ging in derselben Analyse eher mit schlechteren Werten einher; darum kein Kernwerkzeug bei Depression.
- **Bewegung:** Gehen oder Joggen g≈−0,62 ([Noetel 2024](https://www.bmj.com/content/bmj/384/bmj-2023-075847.full.pdf)).

**Borderline**
- **DBT** wirkt mit geringer Sicherheit ([Cochrane 2020](https://pubmed.ncbi.nlm.nih.gov/32368793/)).
- **Der Mechanismus ist das Anwenden von Skills** ([Neacsiu 2010](https://pubmed.ncbi.nlm.nih.gov/20579633/), [Barnicot 2016](https://openaccess.city.ac.uk/21712)).
- **Apps** helfen bisher nicht bei der Borderline-Schwere, nur wenig bei Suizidgedanken ([Lindsay 2024](https://jmir.org/2024/1/e54941)); sie taugen also nur als Begleiter.
- **Anspannung** steigt bei Borderline häufiger, schneller und länger ([Stiglmayr 2005](https://scilit.com/publications/0074a68b0f33fdc70d382b1ef412d141)).
  - Die Grenze 70 stammt aus der deutschen Praxis (Bohus) und ist nicht belegt.
- **Langsames Atmen** (etwa 6 pro Minute) hebt die Herzfrequenzvariabilität ([Laborde 2022](https://eprints.bournemouth.ac.uk/38169/)).
- **Kälte** wirkt nur während der Anwendung; Gegenanzeigen sind Herzerkrankungen und Essstörungen.
- **Häufiges Abfragen** kann bei mehr Borderline-Zügen die Stimmung verschlechtern ([Kivelä 2023](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11292966/)).
- **Rechte:** Linehans Handouts (Guilford) und die Bohus-Materialien sind geschützt. „DBT“ ist möglicherweise eine Marke (nicht geprüft).

## Entscheidung (Entwurf)

1. **Themen zum Einschalten** (gespeichert in `mind_settings`, Zeilenschutz, nie geteilt). Namen nach dem Anliegen, ohne Diagnose und ohne „DBT“ im Namen.
2. **„Anspannung und Gefühle“**:
   - Einschalten nur mit Bestätigung, dass es nach Drang fragt und niemand mitliest.
   - **Momentaufnahme:** Regler „Anspannung 0–100“, genutzte Skills und „Haben sie geholfen? nein / etwas / deutlich“.
   - **Tagesrückblick:** „höchste Anspannung“, Drang 0–5 (selbst schaden, nicht mehr leben wollen, Alkohol/Drogen), „selbst verletzt? ja/nein“, Skills.
   - **Meine Skills:** elf Skills in drei Anspannungsbereichen, in eigenen Worten und mit Warnhinweisen. Grenzen voreingestellt auf 40/70 und änderbar; eigene Skills lassen sich hinzufügen, vorhandene entfernen.
   - **Atemübung:** ein Kreis, 6 Atemzüge pro Minute, reines CSS.
   - **Hinweise, nie Blockaden oder Alarme:**
     - hohe Anspannung: die eigenen Skills für diesen Bereich;
     - Drang ab 4, Gedanken an den Tod ab 3 oder Selbstverletzung: Hilfe-Nummern und Krisenplan.
3. **„Antrieb und Stimmung“** (Verhaltensaktivierung):
   - Aktivität planen (Tag, optional Lebensbereich), danach „erledigt“ mit Freude und Erfolgsgefühl 0–10 oder „hat nicht geklappt“.
   - Titel sind Freitext und deshalb verschlüsselt; die Werte nicht.
   - Ein Ändern ersetzt den Rohdatensatz, denn die Weboberfläche ändert Rohdaten nie.
4. **Krisenplan** für alle, nicht an ein Thema gebunden:
   - sieben Abschnitte (Warnzeichen, selbst beruhigen, Ablenkung, Menschen, Fachleute, Umgebung sicher machen, wofür es sich lohnt);
   - feste Nummern: Telefonseelsorge 0800 111 0 111 / 0800 111 0 222 / 116 123, ärztlicher Bereitschaftsdienst 116 117, Notruf 112;
   - verschlüsselt und druckbar.
5. **Drang und Selbstverletzung** sind ein eigener Freigabe-Bereich „Drang und Selbstverletzung“ (Datenart `mind_urges`). Keine Rolle schlägt ihn vor; man wählt ihn einzeln.
6. **Wochenkarte**, auch für Therapeutinnen und Therapeuten:
   - **Zeilen:** Stimmung und Energie (Mittel), höchste Anspannung, genutzte Skills, ob sie halfen, Drang und Selbstverletzung (nur mit eigenem Bereich), Aktivitäten geplant und erledigt, Freude, Erfolgsgefühl, Tag insgesamt, erholt aufgewacht, dazu Schlafdauer und Schritte aus den Quellen.
   - **Zusammenfassung:** Stimmung, **Schwankung zwischen Einträgen** (mittlere absolute Veränderung, das übliche Maß für affektive Instabilität), Tage mit Einträgen, Zahl der Momentaufnahmen.
   - Sie entsteht nur aus Werten, nie aus Notizen. Wer „Befinden“ freigegeben bekommt, sieht sie in der Personenansicht.

## Bewusst nicht im Entwurf

- Erinnerungen und Ermutigungen (Versandweg offen);
- Gedankenprotokoll, Problemlösen, Verhaltensanalyse;
- persönliche Zusammenhänge („an Tagen mit … war deine Stimmung …“);
- Fragebögen;
- Erinnerungen an Fragen zu Suizidgedanken oder Selbstverletzung (gar nicht vorgesehen).

## Nachtrag: ruhigere Gestaltung (Bens Rückmeldung)

Die erste Fassung war zu dicht: lange Liste, viele offene Bereiche, Nullwerte. Jetzt:

- **Reiter im Tagebuch** (Heute, Kalender, Wochenkarte, Skills, Aktivitäten, Krisenplan, Themen), immer an derselben Stelle. Die Atemübung ist über „Skills“ erreichbar.
- **„Heute“** zeigt:
  - nur die Regler und vier zugeklappte Ergänzungen in einer Zeile;
  - die Einträge von heute;
  - den Rückblick als zugeklappte Karte, die sagt, ob er erledigt ist.
  - Drang steht im Rückblick ebenfalls zugeklappt.
- **„Kalender“** übernimmt die Struktur des Monatskalenders (ADR-0028), mit Werten statt Farben:
  - je Tag Stimmung, Energie, höchste Anspannung;
  - wie viele Momente, ob ein Rückblick existiert, ✎ für Notizen.
  - Ein Klick öffnet den Tag mit allen Einträgen.
- **Drang:** Nullwerte erscheinen nicht als Zeilen, sondern einmal als „kein Drang“.
- **Leitlinie für kindly**, einen ruhigen Ort:
  - wenig auf einmal, Details erst auf Wunsch;
  - Lücken sind keine Fehler;
  - keine Wertung durch Farben.
