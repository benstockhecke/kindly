# kindly installieren

Diese Anleitung setzt **kein Vorwissen** voraus. Du musst nicht wissen, was ein Server ist, und du musst
keine Befehle verstehen. Am Ende läuft kindly auf einem Server, der dir gehört, und du hast dein erstes Konto.

*English: [en.md](en.md)*

## Welchen Weg nimmst du?

| | **A: Gemieteter Server, mit KI-Assistent** | **B: Zu Hause** | **C: Von Hand** |
|---|---|---|---|
| Für wen | für fast alle | wenn schon ein Gerät im Haus immer läuft | wenn du dich mit Linux auskennst |
| Erreichbar | von überall | nur im eigenen WLAN | wie du willst |
| Kosten | Server ab etwa 5 € im Monat, Domain etwa 1 € im Monat | Strom | wie A oder B |
| Deine Arbeit | etwa zwei Stunden, meist Warten und Abschreiben | etwa eine Stunde | etwa eine Stunde |

**Wenn du unsicher bist, nimm Weg A.** Dabei erledigt ein KI-Assistent die technische Arbeit, und du tust
nur, was niemand für dich tun darf: bezahlen, Passwörter eingeben, dein Konto anlegen. Die Preise sind
Richtwerte; sie ändern sich.

---

# Weg A: Gemieteter Server, mit KI-Assistent

## A1. Fünf Wörter, die du brauchst

- **Server:** ein Computer in einem Rechenzentrum, der immer an ist. Du mietest ihn monatlich. Die kleine,
  günstige Sorte heißt „vServer“ oder „VPS“.
- **Domain:** der Name, unter dem kindly im Browser erreichbar ist, zum Beispiel `kindly.mein-name.de`.
- **Terminal:** ein Fenster auf deinem Computer, in das man Befehle als Text eingibt. Auf dem Mac heißt das
  Programm „Terminal“, unter Windows „PowerShell“ oder „Terminal“. Du brauchst es nur, um einzelne Zeilen
  hineinzukopieren.
- **KI-Assistent (Agent):** ein KI-Programm, das nicht nur antwortet, sondern auf deinem Computer selbst
  Befehle ausführen kann. Das ist der Unterschied zu einem gewöhnlichen Chatfenster.
- **Zweiter Faktor:** ein sechsstelliger Code aus einer App auf deinem Handy, den du zusätzlich zum Passwort
  eingibst.

## A2. Was du bereitlegst

- [ ] einen Computer (Windows, Mac oder Linux),
- [ ] dein Handy mit einer **Authenticator-App** (zum Beispiel Aegis, 2FAS, oder die deines Passwortmanagers),
- [ ] **zwei Mailadressen**: eine für das Verwaltungskonto, eine zweite für dein eigenes Konto mit deinen
      Gesundheitsdaten (warum, steht in Abschnitt 2 unten),
- [ ] einen **Passwortmanager** oder Papier und Stift. Du wirst drei Dinge aufschreiben, die niemand für dich
      wiederherstellen kann,
- [ ] ein Zahlungsmittel für Server und Domain.

## A3. Server mieten

Du kannst jeden Anbieter nehmen, der vServer vermietet. Als Beispiel dient hier netcup; bei anderen heißen
die Dinge ähnlich.

1. Wähle den **kleinsten vServer mit mindestens 4 GB Arbeitsspeicher** (2 GB reichen zur Not) und mindestens
   20 GB Speicherplatz. Standort: am besten in deinem Land oder in der EU.
2. Wenn bei der Bestellung oder danach ein **Betriebssystem** gewählt wird: nimm **Debian 13** (oder
   Debian 12, Ubuntu 24.04). Keine „Zusatzsoftware“, kein „Control Panel“.
3. Nach der Bestellung bekommst du eine Mail mit zwei Angaben, die du brauchst:
   - die **IP-Adresse** des Servers (vier Zahlen mit Punkten, zum Beispiel `203.0.113.10`),
   - das **root-Passwort**. Das ist der Generalschlüssel zum Server. **Gib es niemandem, auch nicht dem
     KI-Assistenten.** Du tippst es später ein einziges Mal selbst ein.

