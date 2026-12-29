# ADR-0193: Veröffentlichung als Open Source

- Status: Angenommen (bis zur Veröffentlichung ohne Folgen änderbar)
- Datum: 2026-12-22
- Geändert durch: ADR-0194 (Abschnitte 2 und 3: entwickelt wird jetzt im öffentlichen Repository)

## Kontext

Ben will kindly in naher Zukunft auf GitHub öffentlich machen, auch für Menschen ohne technische Vorkenntnisse
(Ben, 2026-12-22: „Entscheide selber und mache keine Fehler“). Bisher war kindly rein privat. Das Repository
enthält interne Unterlagen, Adressen der eigenen Umgebung und Logos fremder Marken. Prüfung und Plan:
[open-source/plan.md](../open-source/plan.md).

## Entscheidung

### 1. Lizenz: AGPL-3.0-or-later

- **Gewählt, weil** kindly ein Dienst im Netz ist. Die AGPL verlangt, dass jemand, der kindly verändert und
  anderen anbietet, die Änderungen offenlegt. Bei Gesundheitsdaten sollen Nutzer nachlesen können, was die
  Software tut, die ihre Daten hält.
- **Alternative Apache-2.0:** einfacher für Firmen, aber jeder dürfte eine geschlossene Fassung als Dienst
  anbieten. Verworfen.
- **Alternative MIT:** wie Apache, dazu ohne Patentklausel. Verworfen.
- **Was man aufgibt:** Manche Firmen fassen AGPL-Code nicht an. Für ein Projekt, das Privatleute selbst
  betreiben, wiegt das wenig.
- **Verträglichkeit:** Alle Abhängigkeiten sind permissiv lizenziert (Regel in `CLAUDE.md`). Das verträgt sich
  mit der AGPL. Die Regel bleibt bestehen: weiterhin keine GPL- oder AGPL-Abhängigkeiten, damit Ben die Lizenz
  später ändern kann.
- **Offen:** Ein großer Teil des Codes ist mit KI geschrieben. Wie weit daran Urheberrecht besteht, ist
  rechtlich nicht geklärt. Das ändert die Wahl nicht, gehört aber gesagt.

### 2. Veröffentlicht wird ohne Historie

- Das öffentliche Repository beginnt mit einem Commit. Die Historie bleibt auf dem internen Git-Server.
- **Grund:** Die Historie enthält interne Unterlagen, Adressen und den vollen Namen in jedem Commit. Sie zu
  bereinigen wäre fehleranfällig, und ein Fehler ließe sich nach der Veröffentlichung nicht zurückholen.
- **Was man aufgibt:** Außenstehende sehen nicht, wie der Code entstanden ist. Die ADRs erklären die
  Entscheidungen weiterhin.

### 3. Der öffentliche Stand wird erzeugt, nicht gepflegt

- Ein Skript baut ihn aus dem internen Repository. Es kopiert nur, was auf einer Liste des Erlaubten steht.
- Tests prüfen den erzeugten Stand: keine interne Adresse, kein Geheimnis, kein fremdes Logo.
- **Grund:** Eine Liste des Verbotenen übersieht Neues. Bei einer Liste des Erlaubten bleibt eine vergessene
  Datei intern, statt versehentlich öffentlich zu werden.
- Entwickelt wird weiter auf dem internen Git-Server. GitHub erhält je Version einen neuen Commit.

### 4. Sicher ab Werk

Nach einer frischen Installation sind aus:

- der Assistent (braucht einen eigenen Schlüssel und sendet Daten an Anthropic),
- Quellen ohne offizielle Schnittstelle (fddb, Yazio),
- Quellen, für die der Betreiber eigene Zugänge braucht (Google, Microsoft, Polar),
- alle Betreiberschalter für klinische Bereiche.

### 5. Fremde Logos gehen nicht mit

Öffentlich zeigt kindly für jede Quelle ein neutrales Symbol und den Namen. Der Name eines Dienstes darf
genannt werden, um die Anbindung zu beschreiben. Sein Logo ist eine Marke.

### 6. Einführungen ohne neue Abhängigkeit

Die Touren für Nutzer und Verwaltung baut kindly selbst. Fertige Bibliotheken dafür sind teils AGPL oder
kommerziell lizenziert, und der Baustein ist klein.

## Folgen

- Die Merkregel „rein privat“ gilt nicht mehr für das Projekt als Ganzes. Bens eigene Installation bleibt
  privat.
- `deploy/` und `ci/` bleiben Werkzeuge für Bens Umgebung. Öffentlich entsteht ein eigener Installer.
- Vor der Veröffentlichung prüft Ben den Namen „kindly“ auf Marken.

## Nachtrag 2026-12-22: Was beim Bauen dazukam

- **Geschützte Fragebögen:** ASRS-v1.1 Teil A, HIT-6 und MIDAS dürfen nur mit Erlaubnis der Rechteinhaber
  wiedergegeben werden. Ihr Wortlaut liegt jetzt in `questionnaires/licensed.py`, und diese Datei geht nicht
  hinaus. Ohne sie kennt kindly die drei Fragebögen nicht. Ein Schalter allein hätte nicht gereicht: Auch
  abgeschalteter Text wäre veröffentlicht.
