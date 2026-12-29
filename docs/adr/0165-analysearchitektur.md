# ADR-0165: Analysearchitektur – geprüfte Statistik, Testfamilien aus Merkmal-Beschreibungen, neue Fragearten

- Status: Angenommen
- Datum: 2026-12-12
- Ändert: [ADR-0017](0017-analyse-engine.md), [ADR-0105](0105-statistik-kalibriert.md), [ADR-0095](0095-zeitliche-muster.md), [ADR-0156](0156-belegte-zusammenhaenge-in-den-analysen.md)

## Kontext

Ben hat verlangt, alle Regeln der Analysen auf Sinnhaftigkeit zu prüfen: keine Artefakte oder statistischen Fehler, aber auch keine zu engen Regeln, und vorher alle Annahmen über Statistik zu prüfen. Daraus soll eine Architektur entstehen, die sich weiterentwickeln lässt.

Vorgehen am 2026-12-12:
1. Unabhängige Prüfung des gesamten Codes (`src/analysis/`) mit Simulationen auf synthetischen Reihen, ohne Kenntnis meiner Einschätzung.
2. Literaturrecherche zu Statistik einzelner Personen und zur Physiologie hinter den Regeln (Quellen unten).
3. Die wichtigsten Befunde habe ich mit eigenen, unabhängig geschriebenen Simulationen nachgerechnet. Sie bestätigen sich.

### Was hält (Annahmen, die geprüft und richtig sind)

- Nachbartage sind nicht unabhängig. Regression mit AR(1)-Fehlern (Prais-Winsten, nur aus aufeinanderfolgenden Kalendertagen geschätzt, Lücken nie überbrückt) mit t-Verteilung ist kalibriert: 5,3 % Fehlalarme bei nominell 5 %, auch bei gemischt trägen Reihen und Lücken nur leicht darüber. Newey-West wäre bei hoher Autokorrelation zu sicher (Turner et al. 2021; Kiefer & Vogelsang 2005).
- Trend und Wochentag herausrechnen schützt vor Scheinzusammenhängen (Granger & Newbold 1974). Werte, die nur Jahreszeit sind, nicht Tag für Tag zu vergleichen, ist richtig.
- Benjamini-Hochberg statt Benjamini-Yekutieli: Die Abhängigkeit zwischen den Tests ist überwiegend positiv, dafür hält BH die Falschfund-Rate (Benjamini & Yekutieli 2001). BY wäre um den Faktor ln(m) ≈ 8 zu streng.
- Holm über die Versätze einer einzelnen Frage, Mann-Kendall mit Yue-Wang-Korrektur und Sen-Steigung, Niveausprünge mit Langzeitvarianz und Mindestabschnitt, die Zyklusfenster vorab festgelegt, eine eigene vorab festgelegte Familie für Zusammenhänge aus Studien, Nachtwerte auf dem Aufwachtag, laufender Tag erst nach Tagesende, Therapiewerte erst ab Therapiebeginn, log-HRV mit 7-Tage-Mittel gegen eine Grundlinie (Plews et al. 2012, 2013; Buchheit 2014).

### Was nicht hält (gemessen, nachgerechnet)

| Befund | Gemessen (Prüfung / Nachrechnung) |
|---|---|
| Nur ein Zusammenhang am selben Tag, gemeldet als „X am Vortag → Y“, wenn X träger ist als Y | 67–94 % / 80 % |
| Die Stärke ist keine Korrelation: Steigung je Standardabweichung, aufgebläht, wenn X überwiegend Jahreszeit ist (wahr: r ≈ 0,29) | bis 1,14 / 0,65 |
| Zwei unabhängige Werte, die das Gerät selbst über 7 Tage mittelt (HRV-Wochenmittel, Polar-Belastung, Fragebögen mit 2 Wochen Rückblick) | 20 % / 23 % Fehlalarme |
| Krankheit bewegt beide Werte, ohne weiteren Zusammenhang | 35 % / 57 % Fehlalarme |
| Üblicher Bereich: ein stabiler Wert liegt „seit 3 Tagen außerhalb“ an … der Tage | 15–45 % / 15–43 % (ADR-0105 nannte 3 %: gemessen war dort nur der gemeinsame Hinweis aus zwei Werten) |
| Erwartete und berechnete Paare bleiben in der Familie der Entdeckung: Anteil falscher Funde unter den übrigen | bis 48–66 % statt 10 % |
| Zyklus: Zufallsvergleich mit 199 Ziehungen aus nur 16 möglichen Verschiebungen | p ≤ 0,01 in 8,7 % statt 1 % |
| „Rhythmus“ in trägen Reihen ohne Rhythmus | 21 % |
| Schicht: Kruskal-Wallis auf zeitlich gebündelten Gruppen | zu sicher |
| Prüfung „beide Hälften zeigen in dieselbe Richtung“ mit unbereinigter Korrelation | schwach, vom Trend beherrscht |
| Seitentext nennt Newey-West, gerechnet wird mit AR(1)-GLS | falsch dokumentiert |

