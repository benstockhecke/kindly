# ADR-0006: Datentrennung (DB-Rollen, Row-Level Security) und Schutz der Quellenschlüssel

- Status: Angenommen (2026-11-30, von Claude entschieden, an Ben delegiert; Einspruch jederzeit möglich) Teilweise ersetzt durch [ADR-0008](0008-pseudonymisierung.md): RLS über `subject_id` statt `user_id`, zwei Datenbanken, Worker ohne Zugang zur Konten-Datenbank.
- Datum: 2026-11-30

## Kontext

Abnahmekriterien:
1. Zwei Nutzer sehen gegenseitig nichts. Eine Abfrage ohne Benutzerkontext liefert keine Zeilen.
3. Kein Schlüssel im Klartext.
4. Der Webprozess kann gespeicherte Schlüssel nicht entschlüsseln.
8. Nach einer Kontolöschung ist alles weg.

Bisher nutzt die Anwendung eine einzige Rolle `kindly_app`, die auch Eigentümerin aller Tabellen ist ([ADR-0004](0004-laufzeit-und-werkzeuge.md)). Eigentümer umgehen RLS.

## Entscheidungen

### 1. Drei Datenbankrollen

| Rolle | Wer | Rechte |
|---|---|---|
| `kindly_owner` | Einmal-Container `migrate`, Tests | Eigentümer von Datenbank und Tabellen, führt Migrationen aus. `CREATEDB` nur in der Entwicklung (Testdatenbank). |
| `kindly_web` | Webprozess | Lesen und Schreiben auf Djangos Tabellen (Konten, Sitzungen, Cache, allauth) und auf den Quelltabellen, **aber kein `SELECT` auf `source_credential.ciphertext`** (nur Spaltenrechte für `id`, `connection_id`, `key_id`, `created_at`). |
| `kindly_worker` | Import-Worker | Nur die Quelltabellen: `source_connection` (Status ändern), `source_credential`, `sync_state`, `import_run`, `raw_record`. **Kein Zugriff** auf Konten, Passwörter, Sitzungen, MFA. |

- **Wo die Rechte stehen:** in einer SQL-Datei im Repository (`src/core/grants.sql`). Sie wird nach jedem `migrate` automatisch eingespielt (Signal `post_migrate`) und ist idempotent. So gelten die Rechte auch für die Testdatenbank, die jedes Mal neu entsteht. PostgreSQL-Standardrechte (`ALTER DEFAULT PRIVILEGES`) gelten nur pro Datenbank und würden dort fehlen. Die RLS-Richtlinien selbst stehen in den Migrationen der jeweiligen Tabellen.
- **Wo die Rollen entstehen:** Das DB-Init-Skript legt sie mit ihren Passwörtern an.
- **Migrationen** laufen nicht mehr beim Start des Webprozesses, sondern im eigenen Container `migrate`. Der Webprozess bekommt das Passwort des Eigentümers nicht.

### 2. Row-Level Security mit Benutzerkontext

Auf allen Tabellen mit Nutzerdaten gilt `ENABLE` **und `FORCE` ROW LEVEL SECURITY**. Mit `FORCE` gilt RLS auch für den Eigentümer, also auch in den Tests.

```sql
USING (user_id = NULLIF(current_setting('kindly.user_id', true), '')::bigint)
```

- **Ohne gesetzten Kontext:** Das Ergebnis ist `NULL`, also keine Zeilen. Das erfüllt Abnahmekriterium 1 auch dann, wenn der Code einen Filter vergisst.
- **Web:** Eine Middleware setzt nach der Authentifizierung `kindly.user_id` auf den angemeldeten Nutzer und am Ende der Anfrage wieder zurück. Das geschieht auch bei Fehlern. Für Anonyme bleibt es leer. Admins sehen im Django-Admin nur ihre **eigenen** Gesundheitsdaten.
- **Worker:** Er setzt den Kontext pro Auftrag, in derselben Transaktion (`set_config(…, true)`).
- **Ausnahme für den Zeitplan:** Damit der Worker fällige Aufträge aller Nutzer findet, gibt es auf `sync_state` eine zusätzliche Leserichtlinie nur für `kindly_worker`. `sync_state` enthält keine Gesundheitsdaten, nur Zeitplan und Fortschritt. Alles andere liest auch der Worker nur im Kontext des jeweiligen Nutzers.
- **Kontolöschung:** Die Fremdschlüssel löschen **in der Datenbank** kaskadierend mit (`DB_CASCADE`, neu in Django 6.1). PostgreSQL führt diese Kaskaden unabhängig von RLS aus. Damit verschwinden beim Löschen eines Kontos wirklich alle Zeilen, auch wenn ein Admin löscht, der die Daten selbst nicht sehen darf (Abnahmekriterium 8).

**Alternativen:**
- Nur Filter im Code (`.filter(user=request.user)`). Ein vergessener Filter wäre dann ein Datenleck, und genau das soll RLS abfangen.
- Ein Schema oder eine Datenbank pro Nutzer. Für wenige Nutzer übertrieben, Migrationen würden aufwendig.

