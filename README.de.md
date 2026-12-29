# kindly

**Deine Gesundheits- und Fitnessdaten an einem Ort, der dir gehört.** kindly ist eine Web-Anwendung, die du
selbst betreibst, zu Hause oder auf einem eigenen Server. Sie führt zusammen, was deine Geräte und Apps messen
und was du selbst einträgst, und zeigt es in einfacher Sprache. Freundlich zu sich selbst.

*English: [README.md](README.md)*

![Die Startseite einer erfundenen Person: Schlaf, Ruhepuls, Herzfrequenzvariabilität und Schritte mit ihrem üblichen Bereich](docs/img/readme/start.png)

> kindly ist **kein Medizinprodukt**. Es stellt keine Diagnosen, behandelt nicht und ersetzt keine Ärztin und
> keinen Arzt. Wofür es gedacht ist und wofür nicht: [docs/zweckbestimmung.md](docs/zweckbestimmung.md).

## Was es kann

- **Sammeln:** Schlaf, Bewegung, Training, Gewicht, Blutdruck, Glukose, Ernährung, CPAP-Therapie und mehr, aus
  verbundenen Quellen (unter anderem Garmin, Polar, Hevy, Apple-Health-Export, ResMed-SD-Karte, Kalender) und
  aus dem, was du von Hand einträgst.
- **Tagebuch:** Stimmung, Energie, Anspannung, Schmerz und Notizen, mit Reglern, die zu jedem Schritt ein
  Beispiel zeigen.
- **Einordnen:** eine Startseite, die du selbst anordnest, Verläufe und Zusammenhänge zwischen deinen Werten.
  Immer mit dem Hinweis, was die Zahlen sagen können und was nicht.
- **Gezielt teilen:** Gib Partnerin, Trainer oder Therapeutin Zugriff auf genau die Bereiche, die du wählst.
- **Assistent (optional):** beantwortet Fragen zu deinen eigenen Daten. Er ist aus, bis du ihn einschaltest. Er
  braucht einen eigenen Schlüssel bei Anthropic, kostet je Nutzung Geld und sendet die Daten, mit denen er
  arbeitet, an Anthropic.
- **Privat gebaut:** keine Telemetrie, kein Tracking, nichts geht an die Macher. Deine Daten bleiben auf deinem
  Gerät. kindly spricht nur dann mit einem anderen Dienst, wenn du selbst einen verbindest. Die eine Ausnahme
  beschreibt die Installationsanleitung: Neue Passwörter werden gegen bekannte, gestohlene Passwörter geprüft,
  ohne dass das Passwort oder sein ganzer Fingerabdruck das Gerät verlässt.

## Ein Blick hinein

Alle Personen und Werte auf diesen Bildern sind erfunden.

### Für dich: mehrere Quellen, ein Bild

Eine Uhr, eine Trainings-App und dein eigenes Tagebuch, gemeinsam ausgewertet. kindly sucht jeden Tag nach Werten, die sich zusammen bewegen, sagt, wie sicher das ist, und was es nicht heißt: Ein Zusammenhang ist keine Ursache.

![Entdeckte Zusammenhänge zwischen Einschlafzeit, Schlaf, Ruhepuls und Stimmung, jeweils mit kleinem Diagramm](docs/img/readme/zusammenhaenge.png)

<table>
  <tr>
    <td width="50%"><img src="docs/img/readme/schlaf-stimmung.png" alt="Stimmung und Schlafdauer als Punktwolke"></td>
    <td width="50%"><img src="docs/img/readme/trainings.png" alt="Trainings aus zwei Quellen mit der Trainingsbelastung"></td>
  </tr>
  <tr>
    <td>Selbst erkunden: die Stimmung aus dem Tagebuch gegen den Schlaf aus der Uhr</td>
    <td>Training: Kraft aus der App, Läufe aus der Uhr, eine Belastung</td>
  </tr>
</table>

### Auf dem Handy

