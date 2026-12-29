# ADR-0081: Muskelkater auf einer Körperkarte

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben: „Ich hätte gerne eine Funktion, um Muskelkater zu tracken.“ Auf den Vorschlag (je Muskelgruppe, Vorauswahl aus dem Training, Hinweis vor dem nächsten Training) antwortete er: „Ich möchte ein Widget haben, wo ich an einem stilisierten Körper grob die Muskeln auswählen kann.“

## Entscheidung

### Das Widget „Muskelkater“ auf der Startseite

- **Karte:** Ein stilisierter Körper von vorne und von hinten, als SVG von Hand gezeichnet. Er besteht aus einfachen Formen, ohne neue Abhängigkeit.
- **13 Muskelgruppen**, grob wie gewünscht:
  - Nacken, Schultern, Brust, Bizeps, Trizeps, Unterarme, Bauch;
  - oberer und unterer Rücken, Po;
  - Oberschenkel vorne und hinten, Waden.
  - Linke und rechte Seite zählen zusammen. Schultern und Unterarme sind auf beiden Ansichten anklickbar.
- **Bedienung:** Jedes Tippen erhöht die Stufe: kein, leicht, deutlich, stark, dann wieder kein. Die Farbe wird je Stufe kräftiger, in einem einzigen Farbton.
- **Barrierefreiheit:** Jede Muskelgruppe ist ein Knopf mit Namen und Stufe, bedienbar mit Tab und Enter. „Als Liste“ zeigt dieselben Werte als Auswahlfelder. Die Liste ist das eigentliche Formular und funktioniert auch ohne JavaScript, die Karte spiegelt sie nur.
- **Gestern trainiert:** Muskelgruppen aus Hevy-Trainings des Vortags sind gestrichelt umrandet. Grundlage ist die Hauptmuskelgruppe jeder Übungsvorlage, die Hevy liefert. Nebenmuskeln bleiben außen vor, sie bringen selten Muskelkater.
- **Wo es erscheint:** Bei gewähltem Modul „Training“ steht es auf neuen Startseiten. Alle anderen fügen es über „Seite anordnen“ → „+ Widget“ hinzu.

### Gespeichert als eigene Einträge

- **Werte:** Je Muskelgruppe ein Wert `kindly:soreness.<gruppe>` (0–3) im Bereich Training. Dazu `kindly:soreness.max`, der stärkste des Tages. So zählt auch „heute kein Muskelkater“ (0) und lässt sich auswerten.
- **Mehrmals am Tag:** Der Eintrag wird über `health.own` gespeichert wie jeder eigene Wert. Das Widget zeigt den zuletzt gespeicherten Stand des Tages, man kann ihn ändern.
- **Nicht auf der Seite der eigenen Einträge:** Dort wären es 14 zusätzliche Felder. Die Karte ist der Ort dafür.
- **Teilen:** Die Werte gehören zum Bereich Training, nicht zu „Schmerzen“ (ADR-0054). Wer Schmerzen mit der Physiotherapie teilt, teilt damit nicht sein Training.

### Skala 0–3 statt 0–10

- **Bedienung:** Auf einer Karte zum Antippen sind vier Stufen schnell erfasst. Eine Skala bis 10 bräuchte einen Regler je Muskel.
- **Genauigkeit:** Für „grob“ reicht das. Verläufe und Zusammenhänge mit Trainings bleiben auswertbar.

## Alternativen

- **Körperkarte als Bild mit Klickflächen:** Darstellung und Dunkelmodus wären schwerer anzupassen. SVG-Formen lassen sich direkt einfärben.
- **Eine Gesamtzahl pro Tag:** schneller, aber nicht danach auswertbar, welches Training was auslöst. Verworfen.
- **Feinere Muskeln** (z. B. vordere und hintere Schulter): nicht „grob“. Mehr Gruppen machen die Flächen auf dem Handy zu klein.

## Konsequenzen

- **Spätere Schritte:**
  - Hinweis vor dem nächsten Training einer Muskelgruppe mit starkem Muskelkater;
  - Auswertung „Training → Muskelkater nach 1–2 Tagen“ und Erholungsdauer je Gruppe;
  - Markierung „gestern trainiert“ auch aus Garmin, dort aber nur grob über die Sportart.
- **Bestehende Startseiten** bekommen das Widget nicht automatisch. Man fügt es über „Seite anordnen“ → „+ Widget“ hinzu.
