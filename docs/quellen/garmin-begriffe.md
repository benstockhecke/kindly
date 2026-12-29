# Garmin: Was hinter den Begriffen steckt

Stand: 2026-12-02. Anlass: Bens Frage, ob Garmins „Stress“ dem Stress im Alltagssinn entspricht.

**Kurzfassung:** Fast alle Garmin-Werte außer Schritten sind **Schätzungen aus dem Pulssignal am Handgelenk**, meist mit Verfahren von Firstbeat (Garmin hat Firstbeat 2020 übernommen). Die Formeln sind nicht veröffentlicht. Mehrere Werte bauen aufeinander auf; das erzeugt Zusammenhänge, die nur aus der Berechnung kommen. Am wichtigsten: **Garmins Stresswert misst eine körperliche Reaktion, nicht das erlebte Stressgefühl.**

Kennzeichnung: [D] = Garmins Dokumentation, [S] = Studie, [F] = Forum oder Blog (nur Hinweis), [P] = am Format geprüft.

## Werte, die kindly übernimmt

| kindly-Wert | Garmin-Feld | Was Garmin darunter versteht | Was es nicht ist |
|---|---|---|---|
| **Garmin-Stresswert** (`kindly:stress.avg`) | `stress.avgLevel` der Tageswerte | 0–100, aus der Herzfrequenz-Variabilität (HRV), gemessen nur in ruhigen Phasen. 0–25 Ruhe, 26–50 niedrig, 51–75 mittel, 76–100 hoch. Training, Bewegung, Schlaf, Ernährung und „allgemeiner Lebensstress“ beeinflussen ihn [D]. Er beruht auf dem Firstbeat-Prinzip „Stress senkt die HRV, Erholung hebt sie“ [D]. | **Kein erlebter Stress.** Eine vorab registrierte Studie (Rosenbach 2025, ca. 60 Personen) fand keinen bedeutsamen Zusammenhang mit dem Stressfragebogen PSS-14 (r = −0,17) und nur einen schwachen mit der eigenen Angabe (r = 0,25). Mit dem Puls hing er dagegen stark zusammen (r = 0,74) [S]. Alkohol, Infekte, Hitze, Koffein oder Verdauung heben ihn ebenso wie Ärger. |
| | | **Der Tageswert umfasst die Nacht** [P]: Garmins Stresstag deckt fast immer mehr als 20 Stunden ab und enthält meist mindestens die Hälfte der Schlafzeit als „Ruhe“ (der Teil nach Mitternacht). Aktive Phasen zählen nicht mit („zu aktiv zum Messen“) [D]. | Kein Wert „tagsüber, wach“. Eine gute Nacht senkt den Tagesdurchschnitt rein rechnerisch. |
| Ruhepuls | `heartRate.restingValue` | Herzschläge je Minute in Ruhe, typischerweise im Schlaf oder liegend nach dem Aufwachen [D]. Nach Nutzerberichten ist es der niedrigste 30-Minuten-Durchschnitt des Tages [F, nicht bestätigt]. | Kein Morgenpuls nach Lehrbuch; fällt meist in den Schlaf. |
| HRV (Nachtdurchschnitt, RMSSD) | `hrvSummary.lastNightAvg` | Durchschnitt der HRV über die ganze Schlafphase, aus dem Pulssensor; Garmin nennt RMSSD als Maß [D]. Der „HRV-Status“ vergleicht den 7-Tage-Durchschnitt mit dem eigenen Normalbereich und braucht etwa 3 Wochen Vorlauf [D]. | Nicht mit Messungen anderer Geräte oder mit SDNN vergleichbar (darum eigener Code, nicht LOINC). |
| Schlafdauer, Tief-, Leicht-, REM-Schlaf, Wachzeit | `sleepTimeSeconds`, `deepSleepSeconds` … | Schlafphasen aus Bewegung, Puls und HRV geschätzt (Firstbeat) [D]. | **Keine Messung der Hirnströme.** Studien finden eine mäßige Genauigkeit gegenüber dem Schlaflabor (Polysomnographie), mit wenigen Teilnehmern; Gesamtschlaf ist recht gut, REM am unsichersten [S]. Ältere Geräte kannten gar kein REM [S]. |
| Schlafwert (0–100) | `sleepScores.overall.value` | Aus Dauer, Qualität (Wachzeit, Unruhe **und durchschnittlichem Stresswert im Schlaf**) und Erholung, verglichen mit Altersnormen [D]. Gewichtung nicht veröffentlicht. | Kein eigenständiger Messwert: Er enthält Schlafdauer und Stresswert. |
| Moderate / intensive Intensitätsminuten | `intensityMinutes.moderate/vigorous` | Minuten mit erhöhtem Puls, verglichen mit dem **durchschnittlichen Ruhepuls**; ohne Puls aus Schritten je Minute [D]. Im Wochenziel zählen intensive Minuten doppelt (WHO-Empfehlung). Die Grenzen sind nicht veröffentlicht. | Hängt vom Ruhepuls ab: Sinkt der Ruhepuls, ändern sich die Minuten, auch bei gleicher Bewegung. |
| Aktive Kalorien | `calories.burnedActive` | Kalorien durch Bewegung, zusätzlich zu den Ruhekalorien (Grundumsatz aus dem Profil) [D]. Aus Puls, Bewegung und Profil geschätzt; Studien finden Fehler von etwa 7 bis über 30 %, je nach Belastung [F, Studien nicht selbst geprüft]. | Keine Messung des Verbrauchs. |
| VO2max (Schätzung) | `maxmet` | Höchste Sauerstoffaufnahme je kg und Minute, von Firstbeat geschätzt aus Puls und Tempo beim Laufen oder Radfahren [D]. Garmin nennt es selbst eine Schätzung, ohne Genauigkeitsangabe [D]. | Kein Labortest. |
| Schritte | `movement.steps.value` | Gezählte Schritte (Beschleunigungssensor). | Am wenigsten berechnet. |