### Was zu eng ist

- Die Familienregel: Werte desselben groben Bereichs werden nie verglichen, auch wenn sie unabhängig gemessen sind (Blutdruck ↔ Ruhepuls, Temperatur ↔ Ruhepuls, Gewicht ↔ Kopfschmerz, Muskelkater ↔ Training, Aktivitäten ↔ Stimmung, Schlaftagebuch ↔ Uhr). Umgekehrt werden gleiche Messungen über Familiengrenzen hinweg doch verglichen (Puls im Schlaf ↔ Ruhepuls aus demselben Sensor).
- Seltene Ereignisse an weniger als 20 % der Tage (Kopfschmerz, Alkohol, Krankheit) fallen ganz heraus.
- „Großer Sprung“ und „großer Trend“ teilen durch eine Streuung, die den Sprung selbst enthält: Ein Sprung kann nie über 2 Standardabweichungen kommen.
- Die Studienfamilie testet zweiseitig, obwohl die Richtung vorher bekannt ist, und testet Zusammenhänge über Wochen oder Jahre auf Tagesebene.
- Verläufe und die Jahreszeit sind gar nicht fragbar (siehe Gespräch vom 2026-12-12).

## Entscheidung: die Architektur

Die Analyse besteht aus sechs Schichten. Jede Schicht hat eine Aufgabe, und spätere Erweiterungen hängen sich an eine Schicht an, statt Regeln quer zu verteilen.

### 1. Merkmale mit Beschreibung (`features.py`)

Jedes Merkmal beschreibt, was es ist, nicht nur, wozu es gehört:
- **Messung** (`measure`): welches Gerät oder welche Sitzung es erzeugt (Uhr in der Nacht, Blutdruckmanschette, Tagebuch am Abend, CPAP …). Feiner als der Bereich.
- **Signal** (`signal`): das Rohsignal (Puls-Sensor der Uhr, Beschleunigung …). Zwei Merkmale aus demselben Signal in derselben Zeit sind keine unabhängige Beobachtung.
- **Fenster** (`window`): über wie viele Tage es selbst gemittelt ist, auch wenn das Gerät mittelt.
- **Skala** (`scale`): stetig, Anzahl, Stufe (0–3), ja/nein.
- **Berechnet aus** (`inputs`): wie bisher.

Der Bereich (`family`) bleibt für die Anzeige und die Freigaben.

### 2. Was gar nicht getestet wird (`pairs.py`)

Ein Paar wird nur gebildet, wenn es eine echte Frage ist. Nicht gebildet werden:
- gleiche Messung oder gleiches Signal am selben Tag, berechnet aus, gleiche Sitzung, Duplikate;
- Mittel über 6 und mehr Tage, auch vom Gerät;
- Wetter als Folge eines persönlichen Werts;
- Werte, die nur Jahreszeit sind (für Tagesfragen).

Erwartbare Paare (längere Nacht → längere Maskenzeit) bilden eine eigene Familie „erwartet“: Sie verdünnen die Entdeckung nicht und werden als Bestätigung gezeigt. Gleiche Bereiche sind kein Ausschlussgrund mehr.

### 3. Störgrößen, einmal für alle Verfahren (`confounders.py`)

- Langsamer Verlauf und Wochentag wie bisher.
- **Krankheit:** Tage einer Krankheitsphase sowie 3 Tage davor und 7 Tage danach fallen aus Zusammenhängen, Normalbereichen und Vergleichen heraus (Mishra et al. 2020, Natarajan et al. 2020, Radin et al. 2021).
- Gerätewechsel wie bisher. Spätere Erweiterungen (Zyklusphase als Störgröße, Reisen, Zeitumstellung) hängen sich hier an.