## A4. Domain besorgen und auf den Server zeigen lassen

1. Bestelle eine Domain, am einfachsten beim selben Anbieter. Der Name ist egal; er sollte dir gefallen.
2. Im Kundenbereich gibt es bei der Domain einen Bereich **„DNS“**. Lege dort einen Eintrag an:

   | Feld | Wert |
   |---|---|
   | Typ | `A` |
   | Name (auch „Host“) | `kindly` |
   | Wert (auch „Ziel“, „Destination“) | die IP-Adresse deines Servers |

   Damit heißt dein kindly später `kindly.deine-domain.de`.
3. Speichern. Bis der Eintrag überall gilt, vergehen meist Minuten, selten ein paar Stunden. Der Assistent
   prüft das später selbst.

Wenn du die Stelle nicht findest: Frag deinen KI-Assistenten, er erklärt dir die Seiten deines Anbieters.
Den Eintrag anlegen musst du selbst, denn er hat keinen Zugang zu deinem Kundenkonto.

## A5. Ein Postfach für den Versand

kindly verschickt Einladungen und Links zum Zurücksetzen eines Passworts per Mail. Dafür braucht es ein
Postfach, über das es senden darf. Du kannst eines nehmen, das du schon hast, oder ein neues anlegen (bei
vielen Domain-Paketen ist eines dabei).

Suche in den Hilfeseiten deines Mailanbieters nach „SMTP“ und notiere:

- den **Postausgangsserver** (zum Beispiel `smtp.beispiel.de`),
- den **Port** (meist `587`),
- den **Benutzernamen** (meist die Mailadresse),
- das **Passwort**. Viele Anbieter verlangen dafür ein eigenes „App-Passwort“, das du im Kundenbereich des
  Mailanbieters erzeugst. Nimm das, wenn es eines gibt: Du kannst es später einzeln wieder sperren.

Das Passwort gibst du später selbst ein, nicht dem Assistenten.

## A6. Den KI-Assistenten einrichten

Du brauchst einen KI-Assistenten, der auf deinem Computer **Befehle ausführen** kann. Solche Programme heißen
„Agent“ oder „Coding-Agent“; Beispiele sind Claude Code, Codex CLI oder Gemini CLI. Installiere eines nach
der Anleitung seines Herstellers. Die meisten kosten ein Abo oder werden nach Verbrauch bezahlt; eine
Installation von kindly braucht wenig davon.

Ein gewöhnliches Chatfenster im Browser reicht nicht, weil es nichts ausführen kann. Wenn du nur das hast,
kannst du es trotzdem nutzen: Zeig ihm die Datei [`install/AGENT.md`](../../install/AGENT.md), lass dir jeden
Befehl geben und kopiere ihn selbst ins Terminal.

**Wie du mit dem Assistenten umgehst:**

- Er fragt, bevor er etwas ausführt. Solange er dieser Anleitung folgt, kannst du zustimmen.
- **Tippe nie ein Passwort in das Gespräch.** Alles, was du dort schreibst, geht an den Hersteller des
  Assistenten. Für Passwörter gibt er dir eine Zeile, die du selbst im Terminal ausführst.
- **Sag Nein und frag nach**, wenn er etwas löschen will, in dem `volume`, `down -v`, `prune` oder
  `rm -rf` vorkommt. Dort liegen deine Daten.
- Wenn du etwas nicht verstehst: Frag ihn „Erklär mir das so, als hätte ich noch nie einen Computer
  eingerichtet.“ Das darf man so oft sagen, wie man will.

## A7. Der Auftrag

Starte den Assistenten und kopiere diesen Text hinein. Ersetze vorher die vier Stellen in spitzen Klammern.

```text
Bitte installiere kindly auf meinem gemieteten Server. Ich habe keine technische Erfahrung.

Lies zuerst diese Anleitung für dich und halte dich genau daran:
https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md

Meine Angaben:
- IP-Adresse des Servers: <203.0.113.10>
- Domain für kindly: <kindly.meine-domain.de>
- Meine Mailadresse für das Verwaltungskonto: <ich@beispiel.de>
- Sprache: Deutsch
- Postfach für den Versand: Server <smtp.beispiel.de>, Port 587, Benutzername <ich@beispiel.de>

Erkläre mir jeden Schritt in einem einfachen Satz, bevor du ihn tust. Stelle mir immer nur eine Frage auf
einmal. Frage mich nie nach einem Passwort; gib mir stattdessen den Befehl, den ich selbst eingebe.
```

