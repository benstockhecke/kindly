# ADR-0155: Der Assistent liest kindlys Analyse-Ergebnisse, nur zu freigegebenen Werten

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0083 (was der Assistent lesen darf), ADR-0017 (Analyse-Aufträge)

## Kontext

**Bisher:** Der Assistent las nur Tageswerte (`get_values`). Die gespeicherten Ergebnisse der Analysen erreichte er nicht: Zusammenhänge, Trends, Muster, persönliche Normalbereiche, HRV-Status, Schlafregelmäßigkeit. Wollte er etwas dazu sagen, musste er selbst rechnen, mit weniger Daten und ohne die Korrekturen der Analyse (Mehrfachtests, Autokorrelation, erwartbare Zusammenhänge).

**Ben (2026-12-10):** „Ich will, dass die KI auf Analysewerte von Werten direkt zugreifen kann, auf die sie eine Freigabe besitzt.“

## Entscheidung

**Neues Werkzeug `get_analyses`** (`assistant/data.py`): Es liefert je Analyseart das neueste fertige Ergebnis. Auf Wunsch nur eine Art (`kind`). Zu jedem Wert gibt es Name und Einheit.

**Freigabe:**
- **Regel:** Ein Analyse-Ergebnis über einen Wert geht nur hinaus, wenn der Assistent den Wert auch mit `get_values` lesen dürfte. Ein Bereich des Werts muss also in den Einstellungen des Assistenten eingeschaltet sein; klinische Bereiche nur mit dem medizinischen Teil (ADR-0106).
- **Ganz ausgelassen (fail-closed):** Jeder Eintrag, der einen nicht freigegebenen Wert nennt, fehlt ganz. Ein Zusammenhang Schlaf–Puls fehlt also, wenn nur Schlaf freigegeben ist. Unbekannte Codes zählen als nicht freigegeben.
- **Ganze Analysen:** Eine Analyse über einen nicht freigegebenen Wert fehlt komplett. Das gilt für Werte aus ihren Parametern (X/Y) und für Werte, die sie stillschweigend liest (HRV-Status: HRV; Schlafregelmäßigkeit: Schlaf).

**Umfang:**
- **Ohne Tagesreihen:** Die Tagesreihen in den Ergebnissen gehen nicht mit; dafür gibt es `get_values`.
- **Längenbegrenzung:** Listen werden auf 12 Einträge gekürzt, die stärksten zuerst.
- **Sichtbar:** Was gesendet wurde, steht wie bei den anderen Werkzeugen unter „Das wurde gesendet“.

**Anweisung an das Modell:** Für Zusammenhänge, Trends, Muster und Normalbereiche erst die Analysen ansehen und auf ihnen aufbauen, statt selbst zu rechnen. Das Werkzeug beschreibt die Ergebnisse als statistische Hinweise aus den Daten einer Person, nicht als Ursachen oder Diagnosen.

## Alternativen

- **Eigener Bereich „Analysen“ zum Einschalten:** Er hätte eine zweite Freigabe neben der des Werts gebraucht. Ben will die Freigabe des Werts als Maßstab.
- **Fertige Sätze der Ergebnisseiten** statt Zahlen: lesbarer, aber an Sprache und Seitenaufbau gebunden. Die Zahlen mit kurzer Erklärung im Werkzeug sind für das Modell genauer.

## Konsequenzen

- **Keine neuen Daten:** Kein neuer Datenfluss über die Freigabe hinaus. Was hinausgeht, sind Kennzahlen zu Werten, die der Anbieter schon lesen durfte.
- **Tests:** `tests/test_assistant.py::test_the_assistant_reads_analysis_results_only_of_allowed_values`.

## Regulatorik

- **DSGVO:** Keine neuen Empfänger. Der Zweck ist derselbe wie bei ADR-0083 (Einwilligung je Bereich). Die Ergebnisse sind aus den freigegebenen Werten abgeleitet.
- **MDR:** Die Analysen bleiben statistische Beschreibungen (ADR-0032). Der Assistent soll sie als Hinweise vermitteln, nicht als Diagnose. Das ist unverändert gegenüber ADR-0083.
