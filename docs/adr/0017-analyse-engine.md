# ADR-0017: Analyse-Engine (Baustein 3)

- Status: Angenommen (2026-12-02, Ben: „mach alles so wie vorgeschlagen“; Rezepte wählt der Nutzer oder ein Servicenutzer, die Engine erledigt sie)
- Datum: 2026-12-02
- Baut auf: [ADR-0015](0015-gemeinsames-modell-umsetzung.md) (gemeinsames Modell, Nachtrag „Auswertungen sind neu berechenbare Ableitungen“), [ADR-0016](0016-verknuepfung-waehlbare-verfahren.md) (austauschbare, versionierte Verfahren)
- Geändert durch: [ADR-0105](0105-statistik-kalibriert.md), [ADR-0165](0165-analysearchitektur.md)

## Kontext

Die Analyse ist für Ben einer der wertvollsten Teile von kindly. Vorbild ist Exist.io: Es findet Zusammenhänge zwischen Tagesdaten und zeigt sie mit Stärke und „Konfidenz“ ([Exist](https://kb.exist.io/article/37-what-are-correlations)). kindly soll weiter gehen:

- **Entdecken:** Die Engine sucht bisher unbekannte Zusammenhänge.
- **Experimentieren:** Nutzer stellen eigene Fragen und planen Selbstversuche.
- **Auf Anweisung:** Ein Nutzer oder ein Servicenutzer wählt ein Rezept, die Engine erledigt es.

### Recherche (2026-12-02)

- **Es gibt keine fertige, einbaubare Engine für persönliche Gesundheitsdaten.**
  - Exist.io und Welltory sind geschlossene Produkte.
  - Open mHealth (Shimmer, Granola) wird seit Jahren kaum gepflegt ([Google Group](https://groups.google.com/g/omh-developers/c/3P3Dxr0e2Yc)).
  - StudyU (HPI) ist eine Plattform für N-of-1-Studien, keine Engine ([JMIR 2022](https://www.jmir.org/2022/7/e35884)).
- **Bausteine gibt es:** numpy, pandas, SciPy, statsmodels (alle BSD) für Rechnen und Statistik; DuckDB (MIT, seit 1.4 mit verschlüsselten Dateien, [DuckDB](https://duckdb.org/2025/11/19/encryption-in-duckdb)) für große Analysedaten; DoWhy (MIT) für Kausalfragen.
- **Ausgeschlossen:**
  - Tigramite (PCMCI), das bekannteste Verfahren für Kausalität in Zeitreihen: Es steht unter GPL-3 ([GitHub](https://github.com/jakobrunge/tigramite)).
  - TimescaleDB mit fortlaufenden Aggregaten: eigene, nicht freie Lizenz ([Tiger Data](https://www.tigerdata.com/docs/about/latest/timescaledb-editions)).
- **Fallen bei Daten eines einzelnen Menschen** ([Daza 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6087468), [Übersicht](https://pmc.ncbi.nlm.nih.gov/articles/PMC7889002)):
  - Aufeinanderfolgende Tage hängen zusammen (Autokorrelation). Einfache Tests überschätzen dadurch ihre Sicherheit.
  - Trends und Störgrößen erzeugen Scheinzusammenhänge.
  - Wer viele Paare prüft, findet immer etwas. Das verlangt eine Kontrolle der Falschentdeckungsrate ([Übersicht](https://pmc.ncbi.nlm.nih.gov/articles/PMC4894362)).

## Entscheidung

### 1. Zwei Betriebsarten, eine Engine

- **Entdecken:** Ein Rezept prüft systematisch alle sinnvollen Paare von Merkmalen, mit Zeitversatz.
- **Experimentieren:** Rezepte mit gewählten Merkmalen und Parametern. Später kommen Selbstversuche dazu.

### 2. Schicht 5: Analyse-Datenbasis

- **Merkmal-Katalog** (`analysis/features.py`):
  - Ein Merkmal ist eine abgeleitete Tagesgröße mit Code, Namen, Bereich (wie bei Freigaben) und Version. Beispiele: Schlafdauer, Trainingsvolumen, CPAP-Nutzung, Wochentag.
  - Die Merkmale werden aus dem gemeinsamen Modell berechnet, wie Mapper und Verknüpfungsverfahren: rein und versioniert.
- **Tagesmatrix:**
  - Gespeichert in PostgreSQL in der Tabelle `feature_value`, je Person, Merkmal und Tag ein Wert, mit derselben Zeilentrennung (RLS) wie alle Gesundheitsdaten.
  - Das „lange“ Format braucht für neue Merkmale keine Migration. Die Engine macht daraus bei Bedarf eine Matrix.
- **Neu berechnet** wird vor jedem Auftrag, für die Person des Auftrags (Worker). So rechnet eine Analyse immer auf dem aktuellen Stand, auch nach eigenen Eingaben, und es gibt keinen zweiten Weg, der veralten kann. Bei Tagesdaten dauert das Sekundenbruchteile.
- **Ereignisse** (Training → folgende Nacht) sind zunächst Merkmale mit Zeitversatz. Ereignisse mit eigenem Fenster (z. B. 90 Tage vor einer Blutabnahme) folgen bei Bedarf als eigene Tabelle.
- **DuckDB** (eine verschlüsselte Datei je Person) kommt erst mit Zeitreihen im Minuten- oder Sekundentakt. Die Engine liest nur über `analysis/data.py`, damit der Wechsel nur diese eine Stelle betrifft.

### 3. Rezepte und Aufträge

- **Rezept:** eine Vorlage im Code mit Name, Beschreibung, Verfahren, Parametern (Grenzen, Voreinstellungen) und Version.
- **Auftrag (`analysis_run`):** Rezept, Version, gewählte Parameter, wer beauftragt hat (`person` oder `service`), Zustand, Datenstand und Ergebnis.
- **Ablauf:**
  - Der Worker holt wartende Aufträge, wie bei Uploads: Er darf über alle Personen hinweg nur sehen, dass etwas wartet.
  - Gerechnet wird dann im Kontext der jeweiligen Person.
- **Wiederholbarkeit:** Jedes Ergebnis lässt sich wiederholen (Rezept, Versionen, Datenstand). Ändert sich ein Verfahren, steigt seine Version, und alte Ergebnisse zeigen die alte Version an.
- **Servicenutzer (ADR-0014, vorgesehen):** Sie stellen Aufträge über dieselbe Schnittstelle, für Personen, die es erlaubt haben. Anmeldung und Erlaubnis kommen mit den Servicenutzern selbst. Bis dahin beauftragt nur die Person.

### 4. Verfahren (erste Ausbaustufe)

Alle Verfahren rechnen auf der Tagesmatrix und berücksichtigen die Eigenheiten persönlicher Zeitreihen:

- **Zusammenhang mit Zeitversatz:**
  - Regression von Y auf X am selben Tag oder 1 bis 3 Tage vorher.
  - Trend und Wochentag werden herausgerechnet.
  - Die Standardfehler sind robust gegen Autokorrelation (Newey-West, statsmodels).
  - Ausgabe: Stärke (standardisiert), Vertrauensbereich, Anzahl der Tage, p-Wert.
- **Gruppenvergleich:** Y an Tagen mit gegenüber ohne Bedingung (z. B. Training am Vortag). Gleiches Modell, Unterschied mit Vertrauensbereich.
- **Entdeckungs-Lauf:**
  - Alle Paare aus verschiedenen Merkmalsfamilien, mit Zeitversatz 0 bis 2.
  - Kontrolle der Falschentdeckungsrate (Benjamini-Hochberg).
  - Stabilitätsprüfung: Das Vorzeichen muss in der ersten und in der zweiten Hälfte der Daten gleich sein.
  - Ergebnisse sind **Hypothesen**, keine Befunde.
- **Mindestmengen:** Unter 30 gemeinsamen Tagen rechnet ein Verfahren nicht. Es sagt dann, was fehlt.

### 5. Ergebnisse ehrlich formulieren

- **Immer** mit Datenmenge und Unsicherheit.
- **Nie als Ursache oder Empfehlung:** „fiel zusammen mit“, nicht „liegt an“.
- Ab wann Hinweise medizinisch heikel werden, gehört zur juristischen Prüfung vor dem Produktivbetrieb.

### 5a. Nachtrag 2026-12-02: abgeleitete Merkmale und Normalwert

Die Entdeckung ist nur so gut wie ihre Merkmale. Dazu gekommen (alle Version 1, rein aus dem gemeinsamen Modell berechnet):

| Merkmal | Familie | Berechnung |
|---|---|---|
| Einschlafen, Aufwachen | Schlafzeitpunkt | Hauptschlaf der Nacht (verlässlichste Quelle, dann der längste, mindestens 2 Stunden) in Ortszeit, als Minuten ab Mitternacht des Aufwachtags (23:30 = −30). Zeitumstellungen werden über die Zeitzone richtig gerechnet. |
| Unregelmäßigkeit des Schlafs | Schlafzeitpunkt | Streuung (Standardabweichung) der Schlafmitte über die Nacht und die sechs davor, mindestens fünf Nächte bekannt. Einfacher als der „Sleep Regularity Index“, braucht keine Minutendaten. |
| Trainingsminuten der letzten 7 Tage | Training | Summe der Trainingsdauer (ohne Doppelzählung) über 7 Tage; Tage ohne Training zählen 0. |
| Tage seit dem letzten Training | Training | 0 am Trainingstag, dann 1, 2, … |
| Anteil des Schlafs mit CPAP-Maske | Atmung | Überlappung der Masken-Zeiten mit dem Hauptschlaf. Nächte ohne Maske im CPAP-Zeitraum zählen 0 %. |

- Der Schlafzeitpunkt ist eine eigene Familie: „später ins Bett → weniger Tiefschlaf“ ist eine echte Frage, kein Rechen-Artefakt.
- Der CPAP-Anteil hängt teilweise von der Schlafdauer ab (sie steht im Nenner). Ein Zusammenhang zwischen beiden ist deshalb mit Vorsicht zu lesen.
- **Vergleich mit dem Normalwert** (Parameter in „Entdecken“ und „Hängt Y mit X zusammen?“, Voreinstellung aus): Jeder Wert zählt als Abweichung vom Median der gewählten Zahl von Tagen davor. So zählt eine langsame Veränderung des eigenen Normalwerts nicht mit. Ja/Nein-Merkmale bleiben unverändert. Beide Rezepte haben dadurch Version 2.

### 5b. Nachtrag 2026-12-02: Ergebnisse übersichtlich zeigen

Anlass: Ben fand die Ergebnisseite „viel zu unübersichtlich“ (lange Tabelle, gleich gebaute lange Sätze, vier Zahlenspalten, Erwartbares wie „Trainingstag ↔ aktive Kalorien“ ganz oben).

**Was die Forschung dazu sagt:**
- Jones & Kelly 2018 haben Exist.io 3 Monate mit 20 Personen untersucht ([Human-Computer Interaction 33(1)](https://researchportal.bath.ac.uk/en/publications/dealing-with-information-overload-in-multifaceted-personal-inform/)). Nur nach Signifikanz gefiltert, war ein großer Teil der gezeigten Zusammenhänge für die Nutzer uninteressant. Mit zusätzlichen automatischen Filtern zeigte Exist rund 55 % weniger Zusammenhänge, und rund 81 % der gezeigten galten als interessant (34 Prozentpunkte mehr als mit „p < 0,05“ allein).
- Progressive Offenlegung: zuerst das Wichtigste, Einzelheiten erst auf Wunsch ([Decision Lab](https://thedecisionlab.com/reference-guide/design/progressive-disclosure)). Tabellen helfen nur, wenn man Werte wirklich vergleichen will ([NN/g](https://nngroup.com/articles/data-tables)).
- Angaben zur Unsicherheit verstehen viele Laien nur begrenzt ([JMIR 2020](https://www.jmir.org/2020/8/e15899/)). Wörter und eine einfache Stärke-Anzeige tragen mehr als Zahlen; die Zahlen bleiben für Interessierte da.
- Menschen, die ihre Daten selbst erfassen, verstehen zeitliche Vergleiche am besten, wenn klar ist, was wann war ([Choe et al. 2017](https://terpconnect.umd.edu/~choe/download/PervasiveHealth-2017-Choe-VisualizedSelf.pdf)).

**Entscheidung:**
- **Hauptliste:** nur Zusammenhänge, die in beiden Datenhälften gleich gerichtet sind und nicht schon aus der Berechnung folgen. Gruppiert nach den beiden Bereichen (z. B. „Atmung (CPAP) · Herz und Kreislauf“), stärkste Gruppe zuerst, je Gruppe 3 sichtbar, der Rest aufklappbar.
- **Erwartbares** (am selben Tag Training ↔ Aktivität, Schlaf ↔ Schlafzeiten) und **Instabiles** stehen eingeklappt unter „Außerdem gefunden“. Welche Bereiche als erwartbar gelten, steht in `analysis/features.py` (`EXPECTED_SAME_DAY`).
- **Eine kurze Zeile je Zusammenhang** in zeitlicher Reihenfolge: „**Ruhepuls** höher → in der Nacht darauf **AHI** höher“, dazu ein Stärke-Balken mit Wort (sehr schwach … deutlich, oder „unklar“, wenn der 95-%-Bereich die 0 einschließt). Ein Klick zeigt die Zahlen.
- **Nächte gehören zum Aufwachtag.** Die Zeitangaben sagen „in derselben Nacht“, „in der Nacht darauf“, „am Tag danach“. Dabei fiel ein Fehler auf: ResMed legt Nachtwerte unter den Abend ab, die Uhr unter den Morgen. Dieselbe Nacht erschien deshalb als „einen Tag später“. Die Merkmale aus ResMed-Tageswerten zählen jetzt für den Aufwachtag (Merkmal-Version 2).
- Nachtrag zum Nachtrag (2026-12-02, [Garmin-Begriffe](../quellen/garmin-begriffe.md)): Garmins Stresswert ist eine Körperreaktion aus der HRV, kein erlebter Stress. Er bildet eine eigene Familie („Körperliche Stressreaktion (Garmin)“). Am selben Tag gelten seine Zusammenhänge mit Schlaf und mit Herz und Kreislauf als erwartbar: Der Tageswert enthält die Nacht, der Schlafwert enthält den Stresswert, und der Ruhepuls stammt aus demselben Pulssignal.
- Mit allen Garmin-Werten (2026-12-02) gibt es 72 Merkmale und rund 11.000 Prüfungen (ca. 50 s); rund 1.200 halten stand. Damit die Seite überschaubar bleibt:
  - Je Paar von Werten steht nur der stärkste Versatz in der Liste; die anderen nennt „Zahlen“.
  - In der Hauptliste stehen nur mäßige und deutliche Zusammenhänge; schwächere sind eingeklappt.
  - Offen sichtbar sind nur die 8 stärksten Bereichspaare mit je 3 Einträgen; der Rest ist eingeklappt.
  - Gespeichert werden bis zu 2.000 Funde, damit die Darstellung filtern kann.
  - In einem Testlauf bleiben gut 130 Einträge in der Hauptliste, davon 24 offen sichtbar.
- Einstellungen, Rezept-Version und die Zählungen stehen eingeklappt unter „Über diesen Auftrag“.
- Die Darstellung rechnet aus dem gespeicherten Ergebnis (`analysis/present.py`). Ältere Aufträge erscheinen deshalb ebenfalls in der neuen Form.

### 6. Später

1. Experimentier-Baukasten in der Oberfläche, Hypothesen markieren, Selbstversuche (N-of-1).
2. Zeitreihen mit DuckDB, Notebooks im Browser (marimo, Apache-2.0, oder JupyterLite, BSD-3; die Daten laufen auf dem Gerät der Person), Kausalverfahren (DoWhy).
3. Auswertungen über viele Personen: nur mit Datenspende (ADR-0009), eigene Entscheidung, juristische Prüfung.

### 7. Neue Abhängigkeiten (von Ben freigegeben)

numpy, pandas, SciPy, statsmodels (alle BSD-3). Mitgezogen werden patsy (BSD-2), formulaic, interface-meta, narwhals (MIT), python-dateutil (BSD-3), tzdata (Apache-2.0) und wrapt (BSD-2); alle stehen in `uv.lock`, `uv audit` prüft sie in der CI. Zusammen sind es rund 200 MB. Die Binärpakete von numpy und SciPy bringen OpenBLAS (BSD) und die Fortran-Laufzeit mit. Die Laufzeit steht unter GPL-3 mit „GCC Runtime Library Exception“, die genau dieses Mitliefern erlaubt; unser eigener Code bleibt davon unberührt.

## Alternativen

- **Fertige Plattform oder fertiges Produkt:** Es gibt keines, das einbaubar ist, unsere Daten bei uns lässt und versionierte, austauschbare Verfahren erlaubt.
- **Analyse direkt auf dem gemeinsamen Modell, ohne Datenbasis:** Jede Analyse müsste die Merkmale selbst ableiten. Entdeckungen über viele Paare wären dann langsam und uneinheitlich.
- **DuckDB oder ClickHouse von Anfang an:** Für Tagesdaten eines Menschen (etwa 1.000 Tage mal 200 Merkmale) ist PostgreSQL mehr als genug. Eine zweite Datenbank brächte Schlüssel- und Betriebsaufwand ohne Nutzen. Bei Zeitreihen ändert sich das.
- **Nutzer schreiben eigenen Code auf dem Server:** Wegen der Sicherheit ausgeschlossen. Notebooks laufen später im Browser.
- **Einfache Korrelationen wie Exist.io:** leicht zu bauen, liefern bei persönlichen Zeitreihen aber viele Scheinzusammenhänge.

## Konsequenzen

- **Neue Analysen** sind ein Merkmal oder ein Verfahren plus Rezept, ohne Umbau. Ändert sich, was ein Baustein liefert, steigt seine Version.
- **Größeres Image:** Die Statistik-Bibliotheken machen es spürbar größer. Gerechnet wird nur im Worker.
- **Ergebnisse sind Gesundheitsdaten:** gleiche Zeilentrennung, Export und Löschung wie alles andere.
- **Entdeckungen sind Hypothesen.** Die Oberfläche muss das deutlich machen.