## A8. Was jetzt passiert

Der Assistent arbeitet etwa eine halbe Stunde. Das meiste tut er allein. **Viermal bist du dran:**

| Wann | Was du tust |
|---|---|
| Am Anfang | Du kopierst **eine Zeile** in dein Terminal und tippst das **root-Passwort** aus der Mail deines Anbieters. Beim Tippen erscheint nichts, auch keine Sternchen. Das ist normal. Vorher fragt das Terminal, ob du dem Server vertraust: Antworte `yes`. |
| Nach der Installation | Du kopierst eine Zeile ins Terminal und tippst das **Passwort des Postfachs**. kindly schickt dir dann eine Testmail. |
| Danach | Du kopierst eine Zeile ins Terminal. Sie zeigt das **Sicherungspasswort**. **Schreib es auf.** Ohne es lässt sich keine Sicherung zurückspielen, und niemand kann es dir wiederbeschaffen. |
| Am Ende | Der Assistent gibt dir einen **Link**. Damit legst du dein Verwaltungskonto an (nächster Abschnitt). Der Link gilt einen Tag und nur einmal. |

Was der Assistent in dieser Zeit tut, in normalen Worten: Er bringt den Server auf den neuesten Stand und
schaltet automatische Sicherheitsupdates ein. Er schließt alle Zugänge bis auf die drei, die kindly braucht.
Er stellt den Zugang so ein, dass man nur noch mit einem Schlüssel hineinkommt, der auf deinem Computer
liegt, und nicht mehr mit einem Passwort. Er installiert kindly, holt ein Zertifikat für die verschlüsselte
Verbindung und richtet eine Sicherung für jede Nacht ein. Am Schluss prüft er alles.

**Drei Dinge hast du am Ende aufgeschrieben:**

1. das **Sicherungspasswort**,
2. die **Adresse** deines kindly (`https://kindly.deine-domain.de`),
3. wo der **Schlüssel zum Server** liegt: die Datei `kindly_ed25519` im Ordner `.ssh` in deinem
   Benutzerordner. Kopiere sie in deinen Passwortmanager oder auf einen USB-Stick. Geht dein Computer
   verloren, kommst du sonst nur über den Kundenbereich deines Anbieters wieder auf den Server.

Weiter geht es mit **„1. Dein Verwaltungskonto“**.

---

# Nach der Installation (alle Wege)

## 1. Dein Verwaltungskonto

Öffne den Link, den du am Ende der Installation bekommen hast, im Browser.

**Passwort wählen.** Mindestens 15 Zeichen. Ein ganzer Satz lässt sich am leichtesten merken.

![Die Seite „Konto anlegen“ mit dem Feld für das neue Passwort](img/admin-set-password.png)

**Zweiten Faktor einrichten.** Öffne die Authenticator-App auf dem Handy, wähle dort „Hinzufügen“ oder das
Plus und halte die Kamera auf das schwarzweiße Quadrat. Die App zeigt dann einen sechsstelligen Code; tippe
ihn unten ein. Danach zeigt kindly **Wiederherstellungscodes**: Schreib sie auf. Mit ihnen kommst du hinein,
wenn das Handy weg ist.

![Die Seite „Authenticator-App aktivieren“ mit dem Quadrat zum Scannen](img/admin-second-factor.png)

**Die Einführung.** Du bist jetzt in der Verwaltung. Eine kurze Einführung zeigt dir die wichtigsten Stellen.
Du kannst sie jederzeit wieder aufrufen: im Menü an deinem Namen oben rechts, unter „Einführung zeigen“.

![Die Verwaltung mit dem ersten Schritt der Einführung](img/admin-tour-start.png)

## 2. Dich selbst und andere einladen

