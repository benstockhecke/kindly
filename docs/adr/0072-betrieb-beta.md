# ADR-0072: Betrieb mit Staging und einer ersten Produktion für die Beta

- Status: Angenommen
- Datum: 2026-12-06

> **Fassung für die Veröffentlichung.** Das Original beschreibt den Aufbau einer einzelnen Installation (Rechner, Netz, Anbieter). Hier steht, was davon für das Projekt gilt.

## Kontext

Ab dem ersten Nutzer verarbeitet kindly echte Gesundheitsdaten (DSGVO Art. 9). Das braucht ein eigenes System und einen festen Weg dorthin.

## Entscheidung

### Drei Stufen, ein Image

- **Entwicklung**, **Staging** (nur synthetische Daten) und **Produktion** sind getrennte Systeme.
- Staging läuft mit genau den Images, die später in die Produktion gehen.
- Beta-Nutzer sind eingeladene Konten in der Produktion, keine eigene Umgebung.

### Release-Ablauf

- **Ein Release ist ein Git-Tag.** Daraus werden einmal drei Images gebaut: web ohne Entwicklungspakete, db, caddy. Nie aus dem Arbeitsstand.
- **`compose.release.yaml`** liegt über `compose.yaml`: Images nach Version statt Build, kein Neuladen des Codes, keine Demo-Quelle, Mailpit nur per Profil, eigene Caddy-Konfiguration.
- **Reihenfolge beim Ausrollen:** Images prüfen, verschlüsselt sichern, starten (Migrationen zuerst), Anmeldeseite prüfen.

### Zugang von außen

- TLS endet in Caddy auf dem System selbst. Steht ein Relay davor, leitet es die verschlüsselte Verbindung nur weiter; die Besucheradresse kommt per PROXY protocol und nur von der Adresse in `KINDLY_PROXY_FROM`.

### Geändert im Code

- **Mailserver mit Anmeldung:** `EMAIL_SECURITY` (`starttls`/`tls`), `EMAIL_USER`, Passwort aus einer Secret-Datei.
- **Ratenbegrenzung nach dem Besucher:** `ALLAUTH_TRUSTED_PROXY_COUNT = 1`. Vorher zählten Fehlversuche nach der Adresse von Caddy; ein paar falsche Anmeldungen einer Person hätten alle ausgesperrt.
- **Eigenes Docker-Netz `mail`:** `web` und `housekeeping` hängen sonst nur an internen Netzen und könnten keine Mails verschicken. Wer es enger will, erlaubt aus diesem Netz auf dem Host nur den Port des Mailservers.

### Backups

- Gesichert werden beide Datenbanken und die Schlüssel, verschlüsselt schon im Datenstrom. Ohne die Schlüssel wären verschlüsselte Notizen und Zugangsdaten wertlos.
- Wiederhergestellt wird nur in eine leere Installation.

## Alternativen

- **Ein Tunnel-Dienst, der TLS beendet:** bequem, aber der Anbieter sähe Gesundheitsdaten und Passwörter im Klartext. Verworfen.
- **Relay, das entschlüsselt:** einfacher, aber der am stärksten exponierte Rechner sähe Klartext. Verworfen.
- **Images in der Produktion selbst bauen:** dann liefe dort nicht genau das, was geprüft wurde.

## Konsequenzen

- Wer kindly aus dem veröffentlichten Stand installiert, benutzt die Skripte in `install/`. Sie folgen demselben Ablauf.
