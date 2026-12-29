# ADR-0104: Fehler mit Folgen für Daten und Freigaben (AP 2 des Tests vom 2026-12-07)

- Status: Angenommen
- Datum: 2026-12-08
- Ergänzt: [ADR-0086](0086-themen-und-funktionen.md), [ADR-0098](0098-schichten-der-apps.md), [ADR-0013](0013-protokolle.md)

## Kontext

Der Gesamttest vom 2026-12-07 fand Programmfehler, durch die Daten entstehen, die niemand eingegeben hat, mehr geteilt wird als gewollt, Eingaben verloren gehen oder der Export unvollständig ist (AP 2). Der Auftrag legt die Lösungen fest. Hier steht, wie sie umgesetzt sind und wo davon abgewichen wurde.

## Entscheidung

### Eingaben

- **Tagebuch-Regler (UXP-01):** `keep.js` stellt nach einem Fehler auch den Zustand „Regler gesetzt“ wieder her: Versteckte Felder mit `data-keep` werden mitgesichert. Wiederhergestellte Werte lösen ein `input`-Ereignis mit der Markierung `kindlyRestore` aus. `diary.js` wertet nur echte Berührungen als „gesetzt“. Der Server speicherte ohnehin nur gesetzte Regler.
- **Sitzungsende (B01, WCAG 2.2.1):**
  - Zwei Minuten vor dem Abmelden wegen Inaktivität öffnet sich ein Dialog (`role="alertdialog"`) mit „Angemeldet bleiben“. Der Knopf ruft `/session/keep-alive/` auf; das zählt als Aktivität. Die Höchstdauer einer Anmeldung (12 Stunden) verlängert er nicht. Kurz davor sagt der Dialog, dass man jetzt speichern sollte.
  - Läuft die Zeit trotzdem ab, behält `keep.js` das Formular, an dem gearbeitet wurde. Nach der Anmeldung, auch mit zweitem Faktor, wird es auf seiner Seite wieder ausgefüllt (höchstens 30 Minuten, nur in diesem Tab).
  - Wurde ein Formular nach dem Ablauf gesendet, führt die Anmeldung zurück auf die Seite des Formulars statt auf die Adresse, an die es ging.
  - Die Meldung über das Abmelden ist jetzt ein Alarm und wird vorgelesen.
- **Zahlen (I18N-02):** Ein Parser für alle Eingaben, `core.numbers.parse_decimal`.
  - „10.000“ Schritte sind zehntausend, „36,5“ und auch „36.5“ sind Kommazahlen.
  - „1.234“ bei einem Messwert ist mehrdeutig. Dann fragt kindly zurück, statt zu raten. Ganze Zahlen (Schritte) nehmen es als Tausender.
  - Maschinelle Quellen (BLS, Laborbefunde, Mengen aus Ernährungsdatenbanken) lesen deutsch; Mehrdeutiges wird dort weggelassen.
  - Ein Test lehnt neues `replace(",", ".")` ab.
- **„Gespeichert“ sichtbar (UXP-06):** Die Meldungen bleiben oben im Blick (`position: sticky`). Springt die Seite nach dem Speichern zu einem Abschnitt, bekommt die Bestätigung den Fokus.

### Freigaben

- **Vertauschte Kästchen (UXP-04):** „Pläne vorschlagen“ und „Vollmacht“ stehen jeweils im eigenen Label, das Kästchen vor dem Text. Die Vollmacht trägt einen roten Rand und einen Warnhinweis.
- **Neue Freigabe (UXP-14):** Es ist kein Bereich vorab angehakt, von den Ansichten nur „Aktuelle Werte“. Die übliche Auswahl der Rolle steht als Vorschlag mit „Diese anhaken“ dabei, aber nie der Download als Tabelle. Link und Zugangscode haben Kopierknöpfe.
- **Verknüpftes Fachkonto (UXP-03):** Ist der Kontakt im Adressbuch mit einem Fachkonto verknüpft, geht die Freigabe direkt an dieses Konto, ohne E-Mail-Adresse. Die Person weiß über das Verzeichnis ohnehin, dass das Konto existiert; die Anmeldeadresse bleibt verborgen. Die Fachperson bekommt die übliche Benachrichtigung.
- **Schwerpunkt-Anfrage (FA-01):** Vorbelegt sind nur Werte, die schon freigegeben sind. Die übrigen Werte des Rollenprofils stehen als Vorschlag darunter. Auf der Personenseite gibt es „Weitere Werte anfragen“.
- **Entscheidung über eine Anfrage (FA-02):** Werte, die einen neuen Bereich öffnen würden, sind nicht vorab angehakt, und wenn doch, dann standardmäßig „nur dieser Wert“. Spalte „Freigeben?“ statt „Merken“, Hinweis „würde diesen Bereich öffnen“.

### Export (DB-01 bis DB-04)

- Ergänzt: Adressbuch, Erinnerungen mit Abhakungen, Behandlungsplan mit Herkunft, Notizen für die Sitzung, Beta-Rückmeldungen mit Seitenbild, wann die Gegenseite eine Freigabe angesehen hat, Sicherheitsprotokoll der letzten 12 Monate, Sitzungen, alle Profilfelder, Praxen, Einwilligung.
- Verschlüsselte Teile in Rohdatensätzen (Titel geplanter Aktivitäten, Tagebuchnotizen) stehen im Klartext.
- Was sich nicht entschlüsseln lässt, steht als `{"unreadable": true}` im Export, mit einer Warnung ohne Inhalt im Log.
- **Ein Test findet jedes Modell mit Personenbezug** (Feld `subject`, `user` oder `grantee`). Es muss einem Abschnitt des Exports zugeordnet sein oder mit Begründung in der Ausnahmeliste stehen (zum Beispiel Zugangsdaten der Quellen, die Auftragstabelle, abgeleitete Merkmale).
- Nicht umgesetzt ist DB-05 (Export im Worker statt im Speicher des Webprozesses). Heutige Konten brauchen unter einer Sekunde.

### Datenbank-Protokoll (DB-06)

PostgreSQL läuft mit `log_min_error_statement=panic`, im Image festgelegt. Eine fehlgeschlagene Anweisung erscheint damit nicht mehr mit ihren Werten im Log. Ein Test prüft die Einstellung.

### Übersetzungskatalog (I18N-01)

Der Katalog enthielt 14.000 Zeilen Docker-Build-Protokoll: Mein Übersetzungsskript baute das Image im selben Aufruf. Jetzt wird zuerst gebaut und dann nur der Katalog gelesen. Ein Test prüft, dass `django.po` mit seinem Kopf beginnt, kein Build-Protokoll enthält und nichts unübersetzt oder unscharf ist.

## Folgen

- Neue Bereiche und Ansichten in einer Freigabe wählt die Person ausdrücklich. Das kostet einen Klick mehr.
- Bestehende Freigaben bleiben, wie sie sind. Ob durch UXP-04 ungewollte Vollmachten entstanden sind, prüft Ben in der Produktion (Abschnitt 5 des Auftrags).
- Die Tests für Tagebuch-Regler, Sitzungsdialog und Kopierknöpfe prüfen das HTML und die Serverseite. Ein Browsertest mit Playwright gehört in den Barrierefreiheitslauf (AP 7).
