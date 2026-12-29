# ADR-0144: Themen und Bausteine wie Plugins, medizinische Bausteine, freier Assistent

- Status: Angenommen
- Datum: 2026-12-09
- Ergänzt ADR-0143 (Bausteine verwalten), ADR-0106 (Abgrenzung Medizinprodukt), ADR-0083 (Assistent)

## Kontext

Ben (2026-12-09):
- „Ich dachte bei den Funktionen eher an das Konzept Plugins bei WordPress. Themen sind dann zusätzliche Module, welche sich diese Bausteine zunutze machen. So kann es sein, dass der Baustein Skills sowohl bei Sucht als auch bei Borderline als Thema aufgenommen wird. Es gibt dann einzigartige Bausteine, die fest mit einem Thema verbunden sind, und allgemeinere Bausteine, die sich mehrere Themen teilen. Jedes Thema sollte ein individuelles Icon haben, und bei der Übersicht der Bausteine sollte direkt mit den Icons sichtbar sein, welche Themen diesen Baustein nutzen.“
- Zur Medizinprodukt-Frage: „Ich finde die Entscheidung, nur ein Wellnessprodukt zu bauen, zu einschränkend, aber mir gefällt die Idee, Bausteine als einzeln zertifizierbare Module zu haben.“
- „Ich will das Produkt erst einmal nur für mich persönlich nutzen. Über die Probleme mit der KI mache ich mir später einen Kopf. Betatests auf Prod laufen vorerst nur mit fingierten Daten.“
- „Setze alles um wie von dir empfohlen. Entscheide selbst und mache keine Fehler.“ Dann: „Der Assistent soll frei in der Entscheidung sein.“

## Entscheidung

1. **Bausteine und Themen sind beide „Plugins“** mit eigenem Lebenszyklus (ADR-0143). Themen haben keine eigene Logik: Sie stellen Bausteine zusammen, präsentieren und stellen sie ein. Was nur ein Thema braucht, ist ein Baustein, den nur dieses Thema nutzt.
2. **„Einzigartig“ oder „geteilt“ wird ausgerechnet, nicht festgelegt.** Nutzt nur ein Thema einen Baustein, gilt er als einzigartig. Nimmt ihn ein zweites auf, wird er von selbst geteilt. Die Übersicht zeigt je Baustein die Symbole seiner Themen (höchstens sechs, dann „+n“), mit dem Namen als Tooltip und für Screenreader, darunter „nur in diesem Thema“, „von n Themen genutzt“ oder „in keinem Thema“.
3. **Jedes Thema hat ein eigenes Symbol**, das kein Baustein trägt. Ein Test sichert das. Dafür kamen 25 Lucide-Symbole derselben Version (1.87.0, ISC, per `npm pack` mit geprüfter Integrität) in das Sprite. Die Themenseiten tragen dasselbe Symbol.
4. **Themen bringen ihre Bausteine mit:**
   - Installieren oder Aktivieren eines Themas oder Bausteins installiert und aktiviert in derselben Änderung, was er braucht (Abhängigkeiten zuerst). Die Detailseite zeigt vorher, was dazukommt. Alles geschieht in einem Schritt oder gar nicht.
   - „Mit Bausteinen löschen“ nimmt die Bausteine mit, die kein anderes installiertes Thema und kein anderer Baustein braucht, außer den Bausteinen für neue Konten (Tagebuch, Mitbringbogen, Notfallpass).
   - Bausteine, die noch jemand nutzt, bleiben stehen.
   - Mit eingeschalteter Freigabe gilt der Antrag für die ganze Änderung.
5. **Voreinstellungen je Thema:**
   - Ein Baustein nennt im Manifest, was ein Thema einstellen darf (`presets`); das Thema setzt die Werte.
   - Bringen mehrere gewählte Themen denselben Baustein, gilt die **Vereinigung**. So verliert niemand eine Frage, die ein anderes seiner Themen braucht.
   - Bringt ein gewähltes Thema den Baustein ohne Voreinstellung, oder hat die Person ihn ohne Thema eingeschaltet, arbeitet er vollständig.
   - Erster Nutzer: Erfassungs-Bausteine per Definition. Eine Frage mit `"optional": true` wird gestellt, wenn kein gewähltes Thema den Baustein einschränkt oder eines sie in `presets.<baustein>.questions` nennt.
6. **Medizinische Bausteine** (einzeln zertifizierbar):
   - Jeder Baustein und jedes Thema trägt `medical`: `no`, `candidate` (gebaut, nicht zertifiziert) oder `certified` (mit `certificate`: Klasse, Benannte Stelle, Version).
   - Der neue Server-Schalter `KINDLY_UNCERTIFIED_MEDICAL` ist auf kindly-dev und Staging an und im Release aus.
   - Ohne ihn lässt die Verwaltung Kandidaten nicht installieren oder aktivieren, und schon aktive sind aus, samt der Themen, die einen bringen.
   - Heute ist kein Baustein als Kandidat eingestuft. Das Merkmal ist für neue Bausteine mit medizinischem Zweck da.
   - Ihre Grenze ist der Baustein-Vertrag. Geteilte Bausteine, die ein medizinischer Baustein nutzt, gehören zu seiner technischen Dokumentation.
7. **Der Assistent ist frei in Rat und Entscheidung** (Ben):
   - Er darf persönliche, konkrete Empfehlungen geben, auch zu Training, Ernährung, Medikamenten und Behandlung.
   - Er sagt dazu, wie sicher die Belege sind, was dagegen spricht und wann eine Untersuchung oder ein Rezept nötig ist.
   - Er darf Werte neben Leitlinien stellen und sagen, worauf sie hindeuten können, als Möglichkeit für den Arzt, nicht als sichere Diagnose.
   - Klingt etwas nach Notfall, sagt er das zuerst, mit 112 und 116 117.
   - Welche Daten er sieht, entscheidet weiter die Person je Bereich. Der Schalter `KINDLY_ASSISTANT_CLINICAL_AREAS` bleibt; ob er in der Produktion an ist, entscheidet Ben in der Server-Einstellung.

## Alternativen und was man aufgibt

- **„Frei im Rat, nicht in der Entscheidung“** (Claudes Empfehlung): von Ben verworfen. Mit dem freien Assistenten ist kindly in der Funktion ein Medizinprodukt mit KI. Genutzt wird es vorerst nur privat; die rechtlichen Fragen sind vor einer Öffnung für andere zu klären. Daran erinnern, bevor andere Personen echte Daten eintragen.
- **Vorrang statt Vereinigung** bei Voreinstellungen: einfacher zu erklären, aber eine Person könnte eine Frage verlieren, die ihr anderes Thema braucht.
- **„Einzigartig“ als feste Eigenschaft:** veraltet, sobald ein zweites Thema den Baustein aufnimmt.

## Folgen

- Neue Themen mit eigenen Bausteinen sind in einem Schritt installiert und mit ihnen gelöscht.
- Krankheitsbezogene Themen lassen sich als medizinische Bausteine bauen und auf dev und Staging erproben, ohne dass sie in die Produktion gelangen, bis ein Zertifikat eingetragen ist.
