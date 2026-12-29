# ADR-0002: Eigenes Entwicklungssystem kindly-dev

- Status: Angenommen
- Datum: 2026-11-30

> **Fassung für die Veröffentlichung.** Das Original beschreibt den Aufbau einer einzelnen Installation (Rechner, Netz, Anbieter). Hier steht, was davon für das Projekt gilt.

## Kontext

Der Rechner, auf dem der KI-Assistent arbeitet, soll die Anwendung nicht selbst betreiben.

## Entscheidung

- Code und Git liegen auf dem Entwicklungsrechner. Die Anwendung läuft auf einem zweiten System, `kindly-dev`.
- Gesteuert wird es über einen Docker-Kontext; Codeänderungen überträgt `docker compose watch`.
- `kindly-dev` ist jederzeit neu aufsetzbar: keine Git-Schlüssel, keine Arbeitskopie.

## Alternativen

- **Alles auf einem Rechner:** einfacher, aber Werkzeug und Anwendung wären nicht getrennt.
- **Arbeitskopie auf dem zweiten System:** bräuchte dort Git-Schlüssel.

## Konsequenzen

- Wer mitentwickelt, braucht das nicht: `docker compose up -d --build` läuft auch auf einem einzigen Rechner (siehe Handbuch, Entwicklung).
