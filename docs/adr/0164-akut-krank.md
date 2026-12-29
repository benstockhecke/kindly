# ADR-0164: Akute Beschwerden – Symptome in Gruppen, Temperatur, Krankheitsphasen

- Status: Angenommen
- Datum: 2026-12-12

## Kontext

Erkältungssymptome und Körpertemperatur sollen sich bei Bedarf erfassen lassen. Körpertemperatur ließ sich schon unter „Werte eintragen → Vitalwerte“ eintragen; die Frauengesundheit hat eine eigene Basaltemperatur. Symptome eines Infekts gab es nicht. Offen war, ob man Symptome clustern sollte, und die Entscheidung dann Claude überlassen („setze das um, entscheide du“).

## Entscheidung

1. **Ein Baustein „Akute Beschwerden“** (`illness`, Seite `/ill/`) statt eigener Krankheitsarten. Der Name meidet „krank“ und „Infekt“ (ADR-0106: kein Versprechen, Krankheiten zu erkennen) und „und“ (ein Baustein steht für eine Sache). Die Person trägt ein, was sie spürt, keine Diagnose.
2. **Vier feste Symptomgruppen**, jedes Symptom in genau einer, Stärke 0–3 (keine, leicht, mittel, stark):
   - Allgemein: Fieber oder Frösteln, Erschöpfung, Glieder- oder Kopfschmerzen, kein Appetit
   - Nase und Hals: Schnupfen oder verstopfte Nase, Niesen, Halsschmerzen, Heiserkeit, Geruch oder Geschmack weg
   - Brust und Lunge: trockener Husten, Husten mit Auswurf, Atemnot, Schmerzen beim Atmen
   - Magen und Darm: Übelkeit, Erbrechen, Durchfall, Bauchschmerzen

   Erst wählt die Person die Gruppen, dann erscheinen nur deren Symptome. Innerhalb einer Phase schlägt die Seite die Gruppen des letzten Eintrags vor. Dazu optional ein Testergebnis (Corona, Grippe).
3. **Wert einer Gruppe = ihr stärkstes Symptom** (`kindly:illness.general`, `.nose_throat`, `.chest`, `.stomach`), nicht die Summe: Ein starkes Symptom soll nicht harmlos wirken, weil die anderen fehlen.
4. **Krankheitsphase** mit Beginn und Ende („Ich bin krank“, „Wieder gesund“). Ein Eintrag oder eine Temperatur ab 38 °C ohne Phase beginnt eine. Jeder Tag einer Phase wird zum Wert `kindly:illness.sick` (1). Einträge sind bis 14 Tage rückwirkend möglich.
5. **Temperatur** wird als normale Körpertemperatur gespeichert (`loinc:8310-5`, Bereich „Vitalwerte“) und erscheint in „Meine Werte“. Die Basaltemperatur bleibt ein eigener Wert: Sie wird anders gemessen (nach dem Aufwachen, vor dem Aufstehen).
6. **Hinweise, wann man ärztlich abklären sollte**, nach festen Grenzen aus Informationen für Patientinnen und Patienten, ohne Bewertung der Ursache:
   - 39,5 °C oder mehr (heute oder gestern)
   - Fieber ab 38 °C an drei Tagen in Folge
   - Atemnot oder Schmerzen beim Atmen ab „mittel“ (mit 112 bei starker Atemnot)
   - Erbrechen oder Durchfall ab „mittel“ (genug trinken)
   - länger als zehn Tage krank

   Dazu immer: Notruf 112, ärztlicher Bereitschaftsdienst 116 117.
7. **Analysen:** Krankheitstage zählen nicht zum üblichen Bereich (Ruhepuls, HRV, Schlafdauer, AHI; `analysis/methods.normal_range`, `skip`). An einem Krankheitstag gibt es keinen Hinweis „außerhalb des Bereichs“. Im Diagramm sind diese Tage hinterlegt, mit Legende. Die Analyse liest dafür nur den Wert `kindly:illness.sick`, sie importiert den Baustein nicht (ADR-0098).
8. **Frauengesundheit:** An einem Tag mit Fieber (ab 38 °C) oder in einer Krankheitsphase steht bei der Basaltemperatur „wahrscheinlich verfälscht“. kindly erkennt aus der Basaltemperatur keinen Eisprung; es gibt also nichts auszuklammern, nur den Hinweis.
9. **Offline** (ADR-0163): Symptome und Temperatur warten verschlüsselt; die Seite wird mit verschlüsselt, sobald sie online geöffnet wurde.
10. **Speicherung** wie beim Kopfschmerz-Tagebuch: Rohdaten der Quelle „kindly“ (`illness_day` je Tag, `illness_phase` je Phase), keine eigenen Tabellen. Bereich „Körper“: Eine Freigabe für „Körper“ zeigt auch diese Werte.
11. **Neuer Baustein, „nicht installiert“** (ADR-0143): Er wird in der Verwaltung installiert und dann von jeder Person selbst eingeschaltet.

