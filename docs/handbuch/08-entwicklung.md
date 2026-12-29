# 8. Entwicklung

Für Menschen und KI-Assistenten, die am Code arbeiten. Zuerst: [CONTRIBUTING.md](../../CONTRIBUTING.md) und
die `CLAUDE.md` im Wurzelordner.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `src/` | Der Server (Django). Eine App je Fachbereich: `accounts`, `sources`, `health`, `home`, `mind`, `meds`, `sharing`, `assistant` und weitere. |
| `frontend/` | Die Oberfläche für Personen (React, TypeScript). |
| `shared/` | Der Vertrag zwischen beiden: `openapi.json` und `routes.json`, aus dem Code erzeugt und per Test verglichen. |
| `tests/` | Die Tests des Servers (pytest). Die der Oberfläche liegen unter `frontend/tests/`. |
| `docker/` | Die Images: Anwendung, Datenbank, Caddy. |
| `install/` | Installer und Betriebsskripte. |
| `ci/` | Prüfungen im Browser (Barrierefreiheit, Gestaltung), erfundene Personen, Prüfung der Dokumentation, Lizenzliste. |
| `.github/` | Automatische Prüfungen, Bau der Versionen, Vorlagen für Meldungen. |
| `docs/adr/` | Architekturentscheidungen. Der heutige Aufbau: ADR-0162. |

Grundsätze, die Tests durchsetzen:

- **Schichten:** Fach-Apps kennen einander nicht beliebig; welche App welche importieren darf, prüft ein Test
  (ADR-0098).
- **Zwei Datenbanken, kein Fremdschlüssel dazwischen** (ADR-0008).
- **Bausteine haben einen Vertrag** (ADR-0143): Name, Zweck, Daten, Version.
- **Wortwahl:** Namen und Beschreibungen von Bausteinen nennen keine Krankheiten und versprechen keine
  Behandlung; ein Test prüft das gegen eine Wortliste.
- **Jede Seite hat einen Platz im Menü**, jede Adresse gehört einer Kontoart; neue Adressen müssen in den
  Wächter-Tests ausdrücklich eingetragen werden.
- **Kontextdateien:** Jeder Ordner, an dem gearbeitet wird, hat eine kurze `CLAUDE.md`. Erst sie lesen, dann
  den Code.

## Lokal starten

Voraussetzung: Docker mit dem Compose-Plugin.

    docker compose up -d --build        # baut und startet alles
    docker compose logs -f web

kindly läuft dann unter `https://localhost` mit einem selbst ausgestellten Zertifikat. Mails landen im
eingebauten Postfach unter `/mailpit/`. Ein erstes Konto:

    docker compose exec -T web python manage.py invite_user admin@example.org --superuser --link
    docker compose exec -T web python manage.py invite_user person@example.org --link

## Tests

    docker compose run --rm --build -T test                    # alle Tests des Servers, etwa 20 Minuten
    docker compose run --rm --build -T test pytest -q tests/test_tour.py
    cd frontend && npm ci && npm run check                     # Oberfläche: Typen, Stil, Tests

Die Tests arbeiten mit einer eigenen Datenbank und eigenen Schlüsseln.

    python3 ci/checks.py       # Dokumentation: Verweise, Einstellungen; Voreinstellungen einer neuen Installation

## Vom Zweig zur Version

Entwickelt wird auf GitHub (ADR-0194).

1. Ein Zweig je Thema, dann ein Pull Request. Die Prüfungen laufen von selbst.
2. Sind sie grün und hat jemand vom Projekt zugestimmt, kommt der Zweig nach `main`.
3. Eine Version ist ein Tag `vX.Y.Z`. Vorher kommt ein Eintrag in `src/home/news.py` dazu, in Worten für
   Menschen, die kindly benutzen. GitHub prüft noch einmal alles, baut die Images und legt das Release an.
4. **Sicherheitslücken** werden verdeckt behoben (Security → Advisories) und erst mit der Version öffentlich.

## Regeln

- **Nur erfundene Testdaten.** Keine echten Gesundheitsdaten, Passwörter oder Schlüssel in Repository, Tests,
  Issues oder Logs.
- **Stil:** Ruff für Python, Biome für TypeScript; nie von Hand formatieren.
- **Sprache:** Code, Bezeichner und Commit-Nachrichten englisch. Oberflächentexte übersetzbar; die deutsche
  Fassung liegt in `src/locale/de` (du) und `src/locale/de_Formal` (Sie).
- **Abhängigkeiten** nur unter permissiven Lizenzen (MIT, BSD, Apache-2.0, MPL-2.0, PostgreSQL, PSF, LGPL),
  keine unter GPL oder AGPL. Lock-Dateien werden committet.
  [THIRD-PARTY-NOTICES.md](../../THIRD-PARTY-NOTICES.md) listet, was verwendet wird.
- **Zeit:** UTC plus die IANA-Zeitzone zum Messzeitpunkt.
- **Entscheidungen** von Gewicht bekommen eine kurze Notiz unter `docs/adr/` (Vorlage: `0000-vorlage.md`).

## Eine Datenquelle ergänzen

Eine Quelle ist ein Adapter unter `src/sources/`: Er beschreibt, welche Datenarten er liefert, wie man ihn
verbindet und wie er abholt oder eine Datei liest. Die Rohdaten werden unverändert gespeichert und danach in
den Katalog der Messgrößen übersetzt. Nimm eine vorhandene Quelle ähnlicher Art als Muster, zum Beispiel
`src/sources/hevy/`. Notizen zu einzelnen Diensten liegen unter [quellen/](../quellen/).

## Einen Baustein ergänzen

Ein Baustein registriert sich in der App, zu der er gehört, mit seinem Vertrag (Name, Beschreibung, Zweck,
Daten, Menüplatz). Die ADR-Vorlage fragt bei neuen Bausteinen nach Zweckbestimmung, Einordnung als
Medizinprodukt und neuen Empfängern von Daten. Einfache Bausteine lassen sich als Definitionsdatei beschreiben, ohne eigenen Code; ein Beispiel liegt unter
`tests/definitions/tinnitus.json`. Den Vertrag beschreibt [bausteine.md](../bausteine.md).

## Lizenz

kindly steht unter der **GNU Affero General Public License 3.0 oder später**. Wer eine veränderte Fassung
anderen über ein Netz anbietet, muss ihnen den Quelltext dieser Fassung anbieten.
