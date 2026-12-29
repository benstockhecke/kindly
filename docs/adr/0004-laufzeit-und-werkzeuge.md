# ADR-0004: Laufzeitumgebung, Abhängigkeiten und Geheimnisse

- Status: Angenommen (2026-11-30, von Claude entschieden, an Ben delegiert)
- Datum: 2026-11-30

## Kontext

Für das Grundgerüst mussten mehrere kleinere Entscheidungen getroffen werden:
- Paketverwaltung und Lock-Dateien
- Aufbau der Container
- Ablage der Geheimnisse
- Datenbankrollen
- HTTPS im LAN

Alle folgen den Anforderungen: Lock-Dateien, Secret-Dateien, getrennte Rechte, die Datenbank von außen nicht erreichbar.

## Entscheidungen

| Thema | Entscheidung | Alternative | Warum |
|---|---|---|---|
| Paket- und Lock-Werkzeug | **uv** (MIT/Apache-2.0); `pyproject.toml` + `uv.lock`, `uv sync --frozen` im Image | pip-tools, Poetry | Schnell, eine Lock-Datei für alle Plattformen, Abhängigkeitsgruppen (dev) eingebaut. Auf dem Entwicklungsrechner läuft uv in einem venv unter `~/.local` (ohne root). |
| Python | 3.13 (Image `python:3.13.18-slim-trixie`) | 3.14 | Ausgereift, von allen Paketen unterstützt; gleiche Debian-Basis wie die VMs. |
| Datenbank | PostgreSQL 18.7 | 17 | Aktuelle Hauptversion. |
| Anwendungsserver | gunicorn (MIT), 3 Worker, in der Entwicklung mit `--reload` | uvicorn/ASGI | Die Anwendung ist synchron. ASGI bringt erst bei WebSockets o. ä. etwas. |
| Statische Dateien | Caddy liefert sie aus einem gemeinsamen Volume aus | whitenoise | Keine zusätzliche Abhängigkeit. |
| HTTPS im LAN | Caddy mit eigener lokaler CA (`tls internal`) | selbst signiertes Zertifikat, öffentliche CA | Ohne Internet-Erreichbarkeit gibt es kein Let's-Encrypt-Zertifikat. Die Caddy-Root einmal pro Gerät als vertrauenswürdig eintragen. |
| Geheimnisse | Einmal-Container `secrets-init` erzeugt Zufallswerte im Docker-Volume `secrets`. Jeder Dienst bindet **nur sein eigenes Unterverzeichnis** ein (`db/`, `web/`), nur lesbar, Dateirechte 0400. | `.env`-Datei, Docker-Swarm-Secrets | Die Geheimnisse verlassen den Server nie: kein Repo, kein Entwicklungsrechner, nichts davon geht an Anthropic. Lässt sich später durch echte Secret-Dateien in Produktion ersetzen (`*_FILE`-Konvention). |
| Datenbankrolle (ersetzt durch ADR-0006) | Die Anwendung nutzt `kindly_app` (Eigentümer der DB, **kein Superuser**). Der Superuser `postgres` wird nur beim Einrichten gebraucht. | Superuser für alles | Ein Superuser umgeht Row-Level Security. `CREATEDB` hat `kindly_app` nur, damit die Tests eine Testdatenbank anlegen können. |
| Netze | `backend` ist **intern** (DB ohne jede Route nach außen). Nur Caddy veröffentlicht Ports (80/443). | – | Abnahmekriterium „Datenbank von außen nicht erreichbar“. Von einem anderen Rechner aus geprüft: Port 5432 ist zu. |
| Konfigurationsdateien | Caddyfile und DB-Init-Skript sind ins Image gebaut | Bind-Mounts | Bei einem entfernten Docker-Kontext würden Bind-Mounts auf Pfade des entfernten Rechners zeigen. |
| Mail | Djangos `MAILERS`-Einstellung (neu in 6.1) → Mailpit | `EMAIL_HOST` | `EMAIL_HOST` ist ab Django 6.1 veraltet. |
| Cache | Datenbank-Cache | Speicher pro Prozess, Redis | allauth speichert dort Rate-Limit-Zähler und benutzte TOTP-Codes. Diese Werte müssen alle Worker teilen. Ein Datenbank-Cache braucht keinen zusätzlichen Dienst. |

## Konsequenzen

- **Schlüsselwechsel:** Wer das Volume `secrets` löscht, verliert die Schlüssel und kann gespeicherte TOTP-Geheimnisse nicht mehr entschlüsseln. In der Entwicklung ist das egal (alles synthetisch). In der Produktion gehören die Schlüssel ins Backup.
- **Datenbankrollen:** Die eine Rolle `kindly_app` ist durch drei Rollen ersetzt (`kindly_owner`, `kindly_web`, `kindly_worker`), siehe [ADR-0006](0006-datentrennung-und-tokenschutz.md).
- **Vor der Produktion:**
  - HSTS einschalten (`DJANGO_HSTS_SECONDS`).
  - `CREATEDB` entziehen.
  - Ein Image ohne Entwicklungsabhängigkeiten bauen (`INSTALL_DEV=false`).