### 4. Ein Modellkern (`model.py`)

- Regression mit AR(1)-Fehlern wie bisher, mit beliebig vielen Kontrollgrößen.
- **Versatz k wird immer gegeben X an den Tagen 0 … k−1 geschätzt** (verteilter Versatz). Ein Zusammenhang am selben Tag kann dann nicht mehr als „am Vortag“ erscheinen.
- **Stärke = partielle Korrelation** r = t / √(t² + df), mit Bereich aus den Grenzen des Koeffizienten. Daraus „an etwa N von 100 Tagen“.
- Stufen der Stärke für Tageszusammenhänge innerhalb einer Person: sehr schwach < 0,1 ≤ schwach < 0,2 ≤ mäßig < 0,3 ≤ deutlich. Solche Zusammenhänge liegen typischerweise bei 0,1–0,25; die alten Stufen (0,1/0,3/0,5) passten zur aufgeblähten Größe.

### 5. Testfamilien und Fehlerkontrolle (`families.py`)

- **Belegt** (Studien, ADR-0156): vorab festgelegt, **einseitig in der Richtung der Studien**. Nur Regeln auf Tagesebene; Regeln über Wochen oder Jahre werden nicht auf Tagesebene getestet.
- **Erwartet:** eigene Familie (siehe 2).
- **Entdeckung:** Fehlerkontrolle **je Paar** statt je Versatz (Benjamini & Bogomolov 2014): je Paar ein Simes-Wert über die Versätze, Benjamini-Hochberg über die Paare (10 %), dann die Versätze der gewählten Paare auf dem angepassten Niveau. Die Einheit der Fehlerkontrolle ist die Einheit, die die Seite zeigt.
- **Stabilität:** dasselbe Modell auf beiden Hälften der Daten, gleiche Richtung in beiden.
- **Seltene Ereignisse** (ja/nein, Anzahl) nehmen teil, wenn sie an mindestens 10 Tagen auftreten und an mindestens 10 Tagen nicht.

### 6. Fragearten (`recipes.py`, je eine Methode)

Bestehend, korrigiert:
- **Üblicher Bereich:** die Grenzen aus der Streuung der 7-Tage-Mittel der Grundlinie, so kalibriert, dass ein stabiler Wert höchstens an etwa 5 % der Tage dauerhaft auf der ungünstigen Seite liegt.
- **Zyklus:** je Zyklus eine eigene zufällige Verschiebung (großer Vergleichsraum).
- **Schicht:** Modellkern mit Schicht als Kontrollgröße statt Kruskal-Wallis.
- **Rhythmus:** nur noch der Wochenrhythmus (eigene Prüfung); allgemeine „Rhythmen“ entfallen.
- **Sprung und Trend:** Größe gegen die Streuung innerhalb der Abschnitte.

Neu:
- **Vorher und nachher an bekannten Ereignissen** (unterbrochene Zeitreihe, Bernal et al. 2017; Wagner et al. 2002): Beginn oder Ende eines Medikaments (regelmäßig genommen), Beginn einer CPAP-Therapie, Rauchstopp. Die Bausteine melden ihre Ereignisse über `analysis.events.event_sources`; der Worker sieht nur Tag, Art und Kennung, den Namen setzt erst die Webseite ein.
  - **Beschreibend, nicht getestet.** Geprüft am 2026-12-12: Ein Test mit fester Fehlerrate gab entweder 9–33 % Fehlalarme (bei langsam wandernden Werten) oder fand eine echte Änderung um eine Standardabweichung nur in 14–39 %. Ein einzelnes Ereignis bei einer Person ist ein einziger Vergleich; das deckt sich mit Turner et al. 2021 (Intervalle meist zu eng).
  - Stattdessen der **persönliche Maßstab**: Mittel der 28 Tage danach gegen die 28 Tage davor (die 3 Tage direkt davor ausgelassen, Regression zur Mitte), verglichen mit derselben Differenz an allen anderen Tagen der Person. Die Seite sagt: „Einen so großen Unterschied gab es an N von 100 anderen Tagen.“ Als „ungewöhnlich“ markiert, was nach Benjamini-Hochberg über die Werte eines Ereignisses (10 %) bleibt. Gemessen: Ein Wert ohne Änderung liegt mit einem Jahr Daten in etwa 7 % der Fälle im äußeren 5-%-Bereich; eine Änderung um 2 Standardabweichungen wird fast immer erkannt.
  - Braucht 14 Tage auf jeder Seite und mindestens 60 Vergleichstage (einige Monate Vorgeschichte).