## Alternativen

- **Eigene Krankheitsarten** (Erkältung, Grippe, Magen-Darm): verlangt am ersten Tag eine Diagnose, die man oft nicht hat, und für jede Art ein eigenes Formular.
- **Ein Regler je Symptom ohne Gruppen:** zwanzig Regler auf dem Handy, ein unlesbarer Verlauf.
- **Summe einer Gruppe statt Maximum:** starke Halsschmerzen bei freier Nase sähen leicht aus.
- **Gruppen aus den Daten lernen (Clustering):** Eine Person hat dafür zu wenige Krankheitsphasen im Jahr.
- **Nur Tageseinträge ohne Phase:** kein Verlauf, keine Krankheitstage für die Analysen, kein „seit drei Tagen“.

## Konsequenzen

- Ein Tipp mehr pro Eintrag (Gruppen wählen). Die Gruppen sind eine feste Ordnung.
- Ein Freitext-Feld gibt es bewusst nicht; Notizen gehen ins Tagebuch.
- Vergleiche zwischen Werten (Korrelationen) lassen Krankheitstage noch nicht aus. Das wäre ein eigener Schritt.
- Die Werte je Gruppe stehen auch in „Meine Werte“ und in den Analysen zur Auswahl.

## Regulatorik

- Zweckbestimmung: Symptome und Temperatur für sich und für den Arzttermin notieren; keine Diagnose, keine Therapieempfehlung.
- Die Hinweise sind allgemeine Sicherheitsinformationen mit festen Grenzen, wie die Krisennummern. Sie bewerten keine Ursache. Vor einer Vermarktung prüfen, ob sie die Einstufung berühren (MDR, siehe Erinnerung vor dem Rollout).
- Keine neuen Empfänger, keine neue Abhängigkeit.


## Nachtrag (2026-12-13)

Ben: „Ich will das nicht pro Tag eingeben, sondern flexibel. Unten in dem Verlauf will ich die Möglichkeit haben, Einträge zu ändern oder zu löschen.“

- **Einträge statt eines Tages:**
  - Beschwerden werden mit Uhrzeit eingetragen, so oft man will. Vorgeschlagen ist jetzt, bei einem anderen Tag ist die Uhrzeit leer.
  - Ein Tag hält alle seine Einträge (`entries` im Rohdatensatz des Tages). Für die Auswertungen und den Verlauf zählt weiter der stärkste Wert je Beschwerde des Tages.
  - Ein Tag von vorher erscheint als ein Eintrag ohne Uhrzeit.
- **Ändern und Löschen:**
  - Unter dem Verlauf stehen alle Einträge der Phase, das Neueste oben, mit „Ändern“ und „Löschen“. Ändern lädt den Eintrag ins Formular (`?e=<id>`). Speichern ersetzt ihn, auch wenn er auf einen anderen Tag wandert.
  - Eine selbst eingetragene Temperatur wird ebenso geändert (neu eingetragen, die alte gelöscht) oder gelöscht.
  - Eine Temperatur von einem Gerät wird nur gezeigt.
- Eine Uhrzeit in der Zukunft wird abgelehnt und das Feld markiert.
- Datums- und Uhrzeitfelder sind nie breiter als ihre Karte (auf dem iPad standen sie über den Rand).

## Nachtrag 2026-12-14: Karte auf der Startseite

Wer gemeldet hat, krank zu sein, soll direkt zur Eingabe von Symptomen kommen. Solange eine Krankheitsphase offen ist und das Thema an ist, steht über den Widgets eine Karte: Krankheitstag, was heute eingetragen wurde (mit letzter Temperatur), die Hinweise, wann zum Arzt, und Knöpfe „Beschwerden eintragen“ und „Temperatur eintragen“, die direkt zum Formular springen. Bewusst kein Widget zum Platzieren: Die Karte kommt mit der Krankmeldung und geht mit „wieder gesund“, ohne dass die Person die Seite anpasst.
