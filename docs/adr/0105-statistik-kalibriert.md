# ADR-0105: Statistik der Analysen auf Autokorrelation kalibriert

- Status: Angenommen, teilweise ersetzt durch [ADR-0165](0165-analysearchitektur.md) (Versatz, Stärke, üblicher Bereich, Zyklus, Rhythmus)
- Datum: 2026-12-08
- Ändert: [ADR-0017](0017-analyse-engine.md), [ADR-0023](0023-erkunden-und-muster.md), [ADR-0025](0025-trends-ebenen-diagrammarten.md), [ADR-0026](0026-taegliche-analysen-trends-widgets.md), [ADR-0095](0095-zeitliche-muster.md)
- Geändert durch: [ADR-0165](0165-analysearchitektur.md)

## Kontext

Der Gesamttest vom 2026-12-07 (AP 3, Befunde AN-01 bis AN-17) hat die Verfahren mit synthetischen Reihen geprüft, die wie echte Gesundheitswerte vom Vortag abhängen (Autokorrelation). Ergebnis: Die Verfahren sind gut gewählt, aber ihre Fehlerraten wurden nur mit unabhängigem Rauschen geprüft. Mit realistischer Autokorrelation meldeten sie weit mehr, als ihre Schwellen versprechen:

- Die Entdeckung fand in reinem Rauschen bei 90 Tagen in 69–95 % der Läufe einen „Zusammenhang“.
- Ein einzelner Test hatte statt 5 % bis zu 32 % Fehlalarme.
- „Niveauwechsel“ wurde bei fast jeder trägen Reihe gemeldet.
- Ein stetiger Trend erschien als „Jahreszeit“.
- Der Hinweis auf den Normalbereich erschien bei stabilen Werten an 11–21 % der Tage.

Für eine Gesundheits-App heißt das: Menschen ziehen Schlüsse aus Zufall.

## Entscheidung

Jede Änderung ist mit Simulationen gemessen. Die Abnahme steht als Test mit festen Seeds in `tests/test_calibration.py`. Sie deckt Autokorrelation von 0,2 (etwa Schlafdauer, Schritte) bis 0,8 (HRV, Ruhepuls, Gewicht) ab.

1. **Zusammenhänge (AN-01, AN-02, AN-17):**
   - Regression mit AR(1)-Fehlern statt Newey-West: Prais-Winsten, iteriert. Die Autokorrelation wird nur aus Paaren aufeinanderfolgender Kalendertage geschätzt, eine Lücke verbindet nie zwei Tage, die keine Nachbarn sind. Bereich und p-Wert aus der t-Verteilung.
   - Der Trend ist eine geknickte Linie mit einem Knick alle 75 Tage statt einer Geraden. So gleichen sich auch langsame Schwankungen über Wochen aus.
   - Gemessen: rund 4–6 % Fehlalarme bei nominell 5 % (vorher 11–32 %). Langsame Schwankungen über ein Jahr: 8 % statt 27 %.
   - Ein echter Zusammenhang von r = 0,5 bei 120 Tagen wird weiter in über 80 % gefunden.
   - Die Entdeckung meldet in reinem Rauschen bei 90 Tagen in 12–17 % der Läufe etwas, bei 365 Tagen in 7 % (vorher 69–95 % bzw. 19–69 %).
   - Keine neue Abhängigkeit: NumPy und SciPy.
2. **Mindestlänge (AN-14):**
   - Entdecken ab 90 Tagen je Wert.
   - Einzelne Fragen ab 60 Tagen, unter 90 Tagen mit dem Hinweis „wenige Tage, das Ergebnis ist unsicher“.
   - Mehrere Versätze einer Frage werden gemeinsam nach Holm korrigiert. Was danach nicht hält, heißt „unklar“.
   - Trends eines Werts weiterhin ab 30 Tagen.
