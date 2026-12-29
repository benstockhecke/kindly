# ADR-0062: Unterstützung in den Wechseljahren

- Status: Angenommen (Ben 2026-12-04: „Setze die Ideen 1–4 und dann 5 & 6 um, wie von dir vorgeschlagen“)
- Datum: 2026-12-04

## Kontext

Ben möchte Menschen wissenschaftlich fundiert unterstützen, ohne dass kindly ein Medizinprodukt wird. Die Recherche vom 2026-12-04 (NICE NG23 2024, IMS-Empfehlungen 2025, S3-Leitlinie 015-062 im Entwurf 2026, AHA 2020, Metaanalysen zu Krafttraining, Studien zu Verhaltenstherapie) ergab:

- Hitzewallungen werden in Studien nach Häufigkeit **und** Stärke gezählt, die Belastung zählt eigens.
- Auslöser wie Alkohol oder Kaffee sind von Frau zu Frau verschieden. Nur ein persönlicher Vergleich kann zeigen, ob sie bei einer bestimmten Frau eine Rolle spielen.
- Nach der Menopause gewinnen Blutdruck, Cholesterin und Knochen an Bedeutung. Krafttraining an 2–3 Tagen pro Woche ist gut belegt.
- In der Perimenopause steigt das Risiko für Depressionen, schlechter Schlaf verstärkt es.

Die Abgrenzung zum Medizinprodukt (MDR, MDCG 2019-11) will Ben später gesondert angehen. Bis dahin gilt die Linie aus dem Gespräch: Erfassen, Anzeigen, allgemeines Wissen für alle gleich, eigene Vergleiche und Gesprächsvorbereitung. Keine Diagnose, keine persönliche Behandlungsempfehlung, keine von Messwerten ausgelöste Warnung.

## Entscheidung

1. **Letzte Blutung als Tatsache:** Die Seite zeigt „Letzte Blutung: Datum (vor n Monaten)“. Darunter steht für alle gleich: Zwölf Monate ohne Periode markieren die Menopause, eine Blutung danach sollte ärztlich abgeklärt werden. kindly rechnet kein „Menopause erreicht“ aus und warnt nicht von sich aus.
2. **Genauerer Tageseintrag:** Neben der Anzahl gibt es:
   - die stärkste Hitzewallung (leicht, mittel, stark), neuer Wert `kindly:women.hot_flush_severity`;
   - die Belastung (0–3), neuer Wert `kindly:women.hot_flush_bother`;
   - Nachtschweiß als Auswahl statt als Zahlenfeld;
   - mögliche Auslöser als Chips (Alkohol, Kaffee, scharfes Essen, Stress, Hitze). Sie bleiben im Rohdatensatz und werden keine Werte.

   Der Eintrag steht in dieser Phase oben auf der Seite. Unterleibsschmerzen sind ausgeblendet.
3. **Eigene Vergleiche** (`women/menopause.py`):
   - Hitzewallungen an Tagen mit und ohne einen Auslöser, über die letzten 90 Tage. Das wird erst gezeigt, wenn beide Seiten mindestens 5 Tage haben, mit dem Hinweis, dass es nur ein Zusammentreffen zeigt.
   - Für jedes Medikament mit Startdatum: die vier Wochen davor gegen die Zeit seitdem, mit demselben Test wie beim Selbstversuch.
4. **Vorlagen für den Selbstversuch** (`goals/presets.py`): kein Alkohol am Abend, kein Kaffee ab Mittag, kein scharfes Essen, kühleres Schlafzimmer.
   - Titel, Beschreibung und Werte sind vorausgefüllt.
   - Fehlen für einen Wert noch Einträge, beginnt der Versuch in zwei Wochen, damit es Tage zum Vergleichen gibt.
   - Vorlagen erscheinen nur, wenn ihr Modul an ist.
5. **Mitbringbogen:** ein Teil „Wechseljahre“ mit diesen Angaben:
   - Hitzewallungen pro Tag gegen den Zeitraum davor;
   - die Tage mit starken Hitzewallungen und die Belastung;
   - Nächte mit Nachtschweiß und den Schlaf in diesen Nächten;
   - Blutungen und die notierten Auslöser.

   Fünf Fragen, die viele Frauen stellen, kann die Person mit einem Klick in „Meine Fragen“ übernehmen. kindly fügt nie selbst Fragen ein.
