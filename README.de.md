# kindly

**Deine Gesundheits- und Fitnessdaten an einem Ort, der dir gehört.** kindly ist eine Web-Anwendung, die du
selbst betreibst, zu Hause oder auf einem eigenen Server. Sie führt zusammen, was deine Geräte und Apps messen
und was du selbst einträgst, und zeigt es in einfacher Sprache. Freundlich zu sich selbst.

*English: [README.md](README.md)*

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