## Seit 2026-12-02 ebenfalls übernommen (Mapper Version 2)

Ben: „Lass uns alle Garmin-Werte einbringen.“ Übernommen werden alle **Zahlen**. Ziele, Texte und Einordnungen (z. B. „BALANCED“, Feedback-Sätze) fehlen, weil sie keine Messwerte sind. Reihen über den Tag (Puls alle 2 Minuten, SpO2 stündlich, HRV alle 5 Minuten, Body Battery) bleiben vorerst in den Rohdaten.

| Bereich | neue Werte |
|---|---|
| Tageswerte | Höchster/niedrigster Puls, Ruhe- und Gesamtkalorien, Strecke, Stockwerke; Garmin-Stresswert (Höchstwert) und Minuten je Stressstufe (Ruhe, niedrig, mittel, hoch, „zu aktiv zum Messen“); Body Battery (Höchst-, Tiefstwert, aufgeladen, verbraucht); Atemfrequenz und SpO2 (Durchschnitt, Minimum, Maximum) |
| Schlaf | Garmin-Stresswert im Schlaf, Puls, Atemfrequenz, SpO2 (Durchschnitt, Minimum), Anzahl Aufwachen, Nickerchen, Schlafbedarf (Empfehlung und Grundwert) |
| HRV | höchster 5-Minuten-Wert der Nacht, 7-Tage-Durchschnitt |
| Training | Höchstpuls, Kalorien, Trainingslast, aerober und anaerober Trainingseffekt (0–5), Höhenmeter, Minuten je Pulszone 1–5, Body-Battery-Änderung |
| Flüssigkeit | Getrunkene Menge, sofern in Garmin Connect selbst eingetragen (Herkunft „eigene Angabe“) |


**Garmin-Stresswert im Wachzustand (Schätzung),** abgeleitetes Merkmal `derived:stress_awake`. Die Personal API liefert keine Stress-Reihe über den Tag. Geschätzt wird deshalb so: Der Tagesdurchschnitt gilt für alle gemessenen Minuten (Ruhe + niedrig + mittel + hoch). Die zwei Nachtanteile innerhalb des Kalendertags werden mit dem jeweiligen „Stress im Schlaf“ herausgerechnet:

> wach = (Tagesmittel × gemessene Minuten − Σ Schlafstress × Nachtanteil) / (gemessene Minuten − Σ Nachtanteil)

Die Annahme dabei: Garmin misst die ganze Nacht. Das Ergebnis gilt nur, wenn mindestens 2 Stunden Wachzeit übrig bleiben. Der Wert liegt meist über dem Tagesmittel, wie erwartet, weil die Nacht das Mittel senkt.

## Folgen für kindly