6. **Paket „Wechseljahre“:** Wechseljahre, Fragebögen, Schlaf, Training, Labor, Ziele und Selbstversuche, Mitbringbogen. Die Seite hat dazu die Karte „Herz und Knochen“:
   - Krafttraining-Tage pro Woche, aus Hevy oder Garmin `strength_training`;
   - Blutdruck im Mittel der letzten 30 Tage;
   - die letzten Cholesterinwerte.

   Alle Werte stehen ohne Bewertung da, mit Quelle für den allgemeinen Satz.
7. **Stimmung:** ein allgemeiner Absatz zum Risiko in diesen Jahren. Die Person wählt selbst, ob kindly sie monatlich an MRS und PHQ-9 erinnert. Ein Vorschlag aufgrund ihrer Werte entfällt bewusst.

8. **Aufbau der Seite** (nach Bens Rückmeldung „unüberschaubar lang“, 2026-12-04). In der Phase Wechseljahre hat die Seite drei Reiter; jeder ist auf dem Tablet etwa einen Bildschirm lang, vorher waren es rund 3.000 px.
   - **Heute:** die letzte Blutung und der Tageseintrag. „Blutung und weitere Beschwerden“ ist eingeklappt, „Gut zu wissen“ ebenso.
   - **Auswertung:** die eigenen Vergleiche, die Vorlagen für Selbstversuche und der Kalender der Blutungen, eingeklappt.
   - **Herz & Stimmung:** Werte und Erinnerungen, die allgemeinen Erklärungen unter „Warum?“.
   - In allen Phasen nutzen Blutung und Unterleibsschmerzen dieselben Antipp-Leisten wie die übrigen Felder, weitere Beschwerden sind Chips.

Nebenbei: Links mit der Klasse `chip` sehen jetzt wie Chips aus (vorher wie einfache Links, auch bei den Zeiträumen im Mitbringbogen). Der Zykluskalender bleibt auf dem Handy ein Raster.

## Alternativen

- **Menopause-Datum ausrechnen und bei späterer Blutung warnen:** Das ist ein von Messwerten ausgelöster Hinweis, also Grauzone. Kommt vielleicht nach der Klärung zum Medizinprodukt.
- **PHQ-9 anbieten, wenn Stimmung und Schlaf sich verschlechtern:** ebenso Grauzone, deshalb die eigene Wahl der Person.
- **Auslöser als eigene Werte:** Dann wären sie in allen Analysen. Das bringt aber viele Ja/Nein-Werte in die Listen. Der Vergleich auf der Seite und der Selbstversuch genügen.
- **Hitzewallungen per Wearable erkennen:** Das ist noch Forschung und nicht zuverlässig.

## Konsequenzen

- Die neuen Werte stehen im Bereich „Frauengesundheit“ und werden mit ihm geteilt.
- Ein Vergleich vor und nach einem Medikament ist keine Wirksamkeitsprüfung. Der Text sagt das und verweist auf das Gespräch mit der Ärztin.
- Offen: die Abgrenzung zum Medizinprodukt für kindly insgesamt (eigenes Thema), danach Wissenskarten mit fachlicher Prüfung.

## Nachtrag 2026-12-05: ein Paket je Lebenslage

Das Paket „Frauengesundheit“ enthielt auch das Modul „Wechseljahre“. Daneben gab es das gleichnamige Paket „Wechseljahre“. Auf der Paketseite war nicht zu erkennen, worin sich die beiden unterscheiden. Ben hat entschieden:

- Das Paket heißt jetzt **„Zyklus und Schwangerschaft“** und umfasst Zyklus, Schwangerschaft und die Fragebögen (EPDS).
- Die Wechseljahre gibt es nur noch im eigenen Paket.
- Der Bereich „Frauengesundheit“ und der Phasenwechsel auf der Frauenseite bleiben, wie sie sind.

Dafür entfällt der eine Klick für alle Phasen auf einmal.
