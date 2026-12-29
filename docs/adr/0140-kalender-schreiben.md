# ADR-0140: Einträge in Google und Outlook schreiben, auf Wunsch der Person

- Status: Angenommen
- Datum: 2026-12-09

## Kontext

Seit ADR-0138 schlägt die KI Zeiten für Trainings und Termine vor und beachtet dabei die verbundenen Kalender. Bestätigte Vorschläge landen aber nur in kindlys eigenem Kalender. Ben: „Das sollte der Nutzer entscheiden können. Die API sollte das hergeben.“

Die Kalender sind über ihre geheime iCal-Adresse verbunden (ADR-0090). Darüber kann man nur lesen. Schreiben geht nur über die Schnittstellen, also die Google Calendar API und Microsoft Graph, und beide verlangen die Zustimmung der Person per OAuth.

Ben hat sich für Weg A mit Weg C als Übergang entschieden („mache alles nach deiner Empfehlung“).

## Entscheidung

### A. Schreiben als eigene Verbindung, nur auf Wunsch

Zwei neue Quellen:

- **Google Kalender (schreiben)** (`gcal_write`)
- **Outlook Kalender (schreiben)** (`outlook_write`)

Wer sie nicht verbindet, bei dem schreibt kindly nichts. Das Verbinden ist die Entscheidung der Person, das Trennen beendet sie.

**Anmeldung**

- Sie läuft wie bei Polar (ADR-0097): Zustimmung auf der Seite von Google bzw. Microsoft.
- Der Web-Prozess speichert nur den einmaligen Code, verschlüsselt. Der Worker tauscht ihn mit dem Client-Secret gegen Tokens. Das Secret hat nur der Worker.
- Die Zugriffstokens laufen nach einer Stunde ab. Der Worker erneuert sie selbst und speichert sie wieder verschlüsselt.

**Wohin geschrieben wird**

- kindly legt im Konto einen eigenen Kalender „kindly“ an und schreibt nur dort hinein.
- **Google:** Das Recht `calendar.app.created` erlaubt nur Kalender, die kindly selbst angelegt hat, und deren Termine. Die übrigen Kalender kann kindly gar nicht sehen. Dazu kommt `openid` für die Kennung des Kontos.
- **Microsoft:** Ein so enges Recht gibt es dort nicht. Es braucht `Calendars.ReadWrite` (dazu `openid` und `offline_access`). Die Beschränkung auf den Kalender „kindly“ ist kindlys eigene Regel im Code.

**Was geschrieben wird**

- Geschrieben werden die Einträge aus kindlys Kalender, die die Person angelegt oder angenommen hat (Status geplant, erledigt oder ausgefallen).
- Dazu gehören auch Termine, die über die KI bestätigt wurden, und Einträge aus Themen wie „Rückenübungen“ oder Selbstfürsorge. Das hat Ben mit „nur Bestätigtes“ gewählt.
- **Nicht geschrieben werden:**
  - offene oder abgelehnte Vorschläge;
  - Aufgaben und Trainings des Plans (careplan);
  - die aus den Kalendern gelesenen Termine;
  - die Notiz eines Eintrags. Nur der Titel geht hinaus.
- **Umfang:** Einträge ab gestern sowie alle wöchentlichen. Wöchentliche werden als Serie angelegt, Einträge ohne Uhrzeit als ganztägig und „frei“. Ältere Einträge bleiben dort, wie sie sind.
- **Änderungen:**
  - In kindly geändert heißt dort geändert. In kindly gelöscht oder abgelehnt heißt dort gelöscht.
  - Löscht die Person einen Termin dort, schreibt kindly ihn nicht wieder, bis sich der Eintrag in kindly ändert.
  - Löscht sie den ganzen Kalender „kindly“, legt kindly bei der nächsten Änderung einen neuen an.

**Wie abgeglichen wird** (`planner/mirror.py`)

- Jede Änderung an einem Eintrag markiert die Schreib-Verbindungen der Person als fällig, über ein Django-Signal an `PlanEntry`. Das deckt den Kalender, die KI und die Themen gleichermaßen ab.
- Das Markieren ist ein einziges `UPDATE … options || '{"due": true}'`. So geht keine Markierung verloren, während der Worker gerade schreibt: Er hält die Zeile gesperrt.
- Der Worker vergleicht dann, was dort stehen sollte, mit dem, was er geschrieben hat. Je Eintrag merkt er sich in `SourceConnection.options` die Termin-ID und einen Hash mit Schlüssel. Unveränderte Einträge kosten keinen Aufruf. Wird ein einzelner Eintrag abgelehnt, laufen die übrigen weiter.
- **Neue Datenbankregeln:**
  - Leseregel `worker_calendar_write`: Der Worker findet über alle Personen nur aktive Schreib-Verbindungen, bei denen etwas ansteht. Das ist wie `worker_pending` nur Planung, ohne Zugangsdaten und ohne Gesundheitsdaten.
  - Der Worker darf `options` von `source_connection` ändern.