**Das Verwaltungskonto verwaltet nur.** Es hat keine eigenen Gesundheitsdaten und sieht auch die der anderen
nicht. Für deine eigenen Daten lädst du dich selbst als Person ein, **mit deiner zweiten Mailadresse**. So
bleibt getrennt, wer verwaltet und wessen Daten es sind.

Geh in der Verwaltung auf **„Einladungen“** und dann auf **„Jemanden einladen“**. Trag die Mailadresse ein.
Die Person bekommt eine Mail mit einem Link.

![Die Seite „Einladungen“ in der Verwaltung](img/admin-invitations.png)

## 3. Dein eigenes Konto

Öffne den Link aus der Einladungsmail. Am besten in einem anderen Browser oder in einem privaten Fenster,
damit du nicht noch als Verwaltung angemeldet bist.

1. Passwort wählen, wie oben.
2. **Einwilligung.** kindly speichert Gesundheitsdaten nur mit deiner ausdrücklichen Einwilligung.

   ![Die Seite „Deine Einwilligung“](img/person-consent.png)

3. **Themen wählen.** Such aus, wofür du kindly nutzen willst. Das lässt sich jederzeit ändern.

   ![Die Auswahl der Themen beim ersten Start](img/person-welcome.png)

4. **Die Einführung.** Auch hier zeigt dir eine kurze Einführung, wo was ist.

   ![Die Startseite mit dem ersten Schritt der Einführung](img/person-tour-start.png)

   Du findest sie wieder im Menü an deinem Namen, unter „Einführung zeigen“. Dort stehen auch die
   Einstellungen, in denen du Uhr, Waage oder Apps verbindest.

   ![Das Menü am Namen mit „Einstellungen“ und „Einführung zeigen“](img/person-menu.png)

Auf dem Handy öffnest du dieselbe Adresse im Browser. Über „Zum Home-Bildschirm“ im Menü des Browsers liegt
kindly dann wie eine App auf dem Handy.

<img src="img/phone-start.png" alt="Die Startseite auf dem Handy" width="260">

## 4. Sichern

- kindly macht **jede Nacht um 3:15 Uhr** eine verschlüsselte Sicherung. Die letzten sieben bleiben. Die
  Verwaltung zeigt, wann die letzte lief, und warnt, wenn sie ausbleibt.
- **Eine Sicherung, die nur auf dem Server liegt, geht mit dem Server verloren.** Hol sie regelmäßig auf
  deinen Computer, zum Beispiel einmal im Monat. Sag deinem KI-Assistenten:

  ```text
  Hole die Sicherungen von meinem kindly-Server auf meinen Computer. Die Anleitung für dich:
  https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md
  ```

- Zurückspielen lässt sich eine Sicherung nur mit dem **Sicherungspasswort**.

## 5. Aktualisieren

kindly sucht nicht selbst nach neuen Versionen, weil es von sich aus nichts nach außen sendet. Auf GitHub
kannst du dich benachrichtigen lassen („Watch“ → „Custom“ → „Releases“). Dann sagst du deinem Assistenten:

```text
Aktualisiere mein kindly und prüfe danach, ob alles läuft. Die Anleitung für dich:
https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md
```

Vor jeder Aktualisierung entsteht von selbst eine Sicherung. Die Sicherheitsupdates des Servers selbst
installieren sich automatisch.

## 6. Wenn etwas nicht klappt

Sag deinem Assistenten, was du siehst, möglichst wörtlich, und bitte ihn:

```text
Mit meinem kindly stimmt etwas nicht: <was du siehst>. Prüfe es mit install/check.sh und behebe die Ursache.
Lösche dabei nichts. Die Anleitung für dich:
https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md
```

Häufige Fälle:

- **Der Link für das Verwaltungskonto ist abgelaufen.** Der Assistent kann einen neuen ausstellen.
- **Die Einladung kommt nicht an.** Sieh im Spam-Ordner nach. Sonst stimmt etwas mit dem Postfach für den
  Versand nicht; oft fehlt ein App-Passwort.