- **Nährwertdaten:** Der BLS 4.0 steht laut Herausgeber unter CC BY 4.0, mit Nennung des Max Rubner-Instituts.
  Die Angabe steht in `THIRD-PARTY-NOTICES.md`.
- **fddb** lässt sich jetzt auch im Release abschalten (`KINDLY_SOURCE_FDDB`). Öffentlich ist es ab Werk aus.
- **Kein Einrichtungsassistent im Browser.** Das erste Verwaltungskonto entsteht über einen Link, den der
  Installer zeigt (`invite_user --superuser --link`). Ein offener Assistent gäbe die Verwaltung dem, der die
  Adresse zuerst erreicht.
- **Mail ohne Postfach nur zu Hause:** Dann fängt Mailpit die Mails auf, erreichbar aus dem Heimnetz. Die
  Anleitung nennt das Risiko. Im Internet verlangt der Installer ein Postfach.
- **Keine Beispieldaten in echten Konten.** Erfundene Werte könnten in Analysen geraten.
- **Eine Einführung für beide Oberflächen:** Die Schritte nennt der Server (`modules/tour.py`), ein Skript
  zeigt sie (`static/js/tour.js`). Der Merker `User.toured` ist für vorhandene Konten gesetzt.
- **Beratung des Assistenten ab Werk aus:** Der Teil „Assistent berät“ hat keinen Betreiberschalter und war
  deshalb immer an. Neu ist `KINDLY_MEDICAL_START_OFF`: Teile, die aus bleiben, bis die Verwaltung sie erlaubt.
  Intern leer, öffentlich `assistant_advice`. Die Einordnung von Fragebogen-Ergebnissen bleibt an; sie gibt nur
  die veröffentlichten Stufen wieder.
- **Probe:** Die Installation lief auf einer frischen Lab-VM aus dem öffentlichen Stand durch, samt Sicherung,
  Löschen und Wiederherstellung. Der öffentliche Stand besteht seine eigenen Tests.
- **Vier Einführungen, ein Schluss (v0.72.1):** Person, Fachkonto, Angehörige, Verwaltung. Jede endet mit dem
  Schritt „So findest du die Einführung wieder“. Wer vorzeitig beendet, sieht diesen Schritt, bevor sie sich
  schließt; gemerkt wird das Beenden sofort, damit sie nicht von selbst wiederkommt.
- **Installation durch einen KI-Agenten (v0.72.2):** Zielperson ist jemand ohne Vorkenntnis, der einen
  vServer mietet und einen Agenten einrichten lässt. Deshalb: geprüfte Skripte statt freier Befehle des
  Agenten, eine eigene Anleitung für ihn (`install/AGENT.md`) mit Verboten (nichts löschen, keine Passwörter
  im Gespräch), und drei Geheimnisse, die nur der Mensch im eigenen Terminal eingibt oder liest
  (root-Passwort, Postfach-Passwort, Sicherungspasswort). Aufgegeben: Der Weg ist an Debian und Ubuntu
  gebunden, und der Link für das erste Verwaltungskonto geht durch das Gespräch (er gilt einmal und einen Tag).
- **Keine Beta im öffentlichen Stand (v0.72.2):** `KINDLY_BETA` steht jetzt in `compose.release.yaml`, intern
  an, öffentlich aus: kein „Beta“ am Namen, kein „Fehler melden“, kein Eintrag „Rückmeldungen“ in der
  Verwaltung. Texte, die von der „Beta“ sprachen, sind neutral gefasst.

## Nachtrag 2026-12-22: Was der erste Durchgang übersehen hatte

- **Persönliches ist mehr als Adressen und Schlüssel.** Die Prüfung suchte nach Geheimnissen, Rechnernamen und dem
  vollen Namen. Angaben zu Wohnort, Gesundheit, Familie und Alltag in Beispielen, Tests und Notizen fand sie nicht.
  Sie sind an der Quelle bereinigt; der Export lehnt die bekannten Muster ab. Ein Muster findet nur, was man kennt:
  Neue Notizen beschreiben deshalb die Anforderung, nicht den Anlass aus dem eigenen Leben.
- **Notizen, die nur eine Installation beschreiben,** haben eine eigene Fassung für die Veröffentlichung.
- **In Code-Kommentaren** steht öffentlich das Datum der Anforderung, nicht der Vorname.
- **Texte behaupten nichts über einen Betrieb, den sie nicht kennen.** Wo kindly läuft und wer beteiligt ist, trägt
  der Betreiber ein (`KINDLY_OPERATOR_HOSTING`); fehlt es, steht dort eine markierte Lücke.
- **Aufgegeben:** Messungen aus echten Daten in den Quellen-Notizen sind auf die Aussage gekürzt. Die Zahlen stehen
  nur noch in der internen Historie.
