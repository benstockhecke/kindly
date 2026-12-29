# ADR-0068: Lebensmitte (40–60) und Pakete nach Lebensbereichen

- Status: Angenommen
- Datum: 2026-12-05

## Kontext

Ben wollte wissen, was Menschen zwischen 40 und 60 gesundheitlich am meisten beschäftigt und wie kindly das aufgreifen kann.

Die Recherche ergab vor allem diese Themen:
- Bluthochdruck: rund 35–37 % der 45- bis 64-Jährigen haben einen ärztlich festgestellten Bluthochdruck.
- Rücken und Gelenke;
- psychische Belastung: inzwischen Platz 2 der Fehltage;
- Schlafstörungen: etwa ein Drittel der Erwachsenen;
- Diabetes: 9,8 % der 50- bis 59-Jährigen;
- Wechseljahre;
- Männergesundheit: Prostata und Erektion;
- die Pflege der Eltern;
- Vorsorge.

Mit diesen Themen wären es über zwanzig Pakete, und die Paketseite war schon jetzt 4.500 px lang.

Ben: „Setze alles um wie von dir empfohlen, kleinere Entscheidungen treffe nach bestem Wissen selber.“

## Entscheidung

### Vier neue Bausteine (App `selfcare`)

1. **Vorsorge** (Modul `checkups`, Paket „Vorsorge“):
   - Was die gesetzliche Krankenkasse im Alter der Person bezahlt, Stand G-BA 2025: Check-up ab 35 alle drei Jahre, Hautkrebs-Screening, Zahnarzt, Darmspiegelung bzw. Stuhltest ab 50 (seit April 2025 auch für Frauen ab 50), Gebärmutterhals, Brust, Mammographie 50–75, Prostata ab 45, Bauchschlagader ab 65; dazu die Impfungen Tetanus, Grippe, Gürtelrose und Pneumokokken.
   - Je Untersuchung: „erledigt am“, der Zustand (fällig / bald / nächste im …) und „In den Kalender“.
   - kindly speichert kein Geschlecht (ADR-0040). Die Untersuchungen für Frauen erscheinen bei Frauengesundheit, die für Männer bei Männergesundheit, sonst beide mit Kennzeichnung.
   - Das Alter kommt aus dem Geburtsjahr im Profil. Fehlt es, fragt die Seite danach.
2. **Blutdruck** (Modul `bloodpressure`, Paket „Blutdruck“):
   - Die Messwoche nach der Hochdruckliga: sieben Tage, morgens und abends je zwei Messungen. Der erste Tag zählt nicht, danach gilt der Mittelwert.
   - Die Werte sind eigene Einträge im Bereich Vitalwerte und erscheinen damit überall, wo Blutdruck vorkommt.
   - Die Leitlinien-Schwelle 135/85 steht als allgemeiner Hinweis da, ohne Bewertung der eigenen Werte.
3. **Männergesundheit 40+** (Modul `men`, Paket „Männergesundheit 40+“, neuer Freigabebereich „Männergesundheit“):
   - Erfasst werden nächtliches Wasserlassen, Beschwerden beim Wasserlassen, Energie und, eingeklappt mit „nur für dich“, Lust und Erektion.
   - Die Seite zeigt die letzten vier Wochen und einen Hinweis auf die Prostatauntersuchung ab 45.
   - Den IPSS-Fragebogen gibt es noch nicht, er wartet auf die Lizenzprüfung.
4. **Besser schlafen** (Modul `sleepcare`, Paket „Besser schlafen“):
   - Ein Schlaftagebuch (ins Bett, Einschlafdauer, wach in der Nacht, aufgewacht, aufgestanden, Qualität). Daraus berechnet kindly Schlafeffizienz, Schlafzeit und die Regelmäßigkeit des Aufstehens.
   - Die Schritte der KVT-I zum Selbst-Ausprobieren. Die Schlafrestriktion, also die Zeit im Bett bewusst zu verkürzen, wird ausdrücklich nur mit Fachperson empfohlen, mit Warnhinweisen.

Alle vier stehen in „Meine Themen“ und, wo es passt, unter „+ Eintragen“. Bei eingeschaltetem Blutdruck-Modul ersetzt die Messseite die allgemeine Blutdruck-Eingabe.

### Pakete nach Lebensbereichen

- **Sieben Lebensbereiche** gliedern die Pakete: Kopf und Gefühle · Herz und Stoffwechsel · Rücken, Gelenke und Schmerz · Schlaf und Erholung · Lebensphasen · Vorsorge und Behandlung · Aktiv und neugierig. Jeder Bereich ist eingeklappt und zeigt im Kopf seine Pakete und wie viele davon an sind. „Einstieg“ steht davor.
- **Zwei Reiter** auf der Seite „Module und Pakete“: Pakete | Einzelne Module. Bei den einzelnen Modulen steht, in welchen Paketen sie stecken.
- **Geführter Einstieg** „Was beschäftigt dich gerade?“:
  - 13 Anliegen und das Alter (unter 40 / 40 bis 60 / über 60).
  - Daraus schlägt kindly höchstens vier Pakete vor, ab 40 immer auch die Vorsorge.
  - Für neue Konten ist er aufgeklappt.
  - Nichts davon wird gespeichert, es ist eine reine Abfrage.
- **Meine Themen** folgt derselben Reihenfolge.
- **Selbstversuche nach Ziel:** Besser schlafen · Ruhiger werden · Blutdruck · Gewicht · Weniger Beschwerden. Ein Selbstversuch kann zu mehreren Modulen und Zielen gehören, zum Beispiel „Kein Alkohol am Abend“. Neu sind:
  - Weniger Salz;
  - Zwei Tage pro Woche ohne Alkohol;
  - Jeden Tag zur selben Zeit aufstehen;
  - Das Bett nur zum Schlafen;
  - Wenig trinken vor dem Schlafen.

### Kleinere Entscheidungen

- „Pflegende Angehörige“, „Rücken und Gelenke“, „Stoffwechsel“ und „Alkohol“ sind noch keine eigenen Pakete. „Für andere da sein“ erscheint erst, wenn es ein Paket dafür gibt.
- **„Erledigte Vorsorge“ wird nie geteilt**, ohne Freigabebereich.
- **Schlaftagebuch-Werte** gehören zum Bereich Schlaf, stehen aber nicht im allgemeinen Formular „Werte eintragen“.
- **Gefundener Fehler:** Die Übersetzung „May“ → „Darf“ (Freigabekarte) überschrieb in allen Datumsangaben den Monat Mai. Sie hat jetzt den Kontext „permission“.

## Alternativen

- **Risikorechner** (FINDRISK, Herz-Kreislauf-Risiko): Sie berühren die Medizinprodukt-Frage, deshalb vorerst nicht.
- **Geschlecht im Profil speichern:** Das widerspräche ADR-0040. Die Vorsorge kommt auch ohne aus.
- **Module einklappen statt eigener Reiter:** Dann stünden sie schwer auffindbar unter zwanzig Paketen.

## Konsequenzen

- Vor der Kommerzialisierung prüfen:
  - die IPSS- und FINDRISK-Lizenzen;
  - die Vorsorge-Liste, wenn der G-BA Richtlinien ändert (in `selfcare/checkups.py` gepflegt);
  - ein fachliches Gegenlesen der Texte.
- Der offene Punkt „Onboarding-Assistent“ ist mit dem geführten Einstieg erledigt.