- **Passwort vergessen.** Auf der Anmeldeseite kannst du es zurücksetzen; kindly schickt dir einen Link per Mail.
- **Handy mit der Authenticator-App verloren.** Nimm einen Wiederherstellungscode.
- **Der Browser zeigt eine Warnung zum Zertifikat** (nur Weg A): Dann zeigt die Domain nicht auf deinen
  Server, oder der Anbieter sperrt den Zugang in einer eigenen Firewall im Kundenbereich.

Wenn ihr nicht weiterkommt, öffne ein Issue auf GitHub. **Füge nie echte Gesundheitsdaten, Passwörter, das
Sicherungspasswort oder den Link für das Verwaltungskonto ein.**

---

# Weg B: Zu Hause

kindly läuft auf einem Gerät in deinem Heimnetz und ist nur von dort erreichbar. Du brauchst keine Domain
und keinen gemieteten Server.

- **Gerät:** ein Mini-PC, ein NAS oder ein Raspberry Pi 4 oder 5 mit mindestens 4 GB Arbeitsspeicher, mit
  Linux, immer an. Mindestens 10 GB freier Speicherplatz.
- **Mit KI-Assistent:** Gib ihm den Auftrag aus A7 und schreibe statt Server und Domain: „kindly soll zu
  Hause auf dem Gerät mit der Adresse `<192.168.1.50>` laufen, nur im Heimnetz.“
- **Der Browser warnt beim ersten Aufruf vor dem Zertifikat.** Das ist zu Hause normal: kindly stellt sich
  das Zertifikat selbst aus, und dein Browser kennt den Aussteller nicht. Wähle „Erweitert“ und „Weiter zu …“.
  Dauerhaft ohne Warnung: Lass dir vom Assistenten das Zertifikat des Ausstellers geben und importiere es
  auf deinen Geräten:

      cd ~/kindly && docker compose exec caddy cat /data/caddy/pki/authorities/local/root.crt > kindly-ca.crt

- **Mail ohne Postfach:** Zu Hause kann kindly seine Mails selbst auffangen. Du liest sie unter
  `https://<Adresse>/mailpit/`. **Achtung:** Jedes Gerät in deinem Heimnetz kann dieses Postfach öffnen und
  damit auch Einladungen und Links zum Zurücksetzen benutzen. Nimm das nur, wenn du allen Geräten und
  Menschen in deinem Heimnetz vertraust.
- Du kannst später auf einen gemieteten Server umziehen: Eine Sicherung lässt sich dort wieder einspielen.

---

# Weg C: Von Hand

Für alle, die ein Terminal gewohnt sind. Voraussetzungen: Linux, Docker mit dem Compose-Plugin, `curl`,
`gnupg`, mindestens 2 GB Arbeitsspeicher. Für den Betrieb im Internet: eine Domain, die auf den Server zeigt,
und die Ports 80 und 443 offen.

Ein frischer Debian- oder Ubuntu-Server lässt sich mit einem Skript vorbereiten (Updates, Docker, Benutzer
`kindly`, Firewall, SSH nur mit Schlüssel). Als root:

    curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/prepare-server.sh
    bash prepare-server.sh

Dann als der Benutzer, unter dem kindly laufen soll:

    curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/install.sh
    bash install.sh

Der Installer fragt nach Sprache, Betriebsart (zu Hause oder im Internet), Adresse, deiner Mailadresse und
dem Postfach für den Versand. Am Ende zeigt er die Adresse, den Link für das Verwaltungskonto und das
Sicherungspasswort. kindly liegt danach im Ordner `kindly` im Benutzerverzeichnis.

| Befehl | Wozu |
|---|---|
| `~/kindly/install/check.sh` | prüft Dienste, Domain, Zertifikat, Mail, Sicherung |
| `~/kindly/install/backup.sh` | Sicherung jetzt (sonst jede Nacht) |
| `~/kindly/install/update.sh` | sichert, lädt die neue Version, prüft; zeigt bei einem Fehler den Rückweg |
| `~/kindly/install/mail.sh --test <Adresse>` | Passwort des Postfachs setzen und Testmail senden |
| `~/kindly/install/admin-link.sh <Adresse>` | neuer Link für das erste Verwaltungskonto |
| `~/kindly/install/restore.sh ~/kindly/backups/<Zeitpunkt>` | Sicherung einspielen; weigert sich, wenn schon Daten da sind |
| `cd ~/kindly && docker compose stop` / `up -d` | anhalten und starten |
| `cd ~/kindly && docker compose logs --tail 50 web` | nachsehen, wenn kindly nicht antwortet |

