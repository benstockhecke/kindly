# ADR-0090: Kalender über die geheime iCal-Adresse (Google, Outlook)

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Ben möchte Hinweise zu Stress und Zeitmanagement aus Kalendern: Google Kalender und Outlook. Lesender Zugriff reicht. Titel und Ort sollen mit abgerufen werden.

Geprüfte Wege:

- **Offizielle Schnittstellen** (Google Calendar API, Microsoft Graph): nur mit OAuth.
  - Google stuft Kalenderzugriff als „sensibel“ ein. Ohne Prüfung durch Google laufen Anmeldungen im Testmodus nach 7 Tagen ab.
  - Microsoft verlangt eine App-Registrierung, die Ben anlegen müsste. Die Personen sähen beim Anmelden „nicht verifizierter Herausgeber“.
  - Die Rückleitung nach der Anmeldung liefe über den Web-Prozess, der bewusst kein Internet hat.
- **Geheime iCal-Adresse:** Beide Dienste veröffentlichen einen Kalender als `.ics`-Datei unter einer Adresse, die nur die Person kennt.
  - Google: Einstellungen des Kalenders → „Kalender integrieren“ → Privatadresse im iCal-Format.
  - Outlook.com: im Browser unter Einstellungen → Kalender → Freigegebene Kalender → Kalender veröffentlichen. Laut Microsofts Hilfe (Stand Dezember 2026) geht das mit jedem privaten Microsoft-Konto.
  - Im neuen Outlook für Windows fehlt der Punkt laut Dritten. In Arbeitskonten kann die IT ihn abschalten.

## Entscheidung

### Zwei Quellen über die iCal-Adresse

Zwei Quellen, „Google Kalender“ (`gcal`) und „Outlook Kalender“ (`outlook`), mit gemeinsamem Code in `sources/ical.py`.

- **Die Adresse ist ein Geheimnis wie ein Schlüssel:** Sie wird verschlüsselt gespeichert und nie wieder angezeigt. Das Konto bei kindly ist ein Hash der Adresse. Eine neue Adresse gilt als neuer Kalender.
- **Nur der jeweilige Dienst:**
  - Erlaubt sind nur `https` auf `calendar.google.com` bzw. `outlook.live.com`, `outlook.office365.com` und `outlook.office.com`.
  - Weiterleitungen werden einzeln geprüft und dürfen nur zum selben Dienst führen.
  - Sonst könnte man den Worker, der Internet hat, auf Adressen im eigenen Netz ansetzen (SSRF).
  - Die Datei darf höchstens 15 MB groß sein.
- **Jeder Lauf liest die ganze Datei:**
  - Er listet jedes Vorkommen von einem Jahr zurück bis ein halbes Jahr voraus.
  - Wiederkehrende Termine werden aufgelöst, mit Ausnahmen und verschobenen Einzelterminen.
  - Ein Vorkommen ist ein Rohdatensatz. Sein Schlüssel ist stabil (Termin-UID plus ursprünglicher Beginn).
- **Was gespeichert wird:** Beginn, Ende, ganztägig, belegt/frei, mit Vorbehalt, abwesend, Titel und Ort.
  - Beschreibung, Teilnehmende und Organisator werden verworfen. Das weicht bewusst von „Rohdaten so, wie sie kommen“ ab: Diese Angaben sind Daten Dritter und für den Zweck unnötig.
  - Abgesagte Termine werden nicht gespeichert.
- **Gelöscht wird nur, was fehlt und jung ist:**
  - Die Datei reicht nicht beliebig weit zurück. Neu gibt es deshalb `DataType.listed_back`: Bei vollständigen Listen gelten nur Einträge der letzten 30 Tage und der Zukunft als gelöscht, wenn sie zweimal fehlen.
  - Ältere bleiben als Verlauf erhalten.
- **Neue Abhängigkeiten** (von Ben freigegeben):
  - `icalendar` (BSD-2-Clause);
  - `recurring-ical-events` (LGPL-3.0-or-later);
  - mitgezogen: `x-wr-timezone` (LGPL-3.0-or-later), `python-dateutil` (Apache-2.0/BSD), `tzdata` (Apache-2.0), `six` (MIT).

### Werte für Stress und Zeitmanagement

Im Bereich „Stress“ entstehen je Tag:

- **Werte im Katalog**, die sich über den Tag summieren. Sie gehen in Verlauf, Analysen und Teilen ein. Zu „Termine“ zählt nur, was als belegt eingetragen ist. Ganztägiges (Urlaub, Geburtstage) und Blöcke über 24 Stunden zählen nicht.
  - `kindly:calendar.busy`: belegte Minuten;
  - `kindly:calendar.count`: Anzahl Termine;
  - `kindly:calendar.evening`: belegte Minuten ab 19 Uhr.
- **Tagesbild für den Assistenten**, berechnet beim Abruf (`planner/external.py`):
  - belegte Minuten, Überschneidungen einmal gezählt;
  - Termine direkt hintereinander, mit weniger als 10 Minuten Luft;
  - längster freier Block zwischen 8 und 20 Uhr;
  - Minuten ab 19 Uhr, erster Beginn und letztes Ende.

### Wo die Termine erscheinen

- **Wochenplan:** Die Termine stehen dort mit Titel, Ort und Kalendername, nur lesend, mit doppelter Randlinie abgesetzt. Ganztägiges erscheint an jedem Tag, den es berührt.
- **Assistent:** Neuer Bereich „Termine“ im Paket „Gesundheit“ mit dem Werkzeug `get_calendar` (höchstens 31 Tage).
  - Titel und Orte schreiben auch andere: Eine Einladung landet im Kalender, ohne angenommen zu sein.
  - Deshalb gehen sie durch `foreign.clean` wie die Lebensmittelnamen (ADR-0088). Was wie eine Anweisung aussieht, wird zu „[name hidden]“.
  - Der Hinweis „Text von anderen“ steht dabei.
  - Die Zahlen sieht der Assistent schon mit dem Bereich „Stress“, die Titel nur mit „Termine“.

## Konsequenzen

- **Einrichtung:** Kein OAuth, keine App-Registrierung, kein Ablauf nach 7 Tagen. Die Person kopiert eine Adresse.
- **Nur lesen:** kindly kann in den Kalendern nichts ändern.
- **Aktualität:** Google und Microsoft aktualisieren die Datei mit Verzögerung, Microsoft laut eigener Angabe teils erst nach Stunden. Für Muster über Wochen reicht das.
- **Mehrere Kalender:** Je Dienst kann zunächst eine Adresse verbunden werden, weil es eine Verbindung je Quelle gibt.
- **Geheimnis der Adresse:** Wer die Adresse kennt, sieht den Kalender. Beim Trennen sollte die Person sie bei Google zurücksetzen bzw. bei Outlook die Veröffentlichung aufheben.
- **Geteilte Kalender:** Titel und Orte stehen im Klartext in den Rohdaten, geschützt wie alle Rohdaten durch Row-Level Security. Sie können Namen Dritter enthalten. Das gehört vor einer Vermarktung in die DSFA.
