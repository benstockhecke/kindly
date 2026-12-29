# ADR-0156: Zusammenhänge, die Studien belegen, in den Analysen

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0017 (Analyse-Aufträge), ADR-0034 (Vorschläge nur aus qualifizierten Quellen), ADR-0155 (Assistent liest Analysen)
- Geändert durch: [ADR-0165](0165-analysearchitektur.md)

## Kontext

**Bisher:** Die Entdeckung von Zusammenhängen testet jedes Paar von Werten über bis zu drei Tage Verzögerung. Das sind schnell Tausende Tests. Damit Zufallsfunde nicht durchrutschen, kontrolliert sie die Falschentdeckungsrate über alle Tests (Benjamini-Hochberg). Ein Zusammenhang, den die Forschung längst kennt, etwa Alkohol am Abend und eine niedrigere HRV in der Nacht, muss dabei dieselbe hohe Hürde nehmen wie jede zufällige Kombination. Bei schwächeren Effekten geht er unter. Die Seite sagte bisher auch nicht, ob ein Fund zur Forschung passt.

**Ben (2026-12-10):** „Recherchiere einmal zu allen Werten Zusammenhänge, die mittels qualifizierter Studien belegt werden können. Berücksichtige das bei den Analysen und lege die Studien in der Datenbank dafür ab.“

## Entscheidung

### Recherche

**Vorgehen:**
- Sechs Themengruppen über alle rund 270 Werte: Schlaf und Herz, Bewegung und Training, Genussmittel und Ernährung, Wetter, Psyche/Stress/Zyklus, Körper/Labor/Glukose/CPAP.
- Den Rechercheauftrag mit allen Regeln enthält [recherche/auftrag-belegte-zusammenhaenge.md](../recherche/auftrag-belegte-zusammenhaenge.md).

**Qualität:**
- **Zugelassen:** Metaanalysen, systematische Reviews, Leitlinien und Konsensuspapiere von Fachgesellschaften, randomisierte Studien, große Kohorten (n ≥ 1.000) und große Tagebuch-Studien auf Tagesebene (n ≥ 100 Personen).
- **Prüfung:** Jede Studie wurde bei der Recherche gegen PubMed oder Crossref geprüft und danach von uns noch einmal unabhängig gegen Crossref, mit Titel und Jahr. Alle 155 stimmen.
- **Weggelassen:** Gemischte oder schwache Belege, etwa Luftdruck und Migräne, Regen und Schmerz, CPAP und HRV, Flüssigkeit und Kopfschmerz, Alkohol und Migräne. Ebenso Zusammenhänge, die nur bestehen, weil ein Gerät einen Wert aus dem anderen berechnet; die behandelt `features.CONSTRUCTED`.

**Ergebnis:** 141 Zusammenhänge mit 155 Studien.

**Zeitliche Einordnung:**
- Kindly zählt eine Nacht für den Tag des Aufwachens. Was am Tag geschieht (Alkohol, Stress, Training), wirkt auf die folgende Nacht deshalb mit Verzögerung 1.
- Die Nacht wirkt auf denselben Tag mit Verzögerung 0.
- Langsame Zusammenhänge über Wochen haben keine feste Verzögerung, zum Beispiel Gewicht und Blutdruck.

### Ablage

**Quelle:** `src/analysis/evidence.json` liegt im Repo und wird dort geprüft. Je Zusammenhang stehen darin:
- beide Seiten als Codes oder Familien
- Verzögerungen
- ob die Reihenfolge gilt
- Richtung (+1 / −1)
- Zeitskala (Tag, Wochen, langfristig)
- Aussage auf Englisch und Deutsch, ohne Anrede
- die Studien mit DOI, PMID, Art, Zitat, Titel, Jahr, Population und Befund

**Datenbank:**
- Nach jedem `migrate` schreibt `analysis.evidence.load` die Datei in die Tabellen `analysis_evidence`, `analysis_study` und `analysis_evidence_study`. Was nicht mehr in der Datei steht, wird gelöscht.
- Die Tabellen enthalten nichts über Personen, deshalb gibt es keine Row-Level Security. Web und Worker dürfen nur lesen.

### In den Analysen

**Eigene Hypothesengruppe:**
- Die Entdeckung (Rezept „discover“, Version 9) prüft Paare, die ein belegter Zusammenhang nennt, als eigene, vorab festgelegte Familie. In ihr wird die Falschentdeckungsrate mit derselben Schwelle kontrolliert wie bei allen übrigen Tests in deren Familie (Benjamini & Hochberg 1995; getrennte Familien nach Efron 2008).
- Eine Hypothese, die vor dem Blick auf die Daten feststand, ist eben nicht einer von Tausenden Versuchen.
- Im Ergebnis stehen bei einem solchen Fund die Schlüssel der Belege (`evidence`). Dazu kommen die Zahl solcher Tests (`backed_tests`) und die Version der Belegliste (`evidence_version`).

**Seite:**
- Ein Fund trägt „durch Studien belegt“, wenn die Daten der Person in dieselbe Richtung zeigen. Zeigen sie in die andere, trägt er „Studien finden meist das Gegenteil“.
- Aufgeklappt zeigt der Fund, was Studien zeigen, mit Links zu den Quellen. Darunter steht der Hinweis, dass Studien viele Menschen beschreiben und der Zusammenhang bei der Person stärker, schwächer oder gar nicht vorhanden sein kann.

**Assistent:** Bei gefundenen Zusammenhängen bekommt er mit `get_analyses` zusätzlich `studies_show` (Aussage, ob die Daten passen, Quellen; ADR-0155).

## Alternativen

- **Nur beschriften, nicht anders testen:** einfacher, aber ein schwacher, gut belegter Zusammenhang ginge weiter unter den Tausenden Tests verloren.
- **Bayesianische Vorinformation (Prior aus der Effektstärke der Studien):** genauer, aber die Effektstärken sind über Studien, Geräte und Skalen kaum vergleichbar. Getrennte Familien brauchen nur die Aussage „vorab erwartet“.
- **Belege in der Wissensbasis des Assistenten (ADR-0087):** Diese ist für Aussagen gebaut, die der Assistent im Gespräch findet. Die Analyse braucht Paare von Codes mit Verzögerung und Richtung, also eigene Tabellen.

## Konsequenzen

- **Neue Läufe:** Die Entdeckung läuft mit Version 9 neu. Ergebnisse älterer Läufe werden auf der Seite ebenfalls beschriftet, denn das Abgleichen passiert beim Anzeigen. Getestet wurden sie aber noch ohne eigene Familie.
- **Pflege:** Neue Werte oder neue Studien kommen über `evidence.json` hinzu. Die Prüfung `tests/test_evidence.py` verlangt bekannte Codes, Richtung, Zeitskala, Aussagen ohne Anrede und geprüfte Studien.
- **Offen:** Eine eigene Seite „Was Studien zu meinen Werten zeigen“ mit allen Belegen, auch ohne Fund in den eigenen Daten.

## Regulatorik

- **MDR:** Die Aussagen beschreiben Ergebnisse von Studien an vielen Menschen. Sie sind keine Diagnose und keine Empfehlung (ADR-0032, ADR-0034). Die Seite sagt ausdrücklich, dass sie für die einzelne Person nicht gelten müssen.
- **DSGVO:** Keine personenbezogenen Daten in den neuen Tabellen.
