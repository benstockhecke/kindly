# ADR-0046: Vorschläge für den Kalender, Bedienung im Raster, Verzeichnis nur mit Zustimmung

- Status: Angenommen (Ben 2026-12-04: „mache alles, was du empfehlen würdest“)
- Datum: 2026-12-04

## Kontext

Der Kalender (ADR-0045) ist dafür gedacht, dass Therapeut/innen und später ein KI-Assistent Vorschläge für die Wochenstruktur machen. Das Datenmodell war vorbereitet (`origin`, `suggested_by`, Status „vorgeschlagen“), es fehlte aber ein Weg, auf dem die Gegenseite Vorschläge eintragen kann.

Im Raster (Tag/Woche wie Outlook) konnte man bisher nur ansehen. Anlegen und Ändern ging nur über das Formular.

Offen aus ADR-0043 waren außerdem zwei Fragen:
- Fachkonten waren im Verzeichnis standardmäßig auffindbar.
- Die Live-Suche hatte keine Bremse gegen das Abfragen des ganzen Verzeichnisses.

## Entscheidung

1. **Erlaubnis je Freigabe.**
   - Beim Teilen mit einem Konto kann die Person ankreuzen: „Darf Einträge für meinen Kalender vorschlagen (ich entscheide, was ich übernehme)“. Bei Gast-Links geht das nicht.
   - Gespeichert wird die Erlaubnis als `suggest_plan` in `share.items`. Diese Spalte schützt schon der Wächter-Trigger: Nur die teilende Person ändert sie.
2. **Was die Gegenseite kann:**
   - Auf der Seite der Person gibt es den Abschnitt „Vorschläge für den Kalender“ mit dem Formular, das auch die Person nutzt.
   - Darunter stehen die eigenen Vorschläge mit ihrem Stand: wartet, angenommen, abgelehnt oder erledigt.
   - Ein Vorschlag lässt sich zurückziehen, solange er wartet.
   - Höchstens 20 Vorschläge warten gleichzeitig.
3. **Die Datenbank erzwingt es** (planner, Migration 0002, drei Richtlinien für `kindly_web`). Im Ansichtskontext (`viewing`) darf die Gegenseite:
   - lesen, aber nur eigene Zeilen: `suggested_by` = eigenes Pseudonym, `origin` = professional;
   - anlegen, aber nur mit Status „suggested“;
   - löschen, aber nur, solange der Vorschlag wartet.
   
   Jede dieser Richtlinien verlangt zusätzlich eine aktive Kontofreigabe mit `suggest_plan`. Die übrigen Einträge der Person bleiben für die Gegenseite unsichtbar.
4. **Die Person:**
   - Vorschläge erscheinen gestrichelt im Kalender, mit dem Namen der vorschlagenden Person.
   - Wartende Vorschläge zeigt ein Hinweis auf der Startseite.
   - Annehmen macht den Vorschlag zum normalen Eintrag; danach kann die Person ihn ändern, und die Gegenseite kann ihn nicht mehr zurückziehen.
5. **Bedienung im Raster:**
   - Ein Klick auf eine freie Zeit füllt das Formular mit Tag und halber Stunde.
   - Ein Klick auf einen Eintrag öffnet ihn zum Ändern.
   - Mit der Maus lässt sich ein Eintrag auf eine andere Zeit oder einen anderen Tag ziehen, in Viertelstunden; die Dauer bleibt gleich.
   - Eine Routine verschiebt sich um die gezogenen Tage und behält ihre erste Woche.
   - Auf Touch-Geräten gibt es kein Ziehen, weil es mit dem Scrollen kollidiert. Dort ändert man über den Klick.
6. **Verzeichnis nur mit Zustimmung (Opt-in):**
   - Fachkonten sind erst auffindbar, wenn sie es im Profil einschalten. Bestehende Konten wurden auf „nicht auffindbar“ gesetzt.
   - Freigegebene, nicht auffindbare Fachkonten sehen auf der Startseite einen Hinweis.
7. **Bremse für die Live-Suche:**
   - je Konto 60 Suchen in 10 Minuten und 300 am Tag, gezählt im Django-Cache;
   - darüber antwortet die Suche mit HTTP 429, und das Adressbuch zeigt einen Hinweis.

## Alternativen

- **Eigene Spalte statt `items`** für die Erlaubnis: sauberer benannt, braucht aber einen neuen Wächter-Trigger. `items` ist schon geschützt und wird je Freigabe angezeigt.
- **Gegenseite sieht die ganze Woche**, um passend vorzuschlagen: Das wäre eine neue Datenfreigabe (Termine, Notizen) und gehört, wenn gewünscht, als eigener Bereich in die Freigabe. Vorerst nicht.
- **Ziehen auch auf dem Handy** (langes Drücken): fehleranfällig und schwer zugänglich. Der Klick zum Ändern reicht vorerst.
- **Verzeichnis weiter standardmäßig an:** Auch Geschäftsdaten von Fachpersonen sind personenbezogen. Opt-in ist Datenschutz durch Voreinstellung (DSGVO Art. 25) und kostet wenig.
- **Feste Bremse über Caddy:** Sie träfe alle Anfragen gleich. Die Grenze gehört zur Funktion und zum Konto.

## Begründung

- Die Datenbank-Regeln folgen demselben Muster wie alle Freigaben. Ein Fehler im Code kann weder fremde Einträge zeigen noch Vorschläge ohne Erlaubnis schreiben (Test: direktes Einfügen wird abgewiesen).
- Die Person behält die Entscheidung: Nichts kommt ohne ihr „Annehmen“ in ihre Woche.
- Für den späteren KI-Assistenten (`origin` = assistant) gilt derselbe Weg: Er schlägt vor, die Person entscheidet.

## Konsequenzen

- Endet eine Freigabe, bleiben die Vorschläge bei der Person. Die Gegenseite sieht sie dann nicht mehr.
- Eine Benachrichtigung per E-Mail über neue Vorschläge fehlt; sie kommt mit echtem SMTP.
- Die Bremse zählt im Datenbank-Cache. Bei mehreren Web-Prozessen gilt sie gemeinsam, ist aber nicht atomar über alle Fenster: Für den Zweck, das Verzeichnis nicht abgrasen zu lassen, genügt das.