1. **Begriffe trennen:** Der Garmin-Wert heißt jetzt „Garmin-Stresswert (Körperreaktion aus Herzfrequenz-Variabilität, 0–100)“. In der Analyse bildet er eine eigene Familie, „Körperliche Stressreaktion (Garmin)“. Body Battery ist eine eigene Familie: ein Mischwert aus HRV, Stresswert, Schlaf und Aktivität. Die „zu aktiv zum Messen“-Minuten zählen zur Aktivität. Erlebter Stress ist ein anderer Wert; er kann nur aus eigenen Angaben kommen (siehe 4).
2. **Erwartbare Zusammenhänge** (Analyse, eingeklappt unter „Außerdem gefunden“, je mit Begründung; Regeln in `analysis/features.py`, `CONSTRUCTED`). Seit 2026-12-02 auch mit Versatz; Anlass: Bens Vermutung, dass Body Battery unter anderem aus dem Stress des Vortags errechnet wird.

   | Regel | Versatz | Grundlage |
   |---|---|---|
   | Body Battery ↔ Stresswert, Schlaf, Schlafzeiten, Aktivität, Training, Herz und Kreislauf | gleicher Tag **und Folgetag**, beide Richtungen | Garmin: Aufladen in der Nacht aus „heart rate variability, sleep quality, and sleep stages“, Verbrauch durch „activity and stress“ [D]. Der Stand wird fortgeschrieben: Wer abends leer ist, startet niedriger in den nächsten Tag (Folgerung aus der Akku-Logik [D]; Nutzerberichte [F]). |
   | Garmin-Stresswert (Tag) ↔ Schlaf, Herz und Kreislauf | gleicher Tag | Stress aus der HRV desselben Pulssignals; der Tag enthält den Schlaf nach Mitternacht [P]; der Schlafwert enthält den Stress im Schlaf [D]. |
   | Garmin-Stresswert (Tag) → Nacht darauf (Schlaf, Schlafzeiten, HRV, Ruhepuls) | 1 Tag, nur in dieser Richtung | Der Stresstag enthält den Schlaf **vor** Mitternacht, also den Anfang der folgenden Nacht [P]. Umgekehrt (Nacht → Stress am Tag danach) ist nichts doppelt gemessen. |
   | Stresswert im Wachzustand ↔ Stresswert, Schlaf, Schlafzeiten | gleicher Tag | kindlys eigene Schätzung rechnet aus diesen Werten (Abschnitt oben). |
   | Schlaf ↔ Schlafzeiten, Herz und Kreislauf | gleicher Tag | Schlafphasen aus „heart rate, heart rate variability, respiration rate, body movement“ [D]. |
   | Training ↔ Aktivität | gleicher Tag | Ein Training zählt zu Schritten, Kalorien und Intensitätsminuten des Tages. |
   | Aktivität, Training ↔ Herz und Kreislauf | gleicher Tag | Intensitätsminuten werden am Ruhepuls gemessen, Höchstpuls bei Bewegung [D]. |
   | Schlafbedarf ↔ Aktivität, Training, Herz und Kreislauf, Schlafzeiten, Stresswert | gleicher Tag und Folgetag | Garmin: aus „age, daily and longer-term activity levels, recent sleep history, naps and heart rate variability“, über den Tag angepasst [D]. |
   | Aktivität, Training → Trainingsminuten der letzten 7 Tage | 0 bis 6 Tage | Die 7-Tage-Summe enthält diese Tage (kindlys eigene Rechnung). |
   | CPAP-Anteil am Schlaf ↔ Schlaf, Schlafzeiten | gleicher Tag | Anteil = CPAP-Nutzung / Schlafdauer derselben Nacht (seit ADR-0022 allgemein über die Zutaten abgeleiteter Werte). |
   | Puls-Werte des Tages untereinander (Stress, Kalorien, Intensitätsminuten, Pulszonen, Atemfrequenz, SpO2, Body Battery, Trainingslast) | gleicher Tag | dasselbe Pulssignal ([ADR-0022](../adr/0022-triviale-zusammenhaenge.md)) |
   | Aktivität, Training ↔ Garmin-Stresswert, Stresswert im Wachzustand | gleicher Tag | Garmin misst bei Bewegung keinen Stress und zählt den erhöhten Puls danach als Stress (Nutzerberichte [F], Rosenbach 2025: Stresswert hängt stark am Puls [S]). |

   Innerhalb eines Bereichs (z. B. Schlafwert und Schlafdauer, HRV und HRV-7-Tage-Durchschnitt) testet die Analyse ohnehin nicht.

   Nicht gefunden: eine veröffentlichte Formel oder Gewichtung für Body Battery, Stresswert oder Schlafwert. Ein Whitepaper von Firstbeat zu Body Battery gibt es nicht öffentlich; das Grundprinzip steht im Whitepaper „Stress and Recovery“ (2014). Reddit ist für die Recherche-Werkzeuge gesperrt; Nutzerberichte stammen aus Garmins eigenem Forum. **Training Readiness** (aus Schlafwert, Erholungszeit, HRV-Status, akuter Last, Schlaf der letzten 3 Nächte und Stress der letzten 3 Tage [D]) liefert die Personal API nicht; käme sie dazu, gehörte sie zu denselben Regeln.