**Was wir aufgeben:** Jeder Datenbankzugriff auf Nutzerdaten braucht den Kontext, auch in Management-Befehlen und im Admin-Bereich. Das ist gewollt, macht aber Hilfsskripte etwas umständlicher.

### 3. Quellenschlüssel: HPKE mit dem öffentlichen Schlüssel des Workers

- **Schlüsselpaar:** `secrets-init` erzeugt ein X25519-Schlüsselpaar.
  - Der **private** Schlüssel liegt nur im Secrets-Verzeichnis des Workers (`worker/`).
  - Der **öffentliche** Schlüssel liegt beim Webprozess.
- **Verschlüsseln:** Gibt ein Nutzer einen Schlüssel ein, verschlüsselt der Webprozess ihn sofort mit **HPKE** (RFC 9180, Suite X25519 / HKDF-SHA256 / ChaCha20-Poly1305). HPKE gehört zu `cryptography` ≥ 46, ist schon installiert und braucht **keine neue Abhängigkeit**. Danach verwirft der Webprozess den Klartext.
- **Bindung an die Zeile:** Als HPKE-`info` gehen `kindly/source-credential/v1`, Nutzer-ID, Verbindungs-ID und Schlüssel-ID ein. Ein Geheimtext lässt sich so nicht unbemerkt in eine andere Zeile oder zu einem anderen Nutzer kopieren.
- **Prüfen beim Verbinden:** Der Webprozess prüft den Schlüssel nicht selbst an der Quelle. Er legt einen Auftrag „verify“ an, und der Worker führt ihn aus. So hat der Webprozess nie ausgehenden Kontakt mit der Quelle und den Klartext nur während der Anfrage im Speicher.
- **Neue Tokens vom Worker:** Bekommt der Worker neue Tokens (OAuth-Refresh), verschlüsselt er sie ebenfalls mit dem öffentlichen Schlüssel.
- **Schlüsselwechsel:** Jeder Geheimtext trägt eine `key_id`. Der Worker kann mehrere private Schlüssel kennen.

**Alternativen:**
- Fernet mit einem gemeinsamen Schlüssel. Dann könnte der Webprozess entschlüsseln, das verletzt Kriterium 4.
- `pgcrypto` in der Datenbank. Dann liegt der Schlüssel in SQL-Anfragen und eventuell in Logs.
- Ein externer Secret-Store (Vault, OpenBao). Ein weiterer Dienst für ein Problem, das HPKE mit zwei Dateien löst.
- PyNaCl Sealed Box. Gleichwertig, aber eine neue Abhängigkeit.

**Zweite Schutzschicht:** Selbst wenn jemand den Webprozess übernimmt, kann `kindly_web` die Geheimtexte nicht einmal **lesen** (Spaltenrechte). Gelesen werden sie nur vom Worker.

### 4. Netze: nur der Worker kommt ins Internet

| Netz | Wer | Ausgang ins Internet |
|---|---|---|
| `backend` | Datenbank, migrate, web, worker | nein (intern) |
| `frontend` | Caddy, web, Mailpit | nein (intern) |
| `edge` | nur Caddy (Ports 80/443) | ja |
| `egress` | nur Worker | ja, für die Quellen-APIs |

Der Webprozess kann die Quellen also nicht einmal erreichen. Das passt dazu, dass er die Schlüssel nicht lesen kann. Ein echter SMTP-Server für Mails braucht später einen eigenen, eng gefassten Weg nach außen.

## Konsequenzen

- **Neue Secrets:**
  - DB-Passwörter für `kindly_owner`, `kindly_web` und `kindly_worker`.
  - Das HPKE-Schlüsselpaar.
- **Neue Container:** `migrate` (einmalig) und `worker`.
- **Bestehende Entwicklungsdatenbank:** Sie wird neu aufgesetzt, weil sich Rollen und Eigentümer ändern. Darin liegen nur synthetische Daten.
- **Verlust des privaten Worker-Schlüssels:** Alle Verbindungen müssen neu eingerichtet werden. Rohdaten gehen nicht verloren. In der Produktion gehört der Schlüssel ins Backup, getrennt von der Datenbank.
- **Tests** prüfen jedes Kriterium direkt:
  - zwei Nutzer, Abfrage ohne Kontext
  - `kindly_web` kann `ciphertext` nicht lesen
  - der Webprozess besitzt keinen privaten Schlüssel
  - nach der Kontolöschung keine Zeilen mehr

## Nachtrag 2026-12-01: zweites Ziel des Workers nach außen

Der Worker erreicht außer den Quellen-APIs auch `api.pwnedpasswords.com`.
- **Zweck:** Er holt dort für den Webprozess Teile der Pwned-Passwords-Daten, damit neue Passwörter auf Datenlecks geprüft werden können (ASVS 6.2.12, [asvs-l2.md](../asvs-l2.md)).
- **Was hinausgeht:** nur ein Präfix aus 5 Hex-Zeichen eines SHA-1-Hashs, kein Passwort, kein Personenbezug.
- **Der Webprozess bleibt ohne Internetzugang.** Anfragen und Antworten laufen über die Tabelle `pwned_range` in `kindly_data`, ohne personenbezogene Daten.
