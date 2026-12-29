# ADR-0182: Termine einer Empfehlung aus dem Kalender entfernen

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Die Morgenanalyse rät etwa „Krafttraining heute ausfallen lassen“. Den Termin musste die Person danach selbst im Kalender löschen, samt An- und Abfahrt. Ben (2026-12-14): ein Knopf neben solchen Empfehlungen, der den Kalendereintrag und die An- und Abfahrt dazu entfernt; mit einer kurzen Sicherheitsabfrage gegen versehentliches Löschen, ohne erneute Passworteingabe.

Bisher galt: kindly löscht in fremden Kalendern nur, was es selbst geschrieben hat.

## Entscheidung

- **Der Assistent nennt, die Person entscheidet:** `get_calendar` gibt jedem Termin ein kurzes Kennzeichen (`ref`) und sagt, ob kindly ihn entfernen darf (`removable`). Rät die Morgenanalyse, einen Termin von heute ganz auszulassen (nicht kürzen, nicht verschieben), nennt sie dessen `ref` und die der Einträge, die nur der Weg dorthin und zurück sind (`appointments`, höchstens vier).
- **Knopf und Abfrage:** Die Empfehlung zeigt „Aus dem Kalender entfernen“, solange einer der genannten Termine noch im Kalender steht. Ein Dialog nennt jeden Eintrag mit Titel und Zeit; erst „Entfernen“ löscht. Kein Passwort (Bens Entscheidung): Die Abfrage schützt vor dem Versehen, nicht vor Fremden.
- **Nur was genannt wurde:** Der Server entfernt ausschließlich Termine, die die neueste Analyse genannt hat, die heute oder später liegen und die in einem Kalender stehen, in den kindly schreiben darf (`POST /api/v1/home/advice/remove`, `planner.external.remove`).
- **Nur Outlook über das Microsoft-Konto:** Nur dort hat kindly das Recht zu schreiben (ADR-0170, `Calendars.ReadWrite`), und nur in Kalendern mit Schreibrecht. Kalender per Link (Google, Outlook-iCal) sind nur lesbar; dort gibt es keinen Knopf.
- **Sofort weg, dort mit dem nächsten Lauf:** Der Termin verschwindet in kindly sofort (`options["remove"]`), der Worker löscht ihn bei Microsoft (`planner.mirror.push`) und merkt ihn sich (`options["removed"]`), bis das nächste Abholen ihn nicht mehr bringt. Von einer Terminserie wird nur dieser eine Tag gelöscht (Graph liefert je Vorkommen eine eigene Kennung).

## Alternativen

- **Der Assistent löscht selbst** (als Werkzeug): Ein Sprachmodell soll nichts Unumkehrbares ohne die Person tun; dabei bleibt es (wie bei Einträgen, Aufgaben, Terminen: nur anbieten).
- **Termin an Titel und Uhrzeit erkennen** statt am Kennzeichen: fehleranfällig bei gleichen Titeln; das Kennzeichen ist eindeutig.
- **An- und Abfahrt selbst erraten** (Einträge direkt davor und danach): trifft auch Termine, die nichts damit zu tun haben. Der Assistent sieht Titel und Orte und benennt sie; die Abfrage zeigt sie der Person vor dem Löschen.
- **Absagen statt löschen** (bei Einladungen anderer): wäre eine Nachricht an Dritte; bewusst nicht.

## Begründung

Die Empfehlung wird erst nützlich, wenn der Tag danach auch so aussieht. Die Person bestätigt jeden Eintrag beim Namen; kindly kann nichts löschen, was nicht in der Abfrage stand.

## Konsequenzen

- Gelöscht ist gelöscht: Rückgängig geht nur in Outlook (Ordner „Gelöschte Elemente“). Der Dialog sagt das.
- Eine Besprechung, zu der andere eingeladen haben, verschwindet nur aus dem eigenen Kalender; abgesagt wird sie damit nicht.
- Verweigert Microsoft das Löschen (kein Recht), steht der Termin nach dem nächsten Abholen wieder da.
- Das Kennzeichen ist ein Hash aus Quelle und Kennung des Termins; die Kennung selbst geht nicht an das Sprachmodell.
- Erweiterbar: derselbe Knopf im Chat und für Empfehlungen der Woche; Google bräuchte ein weiteres Recht.

