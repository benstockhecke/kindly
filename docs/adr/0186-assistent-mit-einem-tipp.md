# ADR-0186: Der Assistent mit einem Tipp, auf jedem Gerät

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Ben (2026-12-14): „Der Assistent wird immer mehr zu einem zentralen Element, und ich will ihn jederzeit mit einem Klick aufrufen können … egal auf welchem Gerät“, unter Berücksichtigung von Usability und wissenschaftlichen Erkenntnissen. Bisher: am Desktop ein schwebender Knopf unten rechts, auf Tablet und Handy nur unter „Mehr“ (zwei Tipps); im Menü ließ er sich nicht verschieben.

## Entscheidung

- **Ein Platz im Menü wie jeder andere** („Assistent“, verschiebbar, ADR-0178). Er öffnet das Chatfenster statt einer Seite; ohne Skript führt der Link zu den Einstellungen des Assistenten.
- **Sobald eingerichtet** (Schlüssel und zweiter Faktor) steht er ab Werk **an dritter Stelle der Zeile**, auf dem Handy also in der Leiste unten rechts neben „Eintragen“; der fünfte Platz der Zeile rückt unter „Mehr“. Wer ihn verschiebt, behält seine Ordnung. Nicht eingerichtet: am Ende von „Mehr“.
- **„Assistent“ mit Wort in der Kopfzeile** auf Tablet und Desktop (auf dem breiten Bildschirm nur, wenn die Zeile ihn nicht schon zeigt). Auf dem Handy nicht: Dort steht er unten.
- **Kein schwebender Knopf mehr**, auch nicht am Desktop.
- **Seitenleiste:** Ab Tablet-Breite dockt das Chatfenster rechts an und schiebt die Seite zur Seite, statt sie zu verdecken; auf dem Handy füllt es den Bildschirm.
- **Strg + K** (Mac: ⌘ + K) öffnet und schließt den Chat.
- Ungelesene Bemerkungen zeigt ein Punkt an jedem Zugang.

## Begründung (Belege)

- **Daumenbereich:** Rund 75 % der Bedienung am Handy laufen über den Daumen; unten ist bequem, oben muss man sich strecken (Hoober 2013, über 1.300 Beobachtungen; Bergstrom-Lehtovirta & Oulasvirta, CHI 2014). Google rät, im oberen Viertel großer Geräte wenig zu bedienen. Deshalb auf dem Handy unten, nicht in der Kopfzeile. Am Tablet liegen die Daumen in der Mitte bis im oberen Drittel: dort passt die Kopfzeile.
- **Versteckte Navigation** wird fast nur halb so oft gefunden wie sichtbare (Nielsen Norman Group, 179 Personen): „Mehr“ war für ein zentrales Element der falsche Ort.
- **KI-Funktionen** werden oft übersehen, vor allem als kleines Symbol ohne Wort; das Glitzersymbol wird nur vage als KI verstanden (Nielsen Norman Group). Symbole mit Wort werden deutlich häufiger richtig gedeutet (88 % gegenüber 60 %, UserTesting, 35 Personen). Daher überall mit dem Wort „Assistent“.
- **Schwebende Knöpfe** überdecken Bedienelemente (Material Design; bei uns gemessen auf 31 von 122 Seiten, DR-07).
- **Leiste unten:** 3 bis 5 Ziele (Android, iOS). kindly hat 5; ein sechster ist ausgeschlossen, also einer der drei Bereichsplätze.
- **Seitenleiste statt Überlagerung:** Nicht-modale Seitenleisten erhalten den Zusammenhang; der Assistent kennt die geöffnete Seite, man spricht über das, was man sieht.
- **Tastenkürzel** als Abkürzung für Geübte (Nielsens Heuristik „Flexibilität und Effizienz“).

## Alternativen

- **Nur Kopfzeile auf allen Geräten:** am Handy im schlechtesten Daumenbereich. Verworfen.
- **Schwebender Knopf überall:** verdeckt Inhalte (DR-07). Verworfen.
- **Fester sechster Platz unten:** zu eng bei 390 px, gegen die Plattformrichtlinien. Verworfen.

## Konsequenzen

- Auf dem Handy rückt der dritte Bereich (bei Ben „Auswertungen“) unter „Mehr“; zurückziehen geht jederzeit.
- Die Kopfzeile wird auf Tablet und Desktop um ein Wort breiter; die Seite wird schmaler, solange der Chat offen ist.
- Die Belege zu KI-Einstiegen und versteckter Navigation stammen aus angewandter Usability-Forschung, nicht aus begutachteten Studien; zu Gesundheits-Assistenten im Besonderen gibt es nichts Belastbares.

## Regulatorik

Keine Auswirkung: keine neuen Daten, kein neuer Empfänger. Barrierefreiheit: Tastenkürzel mit `aria-keyshortcuts`, Zugänge mit Wort; DR-07 (verdeckte Bedienelemente) ist damit auch am Desktop erledigt.
