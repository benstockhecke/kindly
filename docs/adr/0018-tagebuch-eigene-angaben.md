# ADR-0018: Tagebuch – eigene Angaben zum Tag (zurückgenommen)

- Status: **Zurückgenommen** (2026-12-02), abgelöst durch [ADR-0041](0041-psychische-gesundheit-tagebuch-themen.md). Zuerst angenommen (Ben: „Wie du empfiehlst.“), gebaut, dann von Ben verworfen: „Entferne das Tagebuch und die Funktion.“ Der Code ist entfernt (Commit `ffef5e4` rückgängig gemacht), die Katalogeinträge löscht die Migration `health/0005_remove_diary_concepts`.
- Datum: 2026-12-02
- Baut auf: [ADR-0007](0007-gemeinsames-datenmodell.md) (alles läuft über die Rohdaten), [ADR-0014](0014-rollen-und-berechtigungen.md) (Freigaben nach Bereichen), [ADR-0017](0017-analyse-engine.md) (Analyse)

## Kontext

Geräte messen Körperreaktionen, nicht das Erleben. Garmins „Stress“ ist eine Schätzung aus der Herzfrequenz-Variabilität. Er hängt kaum mit erlebtem Stress zusammen ([Garmin-Begriffe](../quellen/garmin-begriffe.md)). Ob er zum eigenen Erleben passt, lässt sich nur mit eigenen Angaben prüfen. Eigene Angaben sind außerdem die Grundlage für Selbstversuche (ADR-0017, Abschnitt 6) und erfassen Störgrößen, die kein Gerät kennt: Krankheit, Koffein, Alkohol.

**Was einzelne Fragen leisten:**
- Stress mit einer Frage auf 5 Stufen ist für Gruppenauswertungen geprüft ([Elo et al. 2003](https://www.sjweh.fi/article/752); Kurzmaß SLS-1: [Wong et al. 2021](https://hub.hku.hk/bitstream/10722/304753/1/content.pdf)). Für wiederholte Einschätzungen derselben Person ist die Lage dünner.
- Müdigkeit mit einer Frage: r = 0,80 gegenüber dem längeren POMS-Fragebogen ([van Hooff et al. 2007](https://www.jstage.jst.go.jp/article/joh/49/3/49_3_224/_article/-char/en)).
- Eine Einschätzung am Abend passt mäßig bis gut zu häufigeren Abfragen über den Tag ([JMIR 2020](https://jmir.org/2020/9/e19201/PDF)) und belastet weniger.

## Entscheidung

1. **Seite „Tagebuch“** (Hauptmenü). Sieben Fragen zu einem Tag, jede freiwillig, am besten abends:

   | Frage | Antwort | Bereich (Freigabe) |
   |---|---|---|
   | Wie gestresst hast du dich heute gefühlt? | 1 gar nicht … 5 sehr stark | Stress und Erholung |
   | Wie war deine Stimmung heute? | 1 sehr schlecht … 5 sehr gut | Befinden (neu) |
   | Wie viel Energie hattest du heute? | 1 erschöpft … 5 voller Energie | Befinden |
   | Warst du heute krank? | ja / nein | Befinden |
   | Wie gut hast du letzte Nacht geschlafen? | 1 sehr schlecht … 5 sehr gut | Schlaf |
   | Koffeinhaltige Getränke heute | Anzahl (Tassen, Dosen) | Ernährung |
   | Alkohol heute | Standardgläser à ca. 12 g (0,3 l Bier, 0,125 l Wein, 4 cl Schnaps) | Ernährung |

   - Jeder Tag bis heute lässt sich nachtragen oder ändern. Die letzten zwei Wochen stehen als Liste darunter.
   - „Weggelassen“ ist etwas anderes als „0“. Eine fehlende Antwort ist eine Lücke, kein Nein.

2. **Speicherung über die Rohdaten** wie bei Laborwerten: Quelle `kindly`, Herkunft „eigene Angabe“. Je Tag und **Bereich** gibt es eine eigene Datenart (`diary_stress`, `diary_wellbeing`, `diary_sleep`, `diary_intake`), Schlüssel ist der Tag.
   - Grund: Freigaben gelten je Datenart. Wer „Schlaf“ freigibt, zeigt die Schlafangabe, aber nicht den Alkohol. Das prüft ein Test.
   - Eine Änderung ersetzt den Datensatz des Bereichs. Ein Bereich ohne Antworten verliert seinen Datensatz.

3. **Neuer Freigabe-Bereich „Befinden“** für Stimmung, Energie und Krankheit. Die Vorlage „Therapeut/in“ schlägt ihn mit vor.

4. **Analyse:** Jede Angabe bildet eine eigene Familie: erlebter Stress, Stimmung und Energie, erlebter Schlaf, Koffein und Alkohol, Krankheit. Die Engine vergleicht sie deshalb ausdrücklich mit dem, was Geräte messen, zum Beispiel erlebten Stress mit Garmins Stresswert. Die Schlafangabe gilt, wie die Nächte der Uhr, für den Aufwachtag.

## Alternativen

- **Längere Fragebögen** (z. B. PSS-10 für Stress): genauer, aber für jeden Tag zu aufwendig. Kurze Fragen und viele Tage sind für Zeitreihen einer Person wertvoller.
- **Mehrmals täglich fragen** (Ecological Momentary Assessment): genauer im Tagesverlauf, braucht aber Erinnerungen per App. Das kommt frühestens mit einer App.
- **Ein Datensatz für alle Antworten:** einfacher, aber jede Freigabe würde alle Antworten zeigen.
- **Freie Notizen:** nicht auswertbar und heikel (Freitext). Verzichtet.

## Konsequenzen

- Die Fragen stehen an einer Stelle im Code (`health/diary.py`). Eine neue Frage braucht einen Katalogeintrag und eine Zeile dort.
- Erinnerungen (z. B. abends per E-Mail) gibt es noch nicht. Ohne Erinnerung bleiben Lücken; die Analyse rechnet nur mit Tagen, an denen beide Werte vorliegen.
- Jede Einschätzung ist subjektiv und an die eigene Skala gebunden. Vergleiche zwischen Personen sind nicht sinnvoll, Verläufe einer Person schon.

## Nachtrag: Zurücknahme

Ben hat das Tagebuch nach dem Bau verworfen. Damit gilt wieder:
- kindly erfasst keine eigenen Tagesangaben (erlebter Stress, Stimmung, Energie, Krankheit, erlebter Schlaf, Koffein, Alkohol).
- Ob Garmins Stresswert zum Erleben passt, lässt sich in kindly nicht prüfen ([Garmin-Begriffe](../quellen/garmin-begriffe.md)). Die Begriffe bleiben getrennt.
- Den Freigabe-Bereich „Befinden“ gibt es nicht.

Die Entscheidung bleibt als Nachweis stehen. Ein neuer Anlauf braucht ein neues ADR.