- **Jahreszeiten:** fünf vorab festgelegte Paare, mit einer Geraden über die ganze Zeit (für langsame Veränderungen), dem Wochentag und AR(1)-Fehlern:
  - Aufwachen an freien Tagen ↔ Sonnenaufgang, beides in Normalzeit (ohne Sommerzeit), die 14 Tage nach jeder Zeitumstellung ausgelassen (Roenneberg et al. 2007; Kantermann et al. 2007). Freie Tage: laut Schichtplan, sonst Wochenende.
  - Tageslänge ↔ Schlafdauer (Scott et al. 2025), Tageslänge ↔ Ruhepuls (Quer et al. 2020), Temperatur ↔ Blutdruck oben und unten (Stergiou et al. 2020).
  - **Erst ab zwei vollen Jahren**, und deutlich nur, wenn der Zusammenhang **in jedem einzelnen Jahr** in dieselbe Richtung zeigt (p < 0,05). Geprüft am 2026-12-12: Mit einem Jahr erschien eine langsame Drift in 30–60 % als Jahreszeit, ein Trend in bis zu 92 %. Mit zwei Jahren und dieser Bedingung: Drift 3–6 %, Trend 0 %, ein deutlicher Effekt in 96–100 %, ein schwacher in 17–53 %.
  - Der Text sagt, dass sich Licht, Temperatur, Ferien und Gewohnheiten nicht trennen lassen.

### Kalibrierung als Abnahme

Jede Methode hat in `tests/test_calibration.py` eine Null-Prüfung (Fehlalarme) und eine Stärke-Prüfung (findet sie einen echten Effekt?) mit festen Seeds. Neu abgedeckt: geglättete Reihen, unterschiedlich träge Reihen, Krankheit als gemeinsame Ursache, seltene Ereignisse. Eine Änderung an einer Schwelle braucht eine gemessene Zahl.

## Stufen

1. **Fehler beheben:** Modellkern (verteilter Versatz, partielle Korrelation), Krankheit als Störgröße, Gerätemittel ausschließen, üblicher Bereich, Zyklus, Schicht, Rhythmus, Hälften, Sprung- und Trendgröße, Seitentexte.
2. **Testfamilien:** Merkmal-Beschreibungen, Paarbildung statt Familienregel, Fehlerkontrolle je Paar, erwartete Paare getrennt, Studienfamilie einseitig und nur auf Tagesebene, seltene Ereignisse.
3. **Neue Fragearten:** Vorher und nachher (beschreibend, mit persönlichem Maßstab), Jahreszeiten (ab zwei Jahren).

## Nachtrag 2026-12-12: die offenen Punkte umgesetzt

Auf Bens Auftrag („setze alle diesbezüglich offenen Punkte um“), jeder Punkt gemessen:

1. **Überschätzte Stärken** („Fluch des Gewinners“): Was den Test besteht, ist im Mittel überschätzt. Ein einfaches Normalmodell über alle Tests hat echte Funde unter ihre wahre Größe gezogen (Verzerrung −0,23), weil fast alle wahren Effekte null sind. Stattdessen die **Tweedie-Formel** (Efron 2011): erwarteter wahrer Wert = t + d/dt log f(t), f die Dichte aller Teststatistiken des Laufs. Gemessen: Die Überschätzung des Gefundenen sinkt um 30–40 % und wächst nie. Ab 200 Tests eines Laufs; die Testentscheidung bleibt, nur die gezeigte Stärke wird korrigiert (`methods.shrink`). Entgegen meiner früheren Annahme braucht es dafür keine weiteren gespeicherten Läufe.
2. **Ausdrückliche Nullen:** Im Kopfschmerz-Tagebuch „Heute keine Kopfschmerzen“ (auch für einen früheren Tag, zurücknehmbar). Ein solcher Tag wird zu 0 Attacken und 0 Akutmittel. Erst damit unterscheidet die Analyse „kein Kopfschmerz“ von „nichts notiert“. Die Monatszählung zählt weiter nur Tage mit Attacken.
3. **Wochentagsgröße:** Die sieben Mittelwerte werden um ihren Zufallsanteil zur Mitte gezogen (James-Stein). Ohne Muster: Größe 0,04–0,12 statt 0,33–0,88; ein Wochenendmuster von 0,6 wird mit 0,44–0,63 erkannt.
4. **Zyklusphase als Störgröße** (`confounders.luteal`, ab 3 Zyklen von 21–40 Tagen; Lutealphase = die 14 Tage vor der nächsten Periode):
   - In Zusammenhängen eine Kontrollgröße: Zwei Werte, die nur dem Zyklus folgen, sahen in 39 % verbunden aus, mit Kontrolle in 6 %.
   - Im üblichen Bereich für Ruhepuls und HRV wird die übliche Verschiebung der Lutealphase vorher herausgerechnet: Ohne das fielen 87 % der Tage „über dem Bereich“ in die zweite Zyklushälfte, mit ihm 48 % (ihr Anteil an den Tagen). Echte Veränderungen werden gleich gut erkannt (82 % / 79 %). Die Seite sagt, dass der Zyklus berücksichtigt ist.

