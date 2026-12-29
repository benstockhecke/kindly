# 5. Betrieb

Für den Menschen, der den Server betreibt, und für den KI-Assistenten, der ihm hilft. Die Einrichtung steht
in der [Installationsanleitung](../install/de.md); die Anweisungen für einen Assistenten in
[`install/AGENT.md`](../../install/AGENT.md).

## Wie kindly läuft

kindly läuft in mehreren Docker-Containern, gestartet mit Docker Compose aus dem Ordner `kindly` im
Benutzerverzeichnis.

| Dienst | Aufgabe |
|---|---|
| `caddy` | Nimmt Verbindungen an (Ports 80 und 443) und holt das Zertifikat. |
| `web` | Die Anwendung. |
| `worker` | Holt Daten bei verbundenen Quellen ab und verarbeitet hochgeladene Dateien. |
| `housekeeping` | Wiederkehrende Aufgaben: aufräumen, Fristen, Erinnerungen. |
| `assistant` | Der Assistent; ohne hinterlegten Schlüssel untätig. |
| `db` | PostgreSQL mit zwei Datenbanken: Konten und Gesundheitsdaten. |
| `migrate`, `secrets-init` | Laufen beim Start kurz: Datenbank auf Stand bringen, Schlüssel anlegen. |
| `mailpit` | Nur bei „Postfach in kindly“ (zu Hause): fängt Mails auf. |

Die Dienste starten nach einem Neustart des Servers von selbst.

Im Ordner `kindly` liegen:

| Datei oder Ordner | Inhalt |
|---|---|
| `.env` | Die Einstellungen dieser Installation. Keine Passwörter. |
| `backup-password` | Das Sicherungspasswort. **Getrennt vom Server aufbewahren.** |
| `backups/` | Die verschlüsselten Sicherungen, eine je Ordner. |
| `install/` | Die Skripte unten. |
| `compose.yaml`, `compose.release.yaml` | Die Beschreibung der Dienste. Nicht von Hand ändern; eine Aktualisierung ersetzt sie. |

Die Daten selbst (Datenbank, Schlüssel) liegen in Docker-Volumes, nicht in diesem Ordner.

## Die Skripte

| Befehl | Wozu |
|---|---|
| `install/check.sh` | Prüft Dienste, Domain, Zertifikat, Mail, Sicherung. Eine Zeile je Prüfung: `OK`, `NOTE` oder `FAIL`. |
| `install/backup.sh` | Sicherung jetzt. Sonst jede Nacht um 3:15 Uhr. |
| `install/update.sh` | Sichert, lädt die neue Version, prüft; zeigt bei einem Fehler den Rückweg. |
| `install/restore.sh backups/<Zeitpunkt>` | Spielt eine Sicherung ein. Weigert sich, wenn schon Daten da sind. |
| `install/mail.sh [--test <Adresse>]` | Setzt das Passwort des Postfachs (verdeckt eingegeben) und schickt auf Wunsch eine Testmail. |
| `install/admin-link.sh <Adresse>` | Neuer Link für das erste Verwaltungskonto, solange es noch kein Passwort hat. |
| `install/prepare-server.sh` | Bereitet einen frischen Debian- oder Ubuntu-Server vor (als root). |

## Sichern und Wiederherstellen

- Eine Sicherung enthält **beide Datenbanken und die Schlüssel**, die kindly für sich erzeugt hat. Ohne diese
  Schlüssel ließen sich verschlüsselte Notizen und gespeicherte Zugänge zu Quellen nicht mehr lesen.
- Alles wird auf dem Weg aus den Containern mit dem **Sicherungspasswort** verschlüsselt (GnuPG, AES-256).
  Nichts liegt unverschlüsselt auf der Platte.
- Die letzten sieben Sicherungen bleiben (`KINDLY_BACKUP_KEEP_COUNT`).
- Die Verwaltung warnt, wenn länger als 26 Stunden keine Sicherung lief (`KINDLY_BACKUP_MAX_HOURS`).
- **Kopiere `backups/` regelmäßig auf ein anderes Gerät.** Eine Sicherung auf demselben Server geht mit ihm
  verloren.
- **Probiere das Zurückspielen einmal aus**, bevor du es brauchst: auf einem zweiten Gerät oder Server den
  Ordner `kindly` mit `backups/`, `.env` und `backup-password` ablegen, dann `install/restore.sh`.

## Aktualisieren

