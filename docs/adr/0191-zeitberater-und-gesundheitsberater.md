# ADR-0191: Ein externer Zeitberater fragt kindly; kindly hat ein Veto, Ben entscheidet

- Status: Angenommen
- Datum: 2026-12-16

> **Fassung für die Veröffentlichung.** Das Original enthält Beispiele aus einem echten Alltag. Hier stehen die Entscheidungen.

## Kontext

Manche lassen ihren Kalender von einem externen KI-Assistenten planen (im Folgenden: Zeitberater). Er soll kindlys Assistenten um Einschätzungen bitten können, ohne Gesundheitsdaten zu bekommen.

## Entscheidung

1. **Rollen:** kindly schätzt ein und hat ein Veto. Der Zeitberater plant und fragt bei einem Veto die Person. Die Person entscheidet, und kindly erfährt die Entscheidung.
2. **Datensparsamkeit:** Der Zeitberater bekommt nie Rohdaten oder Befunde, nur Einschätzungen in Sätzen und fester Struktur. Das steht in der Anweisung; vollständig prüfen kann es der Code nicht.
3. **Schnittstelle:** MCP unter `/mcp` mit OAuth 2.1 (Autorisierungscode + PKCE, Bibliothek django-oauth-toolkit, BSD-2-Clause). Registrieren dürfen sich nur Clients mit den Rücksprungadressen aus `KINDLY_MCP_REDIRECTS`. Die Werkzeuge:
   - `get_guidance`: die Tageseinschätzung, immer aus der heutigen Morgenanalyse des Assistenten;
   - `check_plan_v2`: ok, Bedenken oder Veto; zuerst feste Regeln, nur im Zweifel ein Modell;
   - `ask_kindly_v2` und `get_reply`: ein Gespräch mit kindlys Assistenten, nur lesend, höchstens 40 Züge am Tag;
   - `report_decision`: die Entscheidung der Person, sie geht ins Gedächtnis;
   - `set_load_rules`: Titelanfänge, die nicht als Belastung zählen.
4. **Veto nur bei harten Grenzen:** krank, ärztliche Einschränkung, Schlafminimum, Überlastung. Sonst gibt es Bedenken. Das Veto ist eine Absprache, weil der Zeitberater selbst in den Kalender schreibt.
5. **kindlys Kalender:** Dort trägt der Assistent ein, was zu Gesundheit und Selbstfürsorge gehört, auf Wunsch mit Hin- und Rückweg. Wird auf einen seiner Einträge ein Termin gelegt, verschiebt er ihn in die nächste freie Zeit desselben Tages und sagt es im Chat.
6. **Zugang:** eigene Einwilligung in den Einstellungen des Assistenten, zweiter Faktor, Widerruf mit einem Klick, Protokoll jedes Abrufs. Ein neues Passwort und das Beenden der Sitzungen durch die Verwaltung beenden auch diesen Zugang.

## Was als belegte Zeit zählt

- **Kalender nur zur Orientierung** (`plan_calendars`): Ihre Termine werden angezeigt, zählen aber nie als belegt. Der Assistent sieht sie getrennt vom Tag (`template_only`) und rät nie, als fänden sie statt.
- **Geteilte Kalender** (`shared_calendars`): Dort stehen auch Termine, die nur eine andere Person betreffen. Es gilt der Reihe nach: das Wort der Person (`mark_appointment`), der Titelanfang (`not_busy_titles`), die Einschätzung durch ein kleines Modell anhand einer Beschreibung in eigenen Worten (`shared_note`). Gespeichert wird nur ja oder nein mit einem Fingerabdruck, kein Text. Im Zweifel zählt ein Termin.
- **Pausen** zählen nicht als Belastung, bleiben aber belegt. **Tägliche Routinen** nimmt eine Liste je Person aus der Belastung heraus (`planner.routines`).
- **Freie Einträge:** Der Assistent kann Einträge als „frei“ anlegen. Sie zählen nicht als Belastung.
- Die Begründung eines Vetos nennt die gezählten Termine mit ihrem Kalender und die Grenzen.

## Gedächtnis und Ehrlichkeit

- Beide Gespräche, das im Chat und das mit dem Zeitberater, kennen die Einträge der letzten 7 Tage aus dem Protokoll. Kopiert wird nichts.
- Was gesagt wurde und warum, steht nur im Protokoll. Fehlt es dort, sagt der Assistent, dass es nicht festgehalten ist (`exchange.HONEST`).
- Meldet der Zeitberater eine Entscheidung der Person, passt kindlys Assistent **nur eigene Einträge** sofort an, nie Termine der Person.

## Technische Folgen

- Die Werkzeuge laufen als die Person, aber ohne umschließende Transaktion (`session_subject`), sonst sieht der Assistenten-Prozess eine wartende Frage zu spät.
- Ändern sich die Felder eines Werkzeugs, bekommt es einen neuen Namen, weil Clients die alten Felder behalten.

## Was wir dafür aufgeben

- Eine weitere Abhängigkeit und eine öffentlich erreichbare Schnittstelle mit eigenem Schutzbedarf.
- Das Veto ist nicht technisch erzwungen.
- Titel aus geteilten Kalendern gehen an den Modellanbieter. Die Einschätzung kann irren, deshalb gibt es Anzeige und Korrektur.