Weiterhin bewusst nicht:
- **AR(p) statt AR(1):** Mit Trend und Wochentag genügt AR(1) in den Messungen; geglättete Reihen werden ausgeschlossen statt modelliert.
- **Persönliche Null-Verteilung** für die ganze Entdeckung (auf zeitlich verschobenen Kopien): ein Vielfaches an Rechenzeit; die Kalibrierung hält ohne sie.
- **Netzwerkmodelle (VAR):** bei 75–100 Tagen nicht verlässlich (Mansueto et al. 2023).

## Folgen

- Weniger falsche Funde, aber auch neue echte: Werte innerhalb eines Bereichs, seltene Ereignisse, Jahreszeit, Vorher-nachher.
- Die Stärken werden kleiner (partielle Korrelation statt aufgeblähter Steigung); die Stufen sind angepasst.
- Gespeicherte Analysen werden beim nächsten Lauf neu gerechnet (Versionen der Rezepte erhöht).

## Quellen

Statistik: Granger & Newbold 1974 (doi:10.1016/0304-4076(74)90034-7); Haugh 1976 (doi:10.1080/01621459.1976.10480353); Benjamini & Hochberg 1995; Benjamini & Yekutieli 2001 (doi:10.1214/aos/1013699998); Benjamini & Bogomolov 2014 (doi:10.1111/rssb.12028); Kiefer & Vogelsang 2005; Turner et al. 2021 (doi:10.1186/s12874-021-01364-0); Wagner et al. 2002 (doi:10.1046/j.1365-2710.2002.00430.x); Bernal, Cummins & Gasparrini 2017 (doi:10.1093/ije/dyw098); Yue & Wang 2004 (doi:10.1023/B:WARM.0000043140.61082.60); Killick et al. 2012 (doi:10.1080/01621459.2012.737745); Mansueto et al. 2023 (doi:10.1037/met0000466).

Statistik, Nachtrag: Efron 2011 (doi:10.1198/jasa.2011.tm11181); Simes 1986.

Physiologie und Kontext: Goodale et al. 2019 (doi:10.2196/13404); Alzueta et al. 2022 (doi:10.2147/IJWH.S341917); Plews et al. 2012 (doi:10.1007/s00421-012-2354-4), 2013 (doi:10.1007/s40279-013-0071-8); Mishra et al. 2020 (doi:10.1038/s41551-020-00640-6); Natarajan et al. 2020 (doi:10.1038/s41746-020-00363-7); Radin et al. 2021 (doi:10.1001/jamanetworkopen.2021.15959); Roenneberg, Kumar & Merrow 2007 (doi:10.1016/j.cub.2006.12.011); Kantermann et al. 2007 (doi:10.1016/j.cub.2007.10.025); Scott et al. 2025 (doi:10.1093/sleep/zsaf099); Minor et al. 2022 (doi:10.1016/j.oneear.2022.04.008); Stergiou et al. 2020 (doi:10.1097/HJH.0000000000002341); Stanley, Peake & Buchheit 2013 (doi:10.1007/s40279-013-0083-4); Shilaih et al. 2017 (doi:10.1038/s41598-017-01433-9).
