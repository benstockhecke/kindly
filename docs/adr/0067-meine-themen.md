# ADR-0067: Meine Themen und selbstverständliche Zusammenhänge

- Status: Angenommen
- Datum: 2026-12-05

## Kontext

Ben hat sich eine Nutzerin vorgestellt, die gerade mit ihren Wechseljahren kämpft. Die Startseite anzupassen ist ihr vielleicht zu aufwendig. Sie möchte unten einen Menüpunkt „Meine Themen“ und darin für jedes ihrer Themen eine eigene Seite.

Außerdem zeigte die Analyse „Trainingstag → mehr getrunken“ als Zusammenhang. Das ist trivial. Gefiltert wurden bisher nur Zusammenhänge, die aus der Messung selbst entstehen („erwartbar“, ADR-0059 bzw. `analysis/features.py`), nicht solche aus dem Alltag.

## Entscheidung

### Meine Themen

Ben: „Mach so, entscheide offene Punkte selbst.“

**Menü:**
- Unten steht jetzt **Heute · Meine Themen · Eintragen · Verlauf · Mehr**.
- „Meine Themen“ ersetzt den bisherigen Ort „Hilfen“.
- „Plan“ steht jetzt unter „Mehr“. Am Desktop bleibt es oben im Menü.

**Welche Themen es gibt:** Jede Lebenslage aus den Paketen ist ein Thema:
- Niedergeschlagenheit, Anspannung, Stress, Wechseljahre, Zyklus und Schwangerschaft, Schmerz;
- Schlaf, Training, Gewicht, Behandlung.

Ein Thema erscheint, sobald sein eigenes Modul an ist. Schlaf, Training, Gewicht und Behandlung haben kein eigenes Modul, weil ihre Module in vielen Paketen stecken. Sie erscheinen erst, wenn ihr ganzes Paket an ist.

Ein Sonderfall: Ist das Wechseljahre-Modul an, verschwindet „Zyklus und Schwangerschaft“, denn beide teilen sich eine Seite.

**Die Seite „Meine Themen“:**
- Bei genau einem Thema öffnet sie direkt dessen Seite.
- Bei mehreren zeigt sie eine Auswahl.
- Ohne Thema verweist sie auf die Pakete.
- Auf der Themenseite gibt es dann einen Reiter je Thema und zusätzlich den Krisenplan, wenn er an ist.

**Themenseiten:**
- Stress und Wechseljahre bzw. Zyklus haben schon eine eigene Seite („Mein Stress“, die Frauenseite) und führen direkt dorthin. Die Frauenseite heißt jetzt je nach Lebensphase „Wechseljahre“ oder „Zyklus und Schwangerschaft“.
- Alle anderen Themen bekommen eine gemeinsame Seite in immer gleicher Reihenfolge, etwa einen Tablet-Bildschirm lang:
  1. der Eintrag für heute;
  2. „So geht es dir“: der Mittelwert der letzten vier Wochen gegen die vier davor;
  3. „Was hilft“: die passenden Werkzeuge als Kacheln;
  4. „Etwas ausprobieren“: Vorlagen für Selbstversuche zum Thema.

**Wohin die bisherigen „Hilfen“ wandern:**
- Skills und die Atemübung gehen zur Anspannung, die Aktivitäten zur Niedergeschlagenheit, die Stress-Übungen zum Stress.
- Medikamente, Mitbringbogen und Notfallpass gehören zu keinem einzelnen Thema. Sie stehen jetzt als Reiter unter Plan.
- Der Krisenplan bleibt über den Rettungsring oben immer erreichbar.

### Selbstverständliche Zusammenhänge

Neben „erwartbar“ (aus der Messung) gibt es jetzt **„selbstverständlich“** (aus dem Alltag). Solche Paare stehen nicht bei den Erkenntnissen, sondern eingeklappt unten, jeweils mit Begründung. Die ersten Regeln (`OBVIOUS` in `analysis/features.py`):

- Bewegung oder Training → am selben Tag mehr getrunken und mehr gegessen (Energie, Nährstoffe, Salz);
- Bewegung oder Training → am nächsten Tag mehr getrunken und gegessen;
- mehr gegessen, getrunken oder Salz → am selben oder nächsten Tag ein höheres Gewicht (Mageninhalt und gebundenes Wasser).

Bewusst **nicht** in der Liste ist zum Beispiel „Alkohol → schlechtere HRV in der Nacht“. Das ist zwar bekannt, aber wie stark es *dich* trifft, ist eine echte persönliche Erkenntnis.

## Alternativen

- **Plan in der unteren Leiste behalten und Verlauf unter „Mehr“:** Den Verlauf nutzt Ben täglich. Die Woche steht ohnehin auf „Heute“.
- **„Meine Themen“ zusätzlich zu „Hilfen“:** Dann gäbe es zwei Orte mit fast gleichem Inhalt.
- **Ein Thema nur zeigen, wenn das ganze Paket an ist:** Wer sich nur das Wechseljahre-Modul einschaltet, hätte dann kein Thema.
- **Für jedes Thema eine eigene, reich ausgestattete Seite:** Das wäre viel Arbeit. Die gemeinsame Seite ist einheitlich und lässt sich später je Thema ausbauen.

## Konsequenzen

- Ein neues Thema ist ein Eintrag in `THEMES` (`home/themes.py`, seit ADR-0098 `modules/themes.py`). Die Navigation, die Adresse `/topics/<key>/` und die Freigabe für Vertretungen ergeben sich daraus.
- `/help/` und `/folder/` leiten auf „Meine Themen“ um.
- Die Regeln für selbstverständliche Zusammenhänge sollen wachsen, sobald Ben weitere Banalitäten auffallen.
- Offen bleibt, die gemeinsame Themenseite je Thema auszubauen, zum Beispiel bei Niedergeschlagenheit mit dem letzten PHQ-9 und den Frühwarnzeichen.

## Nachtrag 2026-12-05: Wechseljahre als eigene Seite

Waren Zyklus und Wechseljahre zugleich eingeschaltet und als Lebensphase „Zyklus“ gespeichert, passte die Anzeige nicht. Der Reiter „Wechseljahre“ zeigte deshalb den Zyklus. Außerdem fehlten bei den Beschwerden die Schlafstörungen, und angeboten wurden Beschwerden des Zyklus wie spannende Brüste oder Heißhunger.

- **Eigene Seite:** Die Wechseljahre haben jetzt eine eigene Seite (`/women/menopause/`) und sind keine Lebensphase der Frauenseite mehr. Die Frauenseite heißt „Zyklus und Schwangerschaft“ und bietet als Lebensphasen nur noch Zyklus, Kinderwunsch, Schwangerschaft und die Zeit nach der Geburt an. Sind beide Module an, gibt es zwei Themen.
- **Eigene Beschwerden:** Sie folgen der Menopause Rating Scale. Zuerst kommen Schlafstörungen, dann Gelenk- und Muskelschmerzen, Niedergeschlagenheit, Gereiztheit, Angst oder Unruhe, Erschöpfung, Vergesslichkeit, Herzklopfen, Scheidentrockenheit, Blasenbeschwerden, weniger Lust auf Sex und Kopfschmerzen. Die Liste steht offen sichtbar, nur die Blutung ist eingeklappt.
- **Mitbringbogen:** Er zählt die Tage mit jeder Beschwerde.
- **Basaltemperatur und Ovulationstest** erscheinen nur noch bei Zyklus und Kinderwunsch.
