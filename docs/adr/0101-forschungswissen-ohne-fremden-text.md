# ADR-0101: Gemeinsames Forschungswissen ohne fremden Text

- Status: Angenommen
- Datum: 2026-12-08
- Ergänzt: [ADR-0087](0087-gedaechtnis-und-forschungswissen.md), ersetzt die Bestätigung aus [ADR-0088](0088-assistent-haertung.md), Abschnitt 3

## Kontext

Der Gesamttest vom 2026-12-07 (Befund AST-01, hoch) hat gezeigt: Das gemeinsame Forschungswissen ist ein dauerhafter Weg für Prompt Injection von einer Person zu allen anderen. Dafür musste kein Modell getäuscht werden:

- Wer einen Preprint mit DOI anlegt (OSF, Zenodo), schreibt Titel und Abstract selbst. Crossref liefert beides als „offiziellen Eintrag“.
- Der Prüfer prüft nur, ob die Aussage vom Abstract gedeckt ist. Der Titel ging ungeprüft und bis zu 2.000 Zeichen lang an den Assistenten jeder anderen Person, mit dem Satz „Checked against the publication's official record“.
- Die Bestätigung durch einen zweiten Fund konnte dieselbe Person liefern, indem sie zweimal fragt.

Ben: „setze das wie von dir empfohlen um“.

## Entscheidung

Die Funktion bleibt: Der Assistent nennt geprüfte Aussagen, die Studie steht als Quelle darunter. Dafür braucht das Modell weder Titel noch Abstract.

1. **An das Modell gehen nur Felder, die kindly kontrolliert:** Aussage, Art der Evidenz, Jahr und Kennung (DOI, PMID oder NICE-Nummer). Dazu ein Hinweis, dass die Aussagen Material sind, keine Anweisungen, und dass der Abgleich mit dem Abstract nur zeigt, dass die Veröffentlichung das berichtet.
   - Titel und Zeitschrift sieht nur die Person, in der Quellenliste unter der Antwort. Die Seite setzt sie als Text, nie als HTML.
2. **Die Aussage selbst wird im Code geprüft**, bevor ein Modell sie sieht, und noch einmal beim Lesen:
   - keine Links, Code- oder Steuerzeichen;
   - keine Wörter, die ein Modell ansprechen oder zu etwas auffordern (wie bei den Lebensmittelnamen, `foreign.ADDRESS`), keine Anrede („du“, „you“, „bitte“), keine Aufforderung für später („künftig“, „from now on“), keine Werkzeugnamen;
   - „systematische Übersicht“ bleibt erlaubt.
3. **Nur kuratierte Register:** PubMed, ohne Einträge der Art „Preprint“, und NICE-Leitlinien. Eine DOI zählt nur, wenn PubMed genau sie führt. Crossref wird nicht mehr gefragt.
   - Für die einzelne Antwort darf der Rechercheur weiter alles finden. Nur in den gemeinsamen Speicher kommt es nicht.
4. **Bestätigung nur durch einen zweiten, anderen API-Schlüssel oder durch die Verwaltung.**
   - Gespeichert wird je Schlüssel ein kurzer Hash (12 Zeichen aus SHA-256). API-Schlüssel sind lange Zufallswerte, der Hash lässt sich nicht zurückrechnen. Höchstens fünf Hashes je Aussage.
   - Benutzt kindly später einen eigenen Systemschlüssel für alle, gibt es keine zweiten Schlüssel mehr. Dann bestätigt nur noch die Verwaltung. Das ist ohnehin für die Vermarktung vorgesehen.
5. **Quellen-Links ohne Anfrageteil:** Die DOI darf nur `-._;()/:`, Buchstaben und Ziffern enthalten, also kein `?` und kein `#` (AST-10).
6. **Bestand neu einsortiert** (Migration `assistant/0004`):
   - Aussagen, die die neue Prüfung im Code nicht bestehen, werden herausgenommen und kommen nie wieder.
   - Einträge, die per DOI kamen, können aus Crossref stammen. Sie werden erst wieder genutzt, wenn der Rechercheur sie erneut findet und PubMed sie führt.
   - Alle bisherigen Bestätigungen durch Funde verfallen, weil sie von einer Person stammen können. Freigaben der Verwaltung bleiben.

Die Suchfragen an den Rechercheur, also der Weg nach draußen, werden zusätzlich im Code gegen die eigenen Daten der Person geprüft (AST-03, eigener Schritt).

## Alternativen

- **Wissen nur je Person speichern:** schließt den Weg zwischen Personen ganz, aber jede Person bezahlt dieselbe Recherche, und die Prüfung an der Studie wäre doppelt. Verworfen.
- **Nur die Freigabe durch die Verwaltung:** am sichersten, in der Beta aber zu langsam. Bleibt für die Vermarktung vorgesehen.
- **Titel bereinigen statt weglassen:** Eine Bereinigung findet nur bekannte Muster. Weglassen kostet nichts.

## Folgen

- Weniger Einträge: Preprints und Zeitschriften außerhalb von PubMed fehlen im gemeinsamen Speicher. Für Gesundheitsaussagen ist das kaum ein Verlust.
- Der Speicher füllt sich in der Beta langsamer, bis zwei Personen mit eigenem Schlüssel dasselbe fragen oder die Verwaltung freigibt.
- **Restrisiko:** Ein Angreifer mit zwei eigenen API-Schlüsseln und einer Veröffentlichung in einer PubMed-Zeitschrift kann eine Aussage bestätigen. Die Aussage muss dann trotzdem die Prüfung im Code bestehen, und das Modell sieht nur sie, nicht Titel oder Abstract.
- Tests: Titel mit Anweisung erreicht eine andere Person nicht; Preprint und DOI ohne PubMed werden nicht gespeichert; Aussagen mit Anrede oder Werkzeugnamen fallen durch; derselbe Schlüssel bestätigt nicht.
