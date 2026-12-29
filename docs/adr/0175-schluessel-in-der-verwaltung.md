# ADR-0175: Schlüssel der Dienste in der Verwaltung

- Status: Angenommen
- Datum: 2026-12-13
- Anlass: Ben am 2026-12-13, auf die Anleitung zu `deploy/put-secret.sh … kagi_api_key`: „Nein, API Keys will ich in der Verwaltung eingeben und konfigurieren können.“

## Entscheidung

1. **Neue Seite** in der Verwaltung unter Betrieb: „Zugänge zu Diensten“ (`administration:service_keys`).
   - Eintragbar sind:
     - der API-Schlüssel von Kagi;
     - Client-ID und Client-Secret von Polar, Google und YAZIO;
     - bei Microsoft Client-ID, Tenant und Client-Secret.
   - Sehen darf man die Seite mit `sources.view_servicekey`, ändern mit `sources.change_servicekey`. Ändern ist ein sensibles Recht und gehört zur Rolle „Betrieb“.
   - Speichern verlangt eine frische Anmeldung (Reauthentifizierung).
   - Jede Änderung steht im Änderungsverlauf, ohne den Schlüssel selbst.
2. **Geheimnisse nur für den Worker:**
   - Die Web-Anwendung verschlüsselt ein Secret beim Speichern mit dem öffentlichen Schlüssel des Workers (HPKE, wie die Zugangsdaten der Quellen, ADR-0006). Gebunden ist es an seinen Namen.
   - Die Datenbankrolle der Web-Anwendung hat kein `SELECT` auf `ciphertext`. Sie kann ein Secret also nie zurücklesen; angezeigt werden nur die letzten vier Zeichen.
   - Was kein Geheimnis ist (Client-IDs, Tenant), steht lesbar in `value`.
3. **Vorrang:** Was in der Verwaltung steht, gilt. Fehlt es dort, gelten wie bisher die Umgebung und die Geheimnis-Dateien (ADR-0072). Entfernen in der Verwaltung heißt also: wieder die Datei.
4. **Quellen ohne Neustart:**
   - Polar, Google- und Outlook-Kalender (schreiben) und YAZIO sind immer geladen.
   - Angeboten werden sie nur, wenn ihre Client-ID gesetzt ist (`Adapter.configured()`, die Registry blendet sie sonst aus).
   - Jeder Prozess hält gelesene Werte eine halbe Minute.
5. **Nicht in der Verwaltung:**
   - Das Mail-Passwort: Die Web-Anwendung muss es lesen, ein dort lesbares Secret wäre schwächer geschützt.
   - Die automatisch erzeugten Schlüssel (Datenbank, Notizen, Zugangsdaten): Sie verschlüsseln das, was in der Datenbank liegt.

## Alternativen

- **Nur Dateien wie bisher:** Ben will die Schlüssel ohne Shell pflegen. Verworfen.
- **Secrets lesbar für die Web-Anwendung:** einfacher, aber ein Fehler in der Web-Anwendung könnte sie preisgeben. Verworfen.

## Konsequenzen

- Wer `sources.change_servicekey` hat, kann einen Dienst für alle ein- oder ausschalten. Deshalb ist das Recht als sensibel markiert.
- Das Backup enthält die verschlüsselten Secrets. Lesbar sind sie nur mit dem Schlüssel des Workers aus dem Secrets-Volume.

## Regulatorik

- Keine Änderung an Zweckbestimmung oder Datenflüssen; dieselben Dienste wie zuvor.