3. **Gleitende Mittel (AN-03):** Merkmale, die selbst Mittel über 6 und mehr Tage sind, gehen nicht in die Entdeckung. Zwei unabhängige Mittel bewegen sich schon durch ihre Trägheit gemeinsam.
4. **Niveauwechsel (AN-04):** Die Strafe richtet sich nach der Langzeitvarianz einer AR(1)-Reihe statt nach dem Tagesrauschen. Gemessen bei einem Jahr: 1–4 % Fehlalarme, ein echter Sprung von 1,5 Standardabweichungen wird in 93 % gefunden (bei Autokorrelation 0,6).
5. **Jahreszeit (AN-05):** Vor dem Vergleich wird der Trend entfernt (gleitendes Jahresmittel). Und nicht nur Winter gegen Sommer, auch Sommer gegen den folgenden Winter muss in dieselbe Richtung zeigen. Ein Trend dreht nicht um, eine Jahreszeit schon. Gemessen: reiner Trend 0–1 % Meldungen, Jahreszeit mit gleich starkem Trend 79 %. Die Annahme in ADR-0095 ist korrigiert.
6. **Zyklus (AN-06):** Mindestens 6 Zyklen statt 3, dazu ein Vergleich mit dem Zufall. Die beiden Fenster werden 199-mal auf andere Zyklustage verschoben (fester Seed). Danach folgt Benjamini-Hochberg über alle Werte. Gemessen: 1–3 % Fehlalarme.
7. **Trend über 30 Tage (AN-07):** Nur noch für Werte mit Autokorrelation unter 0,5. Für träge Werte gab der Mann-Kendall-Test dort 8–14 % Fehlalarme, ab 90 Tagen rund 5 %.
8. **Normalbereich (AN-08, FA-06):**
   - Ein Hinweis braucht das 7-Tage-Mittel an drei aufeinanderfolgenden Tagen außerhalb des Bereichs.
   - „Zeit zum Erholen“ kommt nur, wenn zwei Werte zugleich so liegen, darunter HRV oder Ruhepuls; das ist dieselbe Bedingung wie beim Hinweis.
   - Gemessen bei stabilen Werten (Autokorrelation 0,3): an 3 % der Tage statt 11 %.
   - Die Evidenzart des Rats heißt jetzt ehrlich „Trainingssteuerung im Sport aus kleinen Studien“.
9. **Laufender Tag (AN-09):** Auch die Tageszusammenfassungen von Polar, Garmin-Trinkmenge, Habitify, Todoist und ClickUp zählen erst, wenn der Tag vorbei ist. Ein beendetes Training zählt weiter sofort.
10. **Für Fachleute (FA-04, FA-05):**
    - Karte und Block „Übliche Bereiche“ zeigen dasselbe 7-Tage-Mittel, mit dem Tag, bis zu dem es reicht.
    - Ist der letzte Wert älter als eine Woche, steht dort „letzter Stand vom …“ ohne Zustand, rot „seit N Tagen keine neuen Werte“. Die Übersichtstabelle zeigt solche Werte grau mit Datum.
11. **Sprache (AN-15, UXP-07):**
    - Kein Pfeil und kein „meist“ mehr. Neu: „Wenn **A** höher war, war **B** am nächsten Tag häufiger niedriger: an etwa 60 von 100 Tagen.“ Die Zahl ist 50 + arcsin(r)/π · 100, eine natürliche Häufigkeit.
    - Am einzelnen Fund steht „Gemeinsam beobachtet, kein Beweis für eine Ursache.“

## Nicht geändert

- **Surrogat-Test mit zirkulärer Verschiebung** (Ebisuzaki 1997): Er wäre für nicht-AR(1)-artige Reihen noch genauer. Er kostet aber das Hundertfache an Rechenzeit, und die gemessenen Raten mit AR(1)-Fehlern genügen.
- **Abweichungsliste für Fachleute:** Mit Punkt 8 wird sie kürzer. Ob sie bleibt, entscheidet der Betreiberschalter aus AP 4.
- **AN-10 bis AN-13, AN-16, AN-18** (SRI, Nickerchen, Energiebilanz, Streudiagramm, Sen-Grenze, eine Quelle): niedrigere Schwere, nicht Teil von AP 3 des Auftrags. Sie stehen als offene Punkte in `docs/stand.md`.

## Folgen

- Weniger Funde, und die übrigen halten. Wer weniger als 90 Tage Daten hat, sieht in „Entdecken“ nichts mehr. Die Seite sagt das.
- Die Entdeckung rechnet etwas länger: rund 4 ms je Test statt 2 ms. Sie läuft nachts im Worker.
- Gespeicherte Analysen behalten ihre alten Ergebnisse bis zum nächsten Lauf, also bis zur nächsten Nacht.
