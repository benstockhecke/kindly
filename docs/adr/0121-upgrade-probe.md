# ADR-0121: Upgrade-Probe vor jedem Produktions-Release

- Status: Angenommen
- Datum: 2026-12-08

## Kontext

Ben will sicher sein, dass ein Update in der Produktion keine Daten zerstört. Vor v0.9.3 habe ich das einmal von Hand geprüft: alte Version mit simulierten Daten, neue Version darüber, vorher und nachher verglichen. Das hing davon ab, dass ich jedes Mal gleich gründlich vorgehe. Seitdem sind weitere Migrationen dazugekommen, zuletzt `health_chart_axes` (ADR-0120).

## Entscheidung

- `deploy/rehearse.sh <neu> [<alt>]` macht die Probe als festes Skript. Ohne `<alt>` nimmt es die Version, die die Produktion meldet. Die Probe ist Pflicht vor `release.sh --production` (docs/betrieb.md).
- **Ort:** Die Probe läuft auf der Staging-VM in einem eigenen Compose-Projekt `kindly-rehearsal` mit eigenen Volumes und Netzen. Der Mail-Bridge-Name wird dort zurückgesetzt, weil er in der Produktion fest vergeben ist. Gestartet wird mit den Compose-Dateien und Images der jeweiligen Version aus dem Git-Tag, also so, wie diese Version läuft.
- **Daten:** Nur synthetische Personen und Werte (`deploy/rehearsal/`). Sie werden so geschrieben, wie die alte Version schreibt, also versiegelt, wo sie versiegelt. Die Garmin-Kontonummer wird im Worker mit dessen Schlüssel gehasht.
- **Vergleich:**
  - Inhaltlich: ein Fingerabdruck dessen, was jede Person auf den Seiten sieht, entschlüsselt.
  - Technisch: die Zeilen je Tabelle in beiden Datenbanken.
  - Dazu: fehlgeschlagene Hintergrundaufträge und Klartext von versiegelten Inhalten im Datenbank-Dump.
- **Ergebnis:** „NOTHING LOST“ und Exit-Code 0, sonst die Liste der Probleme. Neue Tabellen und Abschnitte sind Hinweise.

## Alternativen

- **Probe auf einer Kopie der Produktionsdaten:** Das wäre die realistischste Probe, aber Claude darf keine Produktionsdaten sehen. Das bleibt Aufgabe des Betreibers.
- **Probe auf Staging selbst:** Das würde die Staging-Daten verändern und könnte vorhandene Probleme verdecken.
- **Nur die Migrationstests in pytest:** Sie prüfen einen Schritt, nicht den Weg von der laufenden Version zur neuen mit echten Images.

## Konsequenzen

- Ein Lauf dauert etwa 2 Minuten und belastet kurz die Staging-VM.
- Die Probe deckt nur ab, was die synthetischen Daten enthalten. Neue Datenarten müssen in `seed_web.py` und `fingerprint.py` ergänzt werden.
- Die Backups vor jedem Produktions-Update (deploy.sh, auto-deploy.sh) bleiben das Netz für den Ernstfall.