**Umziehen:** Auf dem neuen Gerät den Server vorbereiten, den Ordner `kindly` mit `backups`, `.env` und
`backup-password` hinüberkopieren, dann `restore.sh`. Fehlt `backup-password`, lege die Datei mit dem
notierten Sicherungspasswort an.

Die Einstellungen stehen in `~/kindly/.env`. Nach einer Änderung: `cd ~/kindly && docker compose up -d`.

---

## Was kindly nach außen sendet

kindly sendet nichts an seine Macher: keine Nutzungszahlen, keine Fehlerberichte, keine Suche nach Updates.
Nach außen geht nur:

- **Mails**, über das Postfach, das du angegeben hast.
- **Abrufe bei Diensten, die jemand selbst verbindet** (zum Beispiel Garmin oder ein Kalender), mit den
  Zugangsdaten dieser Person.
- **Wetter**, wenn jemand die Wetterquelle einschaltet: Der gewählte Ort geht an Open-Meteo.
- **Passwortprüfung:** Wer ein neues Passwort setzt, dessen Passwort wird gegen eine Liste gestohlener
  Passwörter geprüft (haveibeenpwned.com). Dabei verlassen nur die ersten fünf Zeichen eines Fingerabdrucks
  das Gerät, nie das Passwort.
- **Der Assistent**, nur wenn du ihn einschaltest und einen eigenen Schlüssel hinterlegst: Er sendet die
  Frage und die Daten, mit denen er arbeitet, an Anthropic. Das kostet je Nutzung Geld.
- **Zertifikat** (nur „Im Internet“): Dein Server holt es bei Let's Encrypt; dabei wird deine Domain genannt.

## Was nach der Installation aus ist

- Der **Assistent in kindly** (nicht zu verwechseln mit dem KI-Assistenten, der dir bei der Installation hilft).
- Quellen, für die du als Betreiber einen eigenen Zugang beim Anbieter brauchst (**Polar**, **Google
  Kalender schreiben**, **Outlook schreiben**).
- Quellen **ohne offizielle Schnittstelle** (**fddb**, **Yazio**). Sie lesen mit der Anmeldung der Person
  Daten, für die der Anbieter keinen offiziellen Weg anbietet. Prüfe die Nutzungsbedingungen des Anbieters,
  bevor du sie einschaltest (`KINDLY_SOURCE_FDDB=true` in `.env`; Yazio in der Verwaltung).
- Die **medizinnahen Funktionen**, die ein Betreiber eigens erlauben muss, und die **Beratung des Assistenten
  zu Training, Ernährung, Medikamenten und Behandlung**. kindly ist kein Medizinprodukt. Unter Verwaltung →
  Medizinische Funktionen steht zu jeder Funktion, was sie tut und ob sie an ist; lies das, bevor du etwas
  erlaubst.

## kindly für andere betreiben

- **Im eigenen Haushalt** (du, Partnerin oder Partner, Familie) gilt das Datenschutzrecht für dich als
  Betreiber in der Regel nicht („Haushaltsausnahme“ der DSGVO).
- **Für Menschen außerhalb** bist du „Verantwortlicher“ im Sinn der DSGVO, und Gesundheitsdaten sind besonders
  geschützt. Du brauchst unter anderem eine Datenschutzerklärung, ein Verzeichnis der Verarbeitungen und meist
  eine Datenschutz-Folgenabschätzung. Trage in `.env` ein, wer kindly betreibt (`KINDLY_OPERATOR_NAME`,
  `KINDLY_OPERATOR_ADDRESS`, `KINDLY_OPERATOR_EMAIL`) und wo es läuft (`KINDLY_OPERATOR_HOSTING`); kindly zeigt das in Datenschutzhinweis und Impressum.
- Diese Anleitung ist keine Rechtsberatung. Lass dich beraten, bevor du kindly für andere betreibst.