- **Zugang zurückgezogen:** Wurde der Zugang bei Google oder Microsoft widerrufen, braucht die Verbindung Aufmerksamkeit. Die Person sieht „bitte neu verbinden“.

**Seiten**

- Die Quellenseite zeigt statt Datenarten, wie viele Einträge dort stehen, wann zuletzt abgeglichen wurde und was geschrieben wird und was nicht. Der Knopf heißt „Jetzt abgleichen“.
- Die Verbinden-Seite sagt vorher:
  - kindly schreibt nur in den eigenen Kalender „kindly“, nie die Notiz;
  - wer den Kalender dort sieht, liest die Titel;
  - kindly liest von dort nichts;
  - wie man es beendet.
- Der Kalender in kindly zeigt unten „In deinem anderen Kalender“, mit dem Stand oder einem Link zum Einrichten.

**Betrieb**

- Das Modul ist nur an, wenn eine Client-ID gesetzt ist:
  - `KINDLY_GOOGLE_CLIENT_ID` bzw. `KINDLY_MICROSOFT_CLIENT_ID`;
  - `KINDLY_MICROSOFT_TENANT`, Standard `common`, also private und Arbeitskonten.
- Die Secrets kommen mit `deploy/put-secret.sh <umgebung> google_client_secret|microsoft_client_secret` nur zum Worker.
- Für die Weiterleitung stehen `https://accounts.google.com` bzw. `https://login.microsoftonline.com` in der CSP unter `form-action`, aber nur wenn das jeweilige Modul an ist.

### C. Ein Eintrag als Datei, für alle ohne Verbindung

- Neben jedem eigenen Eintrag lädt ⤓ eine `.ics`-Datei, die jede Kalender-App öffnet.
- Sie enthält Ortszeit mit Zeitzone (Europe/Berlin, mit VTIMEZONE), damit eine wöchentliche Serie über die Sommerzeit hinweg bei ihrer Uhrzeit bleibt.
- Sie enthält den Titel, aber nie die Notiz.
- Spätere Änderungen kommen dabei nicht mit.

## Alternativen

- **B: kindly als abonnierbarer Kalender (eigene iCal-Adresse):** keine Anmeldung, aber Google und Outlook holen abonnierte Kalender nur alle paar Stunden bis einmal am Tag ab. Für ein Training heute Abend ist das zu spät. Verworfen.
- **Direkt in den Hauptkalender schreiben:** bequemer, aber dann mischt kindly sich in die übrigen Termine. Bei Google bräuchte es dafür das breite Recht `calendar.events`. Verworfen.
- **Lesen auch über OAuth umstellen:** möglich, wenn die Registrierungen stehen. Die iCal-Adresse funktioniert aber und braucht keine Zustimmung. Bleibt vorerst.

## Begründung

- Die Person entscheidet ausdrücklich und jederzeit widerruflich.
- Ein eigener Kalender lässt sich dort mit einem Klick aus- oder einblenden oder löschen. Bei Google begrenzt das Recht selbst, was kindly darf.
- Der Weg über den Worker hält die bestehenden Regeln ein: Der Web-Prozess hat kein Internet, Secrets hat nur der Worker, Tokens sind verschlüsselt.

## Konsequenzen

- **Ben muss zwei Apps registrieren**, eine bei Google Cloud und eine bei Microsoft Entra. Die Schritte stehen in [docs/quellen/kalender-schreiben.md](../quellen/kalender-schreiben.md). Ohne sie bleibt das Modul aus, und Weg C funktioniert trotzdem.
- **Google stuft Kalenderrechte als „sensibel“ ein.** Bis Google die App geprüft hat, gilt der Testmodus:
  - höchstens 100 eingetragene Testpersonen;
  - die Anmeldung läuft nach 7 Tagen ab, danach steht „bitte neu verbinden“ da;
  - für eine Beta tragbar, vor einer Vermarktung braucht es die Prüfung.