kindly sucht nicht selbst nach Updates, weil es von sich aus nichts nach außen sendet. `install/update.sh`
sichert zuerst, lädt die neue Version, bringt die Datenbank auf Stand und prüft, ob kindly antwortet. Schlägt
das fehl, zeigt es die Befehle, mit denen du zur vorherigen Version zurückkehrst.

Die Sicherheitsupdates des Betriebssystems installieren sich nach `prepare-server.sh` von selbst. Ein
Neustart des Servers nach einem Kernel-Update schadet nicht.

## Einstellungen in `.env`

Nach einer Änderung: `cd ~/kindly && docker compose up -d`. Die vollständige Liste steht in der
[Referenz](referenz.md#einstellungen); die wichtigsten:

| Einstellung | Bedeutung |
|---|---|
| `KINDLY_HOSTS` | Die Adresse, unter der kindly erreichbar ist (Domain oder Adresse im Heimnetz). |
| `KINDLY_TLS` | `acme`: Zertifikat von Let's Encrypt (eigene Domain). `internal`: kindly stellt es sich selbst aus (zu Hause). |
| `KINDLY_MAIL`, `KINDLY_EMAIL_HOST`, `_PORT`, `_SECURITY`, `_USER`, `KINDLY_FROM_EMAIL` | Der Mailversand. Das Passwort steht nicht hier; es wird mit `install/mail.sh` gesetzt. |
| `KINDLY_OPERATOR_NAME`, `_ADDRESS`, `_EMAIL`, `_PHONE`, `_HOSTING` | Wer kindly betreibt und wo es läuft. Erscheint in Datenschutzerklärung und Impressum; leer zeigt kindly dort eine markierte Lücke. |
| `KINDLY_BRAND_NAME` | Der Name, unter dem die Installation auftritt. |
| `KINDLY_WEBAUTHN` | Passkeys. Nur mit eigener Domain. |
| `KINDLY_VERSION` | Die laufende Version. Setzt `update.sh`. |

Die Schalter der medizinnahen Funktionen stehen in [Kapitel 7](07-medizinische-funktionen.md).

## Quellen, die einen Zugang des Betreibers brauchen

Einige Dienste verlangen, dass der **Betreiber** sich bei ihnen als Entwickler anmeldet und eine Kennung
erhält. Ohne sie bleibt die Quelle unsichtbar.

| Quelle | Einstellung |
|---|---|
| Polar | `KINDLY_POLAR_CLIENT_ID` |
| Google Kalender (schreiben) | `KINDLY_GOOGLE_CLIENT_ID` |
| Outlook Kalender (Microsoft-Konto) | `KINDLY_MICROSOFT_CLIENT_ID`, `KINDLY_MICROSOFT_TENANT` |
| YAZIO | `KINDLY_YAZIO_CLIENT_ID`, `KINDLY_YAZIO_CLIENT_SECRET` |
| fddb | `KINDLY_SOURCE_FDDB=true` |

**fddb und YAZIO** lesen mit der Anmeldung der Person Daten, für die der Anbieter keinen offiziellen Weg
anbietet. Prüfe die Nutzungsbedingungen des Anbieters, bevor du sie einschaltest. Solche Zugänge können
jederzeit aufhören zu funktionieren.

## Was kindly nach außen sendet

Nichts an seine Macher: keine Nutzungszahlen, keine Fehlerberichte, keine Suche nach Updates. Nach außen
gehen nur Mails über das angegebene Postfach, Abrufe bei Diensten, die jemand selbst verbunden hat, der
gewählte Ort an den Wetterdienst (wenn eingeschaltet), die Prüfung neuer Passwörter gegen bekannte Lecks
(nur die ersten fünf Zeichen eines Fingerabdrucks), der Assistent (wenn eingeschaltet) und der Abruf des
Zertifikats. Einzelheiten: [Installationsanleitung](../install/de.md#was-kindly-nach-außen-sendet).

## Wenn etwas nicht läuft

    cd ~/kindly
    install/check.sh
    docker compose ps
    docker compose logs --tail 80 web      # oder: worker, caddy, db

Die Logs enthalten keine Gesundheitsdaten und keine Schlüssel; Links, die selbst ein Schlüssel sind (Einladung, neues Passwort), sind darin durch `***` ersetzt. Lösche nie Volumes (`docker compose down -v`,
`docker volume rm`): Dort liegen die Daten.
