# ADR-0159: Apple Health über die Exportdatei

- Status: Angenommen
- Datum: 2026-12-11

## Kontext

Ben möchte Daten aus Apple Health übernehmen. Apple bietet dafür keine Schnittstelle über das Internet: HealthKit gibt Daten nur auf dem iPhone heraus, an eine App mit Freigabe durch Apple (App Store, Entwicklerkonto einer Firma). Eine eigene App hat Ben vorerst zurückgestellt (2026-12-11). Die Health-App kann aber alle Daten als ZIP exportieren („Alle Gesundheitsdaten exportieren“).

## Entscheidung

Apple Health wird eine **Dateiquelle** wie LibreView und ResMed (ADR-0011): Die Person lädt die ZIP-Datei hoch, der Worker liest sie.

- **Lesen als Strom:** `apple_health_export/export.xml` hat oft mehrere Gigabyte. Sie wird mit expat aus der Standardbibliothek in Stücken gelesen, nie ganz in den Speicher. Dafür gibt es `Archive.stream()` mit denselben Prüfungen auf Größe und Kompression (bis 12 GB entpackt).
- **Kein XML-Angriff:** Entitätsdeklarationen werden abgelehnt (keine „Billion Laughs“), externe Entitäten nie geladen. Ohne neue Abhängigkeit (kein defusedxml).
- **Was übernommen wird**, je Tag:
  - Aktivität: Schritte, aktive Energie;
  - Vitalwerte: Ruhepuls, Sauerstoffsättigung, Atemfrequenz, VO2max, Blutdruck;
  - Körper: Gewicht, Körperfett;
  - Schlaf mit Kern-, Tief- und REM-Schlaf und Wachzeit;
  - Ernährung: Getrunkenes, Energieaufnahme;
  - Trainings: Minuten und Energie.
- **Quellen nicht zusammenzählen:** iPhone und Watch zählen dieselben Schritte. Der Rohdatensatz hält je Wert und Tag die Summe, das Mittel oder den letzten Wert je Quelle. Bei Summen nimmt die Übersetzung die Quelle mit dem größten Wert, wie die Health-App eine Quelle zeigt; bei Mitteln das Mittel aller Messungen; beim Schlaf die Quelle mit dem meisten Schlaf.
- **Quellen nur als Pseudonym:** Die Namen der Quellen enthalten oft den Namen der Person („Bens Apple Watch“). Gespeichert wird nur `s-` und ein Kurz-Hash.
- **Schlaf zählt für den Tag des Aufwachens:** Ein Abschnitt gehört zum Tag seines Endes plus sechs Stunden (23:30 → nächster Tag; 07:00 und ein Mittagsschlaf → derselbe Tag).
- **Die Exportdatei wird nicht aufbewahrt:** Anders als bei ResMed wird kein Original als `RawFile` gespeichert. Die Datei ist groß und enthält vieles, was kindly nicht liest (z. B. Arztbriefe als CDA, EKG, GPS-Strecken). Die Tageswerte je Quelle reichen, um später neu zu übersetzen.
- **Erneutes Hochladen:** Tage werden aktualisiert, nichts doppelt gezählt (ein Datensatz je Datentyp und Tag).

## Alternativen

- **Eigene iOS-App mit HealthKit:** laufender Abgleich, aber App Store, Entwicklerkonto, Prüfung bei jedem Update. Zurückgestellt.
- **Fremde App, die Daten weiterschickt** (z. B. „Health Auto Export“): bequem, aber ein weiterer Dienst verarbeitet Gesundheitsdaten.
- **Jeden Einzelwert speichern:** Millionen Zeilen für Schritte und Puls ohne Nutzen für kindlys Tageswerte.
- **Original aufbewahren:** mehrere Gigabyte je Export gegen die Quote von 20 GB je Person.

## Konsequenzen

- Nicht übernommen: HRV (Apple misst SDNN, kindly führt RMSSD; die Werte sind nicht vergleichbar), Herzfrequenz im Verlauf, Blutzucker, Zyklus, Achtsamkeit, EKG, Strecken, Arztbriefe. Ein späterer Ausbau braucht nur neue Einträge in `QUANTITIES` und den Mappern.
- Sauerstoffsättigung und Atemfrequenz landen in den Begriffen für den Tagesmittelwert, deren Namen heute „Garmin“ nennen; die Namen sollten quellenneutral werden.
- Es ist eine Übernahme von Hand: Die Person muss den Export wiederholen, um neue Tage zu bekommen.
- Kein Apple-Logo (Markenrechte); die Kachel zeigt die Initialen.

## Regulatorik

- Zweckbestimmung: passt, nur eigene Daten der Person.
- MDR: grün, reine Übernahme.
- Keine neuen Empfänger, kein Drittland: Apple erhält nichts, die Datei kommt von der Person.
- `docs/recht/verarbeitungsverzeichnis.md`: Apple Health als weitere Herkunft der Daten.