- **Google erlaubt als Rückleitungsadresse keine IP-Adresse.** Ein nur im Heimnetz erreichbares System kann deshalb nicht mit Google verbunden werden, nur eines mit eigener Domain.
- **Microsoft** zeigt „nicht verifizierter Herausgeber“, bis die App verifiziert ist.
- **Titel verlassen kindly:**
  - Die Person sieht vor dem Verbinden, wohin sie gehen.
  - Google und Microsoft werden für diese Titel zu Empfängern, wie bei Todoist (ADR-0139). Das gehört vor einer Vermarktung in die DSFA.
- Beim Trennen löscht kindly die Tokens sofort. Den Kalender „kindly“ und die Freigabe im Konto entfernt die Person selbst, weil der Web-Prozess Google und Microsoft nicht erreicht.
- Geprüft ist das nur gegen nachgebaute Server. Echte Konten folgen nach der Registrierung.

## Regulatorik

- **Zweckbestimmung:** Organisation der eigenen Woche, keine medizinische Funktion. Passt zu `docs/zweckbestimmung.md`.
- **MDR:** grün, keine Auswertung oder Empfehlung.
- **Neue Empfänger:** Google und Microsoft für die Titel der Einträge, nur auf Wunsch der Person. Ein Drittlandbezug (USA) besteht je nach Konto. Vor einer Vermarktung gehört das in die DSFA und die Datenschutzerklärung.

## Nachtrag 2026-12-17: Präfix und Erkennung der eigenen Einträge

**Anlass:** Der Assistent hatte „kindly: Ganzkörpertraining“ eingetragen, fand den Eintrag danach aber nicht mehr. Zwei Gründe:

- Den Kalender „kindly“ durfte er nicht lesen.
- Was kindly selbst schreibt, wirft der Lesepfad bewusst aus der Terminliste. Sonst würde es doppelt zählen.

Ben: „kindly Termine sollen den prefix ‚kindly:‘ nutzen (soll einstellbar sein). wenn kein prefix gesetzt ist, finde eine andere Lösung, damit kindly seine Termine erkennt.“

**Entscheidung:**

- **Präfix:** Es ist eine Einstellung der Schreibverbindung (Google und Outlook, `write_settings.prefix_field`), voreingestellt „kindly:“.
  - Es steht vor jedem Titel, auch vor „Hinweg:“ und „Rückweg:“, nie doppelt.
  - Termine, deren Titel damit beginnt, gelten beim Lesen als kindlys eigene, egal in welchem Kalender.
  - Leeres Präfix: Die Titel gehen ohne Präfix hinaus.
- **Erkennung ohne Präfix:** Sie gilt immer, auch mit Präfix. kindly kennt seine Termine an drei Merkmalen:
  - der Event-ID (wie bisher);
  - der Serien-ID: Ein einzelner Termin einer Wochenserie hatte bei Graph eine andere ID und rutschte bisher als „fremder Termin“ durch;
  - der iCal-UID, die kindly beim Anlegen mitspeichert. So erscheint der Termin in einem Kalender, der als Link gelesen wird.
  - Für schon geschriebene Termine fragt der Worker die iCal-UID nach, höchstens 50 je Lauf.
- **Umstellung:** Eine Migration markiert alle Schreibverbindungen einmal als fällig. Der Worker schreibt dann alles mit Präfix neu.
  - Ein Termin, den die Person dort gelöscht hat, bleibt gelöscht, wenn sich nur das Präfix ändert.
- **Assistent:** Er sieht kindlys eigene Einträge in `get_calendar`, markiert mit `by_kindly`.
  - Sie kommen aus kindlys Plan, nicht aus dem Kalender dort. Deshalb sind sie auch vor dem nächsten Abgleich da.
  - Geplante Einträge darf er mit `propose_removal` zum Entfernen anbieten. Die Person bestätigt per Knopf. kindly löscht den Eintrag im Plan, und der Abgleich nimmt ihn dort heraus. Ein wöchentlicher Eintrag fällt dabei für alle Wochen weg.
  - Lesen im Kalender „kindly“ ist erlaubt, sobald Schreiben dort erlaubt ist.

**Was man aufgibt:**

- Ein Termin, den die Person selbst mit dem Präfix beginnt, zählt als kindlys eigener. Er blockiert dann keine freien Zeiten mehr. Wer das nicht will, leert das Präfix oder wählt ein anderes.
- Das Präfix belegt Platz im Titel.