<table>
  <tr>
    <td width="33%"><img src="docs/img/readme/handy-home.png" alt="Startseite auf dem Handy"></td>
    <td width="33%"><img src="docs/img/readme/handy-tagebuch.png" alt="Tagebuch mit Reglern auf dem Handy"></td>
    <td width="33%"><img src="docs/img/readme/handy-enter.png" alt="Seite zum Eintragen auf dem Handy"></td>
  </tr>
  <tr>
    <td>Wie es heute steht</td>
    <td>Das Tagebuch: Jeder Schritt eines Reglers hat ein Beispiel</td>
    <td>Alles zum Eintragen an einem Ort</td>
  </tr>
</table>

### Für Menschen, die dich begleiten

Eine Trainerin, ein Therapeut oder jemand aus der Familie bekommt ein eigenes Konto und sieht nur die Bereiche, die du teilst. Du kannst das jederzeit beenden.

![Die Sicht eines Trainers auf eine Person, die Training, Bewegung und Schlaf teilt](docs/img/readme/fachkonto.png)

### Für den, der es betreibt

Die Verwaltung kümmert sich um Konten, Bausteine und Betrieb. Gesundheitsdaten sieht sie nicht.

<table>
  <tr>
    <td width="50%"><img src="docs/img/readme/verwaltung.png" alt="Übersicht der Verwaltung: Nichts braucht Aufmerksamkeit"></td>
    <td width="50%"><img src="docs/img/readme/medizinische-funktionen.png" alt="Die Liste der medizinischen Funktionen, alle ausgeschaltet"></td>
  </tr>
  <tr>
    <td>Was zu tun ist und wie es dem System geht</td>
    <td>Medizinnahe Funktionen sind eigene Teile und aus, bis du anders entscheidest</td>
  </tr>
</table>

## Dokumentation

- **[Über kindly](docs/ueber-kindly.md):** wie das Projekt entstanden ist, für wen es gedacht ist, warum
  manches nach einem größeren Dienst aussieht, und **in welchem Rahmen du es nutzen kannst, ohne unter das
  Medizinprodukterecht zu fallen**.
- **[Handbuch](docs/handbuch/README.md):** Bedienung, Begleiten, Verwaltung, Betrieb, Sicherheit und
  Datenschutz, medizinische Funktionen, Entwicklung, Referenz.
- **[Installationsanleitung](docs/install/de.md).**

## Installieren

**Du musst dafür nichts von Technik verstehen.** Die **[Installationsanleitung](docs/install/de.md)** führt
dich Schritt für Schritt: Du mietest einen kleinen Server, und ein KI-Assistent richtet kindly darauf ein. Du
tust nur, was niemand für dich tun darf: bezahlen, Passwörter eingeben, dein Konto anlegen. Für den
Assistenten liegt eine eigene Anleitung bei ([install/AGENT.md](install/AGENT.md)).

Wer sich mit Linux und Docker auskennt, braucht zwei Zeilen:

    curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/install.sh
    bash install.sh

Das geht auf einem gemieteten Server ebenso wie zu Hause auf einem Mini-PC, einem NAS oder einem Raspberry Pi
mit 4 GB.

Aktualisieren ist ein Befehl (`install/update.sh`); er sichert vorher.

## Wenn du kindly für andere betreibst

Im eigenen Haushalt brauchst du nichts weiter. Sobald du kindly für Menschen außerhalb betreibst, bist du nach
dem Datenschutzrecht (DSGVO) für ihre Daten verantwortlich. Gesundheitsdaten sind dort besonders geschützt.
Lies vorher den Abschnitt „kindly für andere betreiben“ in der Installationsanleitung.

## Hilfe, Fehler, Wünsche

- Fragen und Wünsche: die Issues dieses Repositorys. **Poste nie echte Gesundheitsdaten, Namen oder Passwörter.**
- Sicherheitslücken: vertraulich, siehe [SECURITY.md](SECURITY.md).
- kindly machen Freiwillige. Hilfe kommt, wie die Zeit es erlaubt, und sie ist nie medizinische Beratung.

## Mitmachen und Lizenz

Wie du helfen kannst: [CONTRIBUTING.md](CONTRIBUTING.md). kindly ist freie Software unter der
[GNU Affero General Public License, Version 3 oder später](LICENSE): Du darfst es nutzen, untersuchen, ändern
und weitergeben. Bietest du ein verändertes kindly anderen über ein Netz an, musst du ihnen auch deine
Änderungen anbieten. Werke anderer, die kindly enthält: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
