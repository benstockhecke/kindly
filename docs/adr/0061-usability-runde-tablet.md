# ADR-0061: Usability-Runde nach dem Tablet-Test

- Status: Angenommen
- Datum: 2026-12-04

## Kontext

Ben hat kindly auf dem Tablet getestet. Seine Rückmeldungen:

- Die Kopfzeile bricht in drei Zeilen um und wirkt unprofessionell.
- „Hilfe in der Krise“ gehört nur zu Menschen, deren Module auf psychische Krisen hindeuten.
- „Jemanden begleiten“ passt nicht zur Trennung von Personen und Fachrollen.
- Pakete sollen sich auch abwählen lassen.
- Bei Skills soll aus Erfahrung ein eigener Skillkoffer entstehen.
- „Zusammenführen“ bei Nächten ist missverständlich, etwa als „Garmin und ResMed zusammenführen“.
- Der Selbstversuch ist unübersichtlich.
- Grundsatz: Usability immer mitdenken.

## Entscheidung

**Kopfzeile**
- Sie bleibt immer einzeilig.
- Unter 75rem (1200 px) stehen Krisen-Link und Profil nur als Icon da, mit Tooltip.
- Unter 60rem (Tablet hochkant) gibt es wie in Apps die untere Leiste.
- „Hilfen“ hat ein eigenes Icon (Herz mit Hand). Den Rettungsring trägt nur noch der Krisen-Link.

**Krisen-Link**
- Er steht in der Kopfzeile, wenn der Krisenplan an ist und zusätzlich eines davon gilt:
  - Skills, Aktivitäten oder Frühwarnzeichen sind an (Module der Pakete Depression bzw. Anspannung);
  - die Person hat einen Krisenplan geschrieben.
- Tagebuch oder Fragebögen allein reichen nicht.
- Sonst findet man den Krisenplan unter „Hilfen“.

**Paket „Unterstützung erhalten“**
- Es ersetzt „Jemanden begleiten“: Aufgaben und Vorschläge aus der Behandlung, Medikamente, Mitbringbogen und Notfallpass.
- Bestehende Empfehlungen werden mitgezogen (careplan 0004).

**Pakete abwählen**
- Jede Paketkarte zeigt, welche Module an sind: alle, n von m oder keine.
- „Ausschalten“ schaltet alle Module des Pakets aus.
- Vorher fragt kindly nach, nennt die Module und die Pakete, die danach unvollständig sind.
- Module, die andere eingeschaltete Module brauchen (z. B. Tagebuch für Skills), bleiben an. Die Meldung sagt das.

**Skillkoffer**
- Das Tagebuch fragt schon, welche Skills genutzt wurden und ob sie geholfen haben. kindly zählt das je Skill über zwölf Monate.
- Vorschlag „In den Koffer“: Ein Skill hat mindestens zweimal geholfen, der Mittelwert ist mindestens „etwas“.
- Hinweis „hilft selten“: Ein Skill im Koffer hat bei mindestens drei Bewertungen fast nie geholfen.
- Die Person entscheidet und kann Skills jederzeit hineinlegen oder herausnehmen.
- Bei mehreren Skills auf einmal zählt die Bewertung für jeden. Das ist eine Näherung und steht so auf der Seite.
- Die Seite ist nach Bedeutung geordnet:
  1. Hinweise aus der Erfahrung;
  2. der Koffer;
  3. alle Skills, aufklappbar je Stufe;
  4. die Grenzen der Anspannungsstufen, eingeklappt.
- Im Tagebuch stehen die Koffer-Skills zuerst. Der Hinweis bei hoher Anspannung nennt die Koffer-Skills.

**Nächte und Trainings korrigieren**
- Statt Ankreuzen über mehrere Tage gibt es je Karte ein leises „Korrigieren“.
  - „Mit dem Eintrag davor als eins zählen“: nur, wenn der Eintrag kurz davor endete (Schlaf bis 4 h, Training bis 2 h Abstand). Die Schaltfläche nennt Datum und Uhrzeit.
  - „Herausnehmen“ für Aufzeichnungen, die nicht dazugehören.
- Die Nachtseite zeigt zuerst 14 Nächte, weitere auf Wunsch.

**Selbstversuch**
- Angeboten werden nur Werte mit Daten aus den letzten 120 Tagen.
- Häufige Werte erscheinen als Chips, ohne Klammerzusatz.
- Alle übrigen stehen in zwei Auswahllisten, nach Bereichen gruppiert. Das Ziel-Formular nutzt dieselbe Gruppierung.
- Mehr als vier Werte lehnt kindly mit Begründung ab (zufällige Unterschiede).

## Konsequenzen

- Accounts, bei denen alle Module an sind, sehen den Krisen-Link weiterhin. Ausschalten geht über Module oder Pakete.
- Die Zuordnung von Skills zu ihrer Wirkung bleibt eine Näherung, solange das Tagebuch nur eine Bewertung je Eintrag kennt.