3. **Mit Vorsicht lesen,** auch mit einem Tag Versatz: Eine Nacht von 23 bis 7 Uhr gehört zu zwei Stresstagen.
4. ~~Eigene Tagesangaben~~ (erlebter Stress usw.): gebaut und von Ben verworfen ([ADR-0018](../adr/0018-tagebuch-eigene-angaben.md), zurückgenommen). Ob Garmins Wert zum Erleben passt, prüft kindly deshalb nicht; die Begriffe bleiben getrennt.
5. ~~Garmin-Stresswert „nur wach“~~: Die Personal API hat keine Stress-Reihe über den Tag. Er wird deshalb geschätzt (oben).

## Quellen

- Garmin-Handbuch: [Heart Rate Variability and Stress Level](https://www8.garmin.com/manuals/webhelp/vivoactive4_4S/EN-GB/GUID-9282196F-D969-404D-B678-F48A13D8D0CB.html), [Body Battery](https://www8.garmin.com/manuals/webhelp/venu/EN-US/GUID-87E1392B-2C55-40B7-A1FF-3AB9252DA0A0.html), [Earning Intensity Minutes](https://www8.garmin.com/manuals/webhelp/forerunner945/EN-US/GUID-02D2D4E7-4CEE-44C7-831C-2E5F58613B60.html), [Heart Rate Variability Status](https://www8.garmin.com/manuals/webhelp/fenix66s6xpro/EN-US/GUID-9282196F-D969-404D-B678-F48A13D8D0CB.html), [About VO2 Max. Estimates](https://www8.garmin.com/manuals/webhelp/vivoactive4_4S/EN-US/GUID-5C6CB6AA-3603-4708-89FB-C819F065A5B0.html)
- Garmin: [How Garmin watches track your sleep, calculate sleep score](https://www.garmin.com/en-US/blog/?p=34517), [Sleep Score and Sleep Insights](https://www.garmin.com/en-GB/blog/?p=7649), [Calories Burned](https://garmin.ae/garmin-technologies/calories-burned), [HRV Status (Health Science)](https://www.garmin.co.jp/minisite/garmin-technology/health-science/hrv-status), [Resting heart rate of Garmin users](https://www.garmin.com/en-SG/blog/fitness/how-cardio-affects-the-resting-heart-rate-of-garmin-users/)
- Garmin (Ableitungen, 2026-12-02 gelesen): [Body Battery (Handbuch)](https://www8.garmin.com/manuals/webhelp/GUID-4462687B-8DF5-4719-872E-E16754F9D4B0/EN-US/GUID-44A1F82A-2091-49A2-8187-2E81D8DEAA1F.html), [Training Readiness (Handbuch)](https://www8.garmin.com/manuals/webhelp/GUID-31D23DBB-57C2-4DF7-A0C9-8D1A00AB4BE7/EN-US/GUID-C21BE0C8-A08E-4DA1-B6C6-2E0E2DDDB372.html), [Sleep Coach / Schlafbedarf](https://www.garmin.com/en-GB/blog/?p=10566), [HRV und HRV-Status](https://www.garmin.com/en-SG/blog/?p=1191), [Body Battery (Blog)](https://www.garmin.com/en-US/blog/?p=28160), [Body Battery (the5krunner, Drittquelle)](https://the5krunner.com/garmin-features/sleep/body-battery/), [Garmin-Forum: Stress und Body Battery](https://forums.garmin.com/outdoor-recreation/outdoor-recreation/f/fenix-6-series/234540/stress-and-body-battery)
- Firstbeat: [Stress and Recovery Analysis Method Based on 24-hour Heart Rate Variability](https://firstbeat.com/en/stress-recovery-analysis-method-based-24-hour-heart-rate-variability-firstbeat-white-paper-2)
- Studien: Rosenbach 2025, [Assessing Stress Level Scores Against Wearables-Driven Physiological Measurements](https://onlinelibrary.wiley.com/doi/full/10.1002/smi.70125) ([Preprint](https://www.biorxiv.org/content/10.1101/2025.01.06.630177v1.full)); Schlafphasen: [PMC7732119](https://pmc.ncbi.nlm.nih.gov/articles/PMC7732119), [PMC11406596](https://pmc.ncbi.nlm.nih.gov/articles/PMC11406596), [PMC10820351](https://pmc.ncbi.nlm.nih.gov/articles/PMC10820351/), [JMIR mHealth 2024](https://mhealth.jmir.org/2024/1/e52192/PDF)
- Foren und Blogs (nur Hinweise): [Ruhepuls-Berechnung](https://forums.garmin.com/apps-software/mobile-apps-web/f/garmin-connect-web/330536/resting-heart-rate-calculation-inaccurate), [Garmin-Kalorien](https://the5krunner.com/garmin-features/health/calories/)
