# ADR-0180: Der Assistent kennt die Übersichtsseite

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Auf der Übersicht stehen Empfehlungen der morgendlichen Analyse, das Widget des Assistenten, die Aussage des Tages, Werte und Auswertungen. Der Chat daneben wusste davon nur den Seitentitel. Er konnte sich nicht auf das beziehen, was die Person gerade sieht, und nicht auf das, was er gestern empfohlen hat. Ben (2026-12-14): Der Assistent soll ein „Bewusstsein“ und ein Gedächtnis von etwa drei Tagen für den Inhalt der Übersichtsseite haben.

## Entscheidung

- **Ein Abbild je Tag:** Wenn die Übersicht ausgeliefert wird, übergibt sie (`home/overview.py`) dem Assistenten, was sie zeigt: die Aussage des Tages und die Widgets von oben nach unten. Behalten wird das neueste Abbild des Tages, für heute und die zwei Tage davor (`assistant/overview.py`). Nur für Personen, deren Assistent eingerichtet ist (Schlüssel und Einwilligung).
- **Was im Abbild steht:**
  - eigene Ausgaben des Assistenten im Wortlaut: Empfehlungen der morgendlichen Analyse, sein Widget;
  - Werte-Widgets („Ein Wert“, „Üblicher Bereich“) mit ihrem Satz und dem Datenbereich des Werts;
  - die Aussage des Tages mit den Datenbereichen aller Werte, aus denen sie entsteht;
  - von allen anderen Widgets nur Art und Titel, dazu das Werkzeug, mit dem der Assistent denselben Inhalt liest (`get_analyses`, `get_calendar`, `get_values`, `get_board`).
- **Was der Assistent davon bekommt, entscheidet sich beim Lesen**, nach den Bereichen, die die Person *dann* freigegeben hat (bei der morgendlichen Analyse und der Tagesbemerkung nach deren engerem Zuschnitt): eigene Ausgaben immer; einen Wert samt Titel nur mit seinem Bereich; die Aussage des Tages nur, wenn jeder Wert dahinter freigegeben ist. Von früheren Tagen nur, was gesagt wurde, nicht, was wo stand.
- **Im Auftrag jeder Antwort** (veränderlicher Teil, `prompt.system(overview=…)`), als Seiteninhalt gekennzeichnet, nie als Anweisung; mit der Bitte, bei den eigenen Empfehlungen zu bleiben oder zu sagen, warum er es jetzt anders sieht. Höchstens 3.500 Zeichen für heute, 1.400 je früherem Tag.
- **Speicherort:** eine `Message` der Art „overview“, verschlüsselt wie der Chat, wie das Widget des Assistenten eine der Art „board“ ist. Sie erscheint nicht im Chat und nicht im Verlauf, wohl aber im Datenexport. „Chat löschen“ löscht sie mit.

## Alternativen

- **Ein Werkzeug `get_overview` statt Text im Auftrag:** spart Zeichen, aber der Assistent müsste erst darauf kommen nachzusehen. „Bewusstsein“ heißt, dass er es ohne Nachfragen weiß.
- **Die ganze Seite im Wortlaut (auch Zusammenhänge, Kalender, Aufgaben):** Diese Widgets mischen Werte vieler Bereiche; welche Zeile welchen Bereich berührt, weiß an dieser Stelle niemand sicher. Die Werkzeuge filtern das bereits (ADR-0155) und liefern den aktuellen Stand. Aufgabentitel liest der Assistent ohnehin nie (ADR-0177).
- **Eigene Tabelle:** sauberer benannt, aber eine weitere Tabelle mit Zeilenschutz, Rechten, Export und Löschfrist für drei kleine Zeilen je Person. Die Art „board“ zeigt, dass der Weg über `Message` trägt.
- **Ins dauerhafte Gedächtnis schreiben:** Das Gedächtnis hält, was über die Person bleibt (ADR-0087). Der Stand einer Seite veraltet in Tagen.

## Begründung

Die Person sieht Chat und Übersicht nebeneinander. Widerspricht der Chat den Empfehlungen daneben oder kennt er sie nicht, wirkt beides unzuverlässig. Drei Tage reichen, um an eine Krankheit, eine Empfehlung von gestern oder eine Antwort auf dem Widget anzuknüpfen, ohne einen zweiten, schwer überschaubaren Speicher aufzubauen.

## Konsequenzen

- Jeder Aufruf der Übersicht liest ein Abbild und schreibt nur, wenn sich etwas geändert hat.
- Der veränderliche Teil des Auftrags wächst um bis zu etwa 6.000 Zeichen; das kostet bei jeder Antwort Token des eigenen Schlüssels der Person.
- Neues Widget mit eigenem Text für den Assistenten: in `home/overview.py` (`_lines`) samt Datenbereich eintragen; ohne Eintrag wird es nur genannt.
- Die Texte der eigenen Empfehlungen kommen erneut zum Modell. Sie sind Modellausgabe; unsichtbare Zeichen werden entfernt, und der Auftrag nennt sie Seiteninhalt (ADR-0088).
- Test: `tests/test_assistant_board.py::test_the_assistant_knows_the_start_page_of_the_last_three_days`.

## Regulatorik

- Zweckbestimmung: unverändert (Assistent, ADR-0083/0144).
- Medizinprodukt: keine neue Funktion mit medizinischem Zweck; der Assistent bleibt unter seinen Schaltern (ADR-0145).
- Empfänger: derselbe Anbieter wie bisher, mit dem Schlüssel und der Einwilligung der Person (ADR-0103). Es gehen keine Daten aus Bereichen hinaus, die die Person nicht freigegeben hat.
- `docs/recht/datenarten.md`: Zeile `assistant.Message` ergänzt (Abbild der Übersicht, 3 Tage). DSFA und Verarbeitungsverzeichnis: kein neuer Zweck, kein neuer Empfänger.