## Regulatorik

- Datenschutz: keine neuen Daten; Titel und Zeiten der Termine sieht der Assistent schon mit dem Bereich „Termine“.
- Zweckbestimmung: unverändert, eine Komfortfunktion der Planung.

## Nachtrag 2026-12-14: erledigt

Ben: Was über den Knopf aus dem Kalender entfernt wurde, soll als erledigt gekennzeichnet sein. Die entfernten Termine (Bezug, Titel, Zeit) werden in der Analyse selbst vermerkt, verschlüsselt wie sie; ihr „Stand“ ändert sich dadurch nicht. Das Widget zeigt bei der Empfehlung „✓ Erledigt: aus dem Kalender entfernt (…)“ und streicht den Titel durch, sobald keiner ihrer Termine mehr zu entfernen ist. Mit der nächsten Analyse ist der Vermerk weg. Der Assistent merkt sich außerdem, wann die Person was erledigt hat: je umgesetzter Empfehlung ein Gedächtniseintrag mit Datum und Uhrzeit („<Datum, Uhrzeit>: Der Empfehlung „Training heute auslassen“ gefolgt, aus dem Kalender entfernt: …“), sichtbar und änderbar wie jeder Eintrag; nach 14 Tagen geht er ins Profil ein (ADR-0183).

## Nachtrag 2026-12-14: auch die nächsten Tage

Ben: Für einen Termin von morgen kam kein Knopf. Der Auftrag der Analyse erlaubte Bezüge nur für Termine von heute. Jetzt: jede Empfehlung (heute oder diese Woche), die einen Termin der nächsten 7 Tage ganz auslässt oder absagen lässt, nennt ihn mit An- und Abfahrt; das Widget sucht ohnehin 7 Tage voraus. Termine aus einem nur gelesenen Kalender (Abo-Link) bleiben ohne Knopf.

## Nachtrag 2026-12-14: auch im Widget des Assistenten, und kein Doppeltes

Ben: Die Empfehlungen und das Widget des Assistenten überschneiden sich inhaltlich; bei „Training pausieren“ im Widget des Assistenten soll das Löschen der Trainings angeboten werden.

- Karten im Widget des Assistenten (`set_board`) dürfen wie Empfehlungen Termine nennen; sie bekommen denselben Knopf, dieselbe Erledigt-Markierung (im Widget vermerkt) und denselben Gedächtniseintrag. Entfernt wird nur, was die neueste Analyse oder die Karten des Widgets nennen.
- Arbeitsteilung: „Empfehlungen“ sagt, was zu tun ist; das eigene Widget hält, was dazugehört (Eingabefelder, Fragen, Werte, wann zum Arzt, Links) und Karten nur für das, was die Empfehlungen noch nicht sagen. Der Assistent bekommt in jedem Durchgang (Chat und Morgenanalyse) die Titel beider Widgets; die Morgenanalyse nimmt Karten, die eine Empfehlung wiederholen, vom eigenen Widget. Das ist eine Regel im Auftrag, keine Prüfung im Code: Ähnliche Sätze sicher zu erkennen, wäre unzuverlässig.

## Nachtrag 2026-12-15: Wege gehen mit

Ben: „Beim Löschen von Kalendereinträgen wurden mehrere An- und Abfahrten nicht mitgelöscht.“ Der Assistent hatte nur die Termine genannt. Seitdem ergänzt kindly selbst die Wege (`planner/external.py: ways`): ein Termin mit Pfeil im Titel („Zuhause -> Studio“), der höchstens 90 Minuten vor Beginn endet oder nach Ende beginnt und dessen Ort zum Termin passt (Titel oder Ort) oder dessen Hin- und Rückweg denselben Ort nennen. Nur, was kindly löschen darf. Die Wege stehen in der Liste beim Knopf, die Person sieht sie vorher.
