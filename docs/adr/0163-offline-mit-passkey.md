# ADR-0163: Offline lesen und eintragen, verschlüsselt mit einem Passkey

- Status: Angenommen
- Datum: 2026-12-12

## Kontext

Ben will, dass Menschen ohne Netz Werte eintragen, Medikamente abhaken und ihre Werte und Analysen sehen können, ohne dass Gesundheitsdaten im Klartext auf dem Gerät liegen. ADR-0162 hatte festgelegt: keine Gesundheitsdaten im Speicher des Browsers, keine Eingaben ohne Netz. Dieser ADR ersetzt diese beiden Regeln.

Wer offline lesen will, braucht einen Schlüssel auf dem Gerät. Der Schutz hängt daran, dass dieser Schlüssel selbst nicht offen im Gerät liegt und nicht durchprobiert werden kann.

## Entscheidung

1. **Pro Gerät ein eigenes Schlüsselpaar** (ECDH P-256), erzeugt auf dem Gerät. Der Server kennt es nicht.
   - Der **öffentliche Schlüssel** liegt offen im Gerät. Mit ihm verschlüsselt die App jederzeit, ohne Entsperren (ECDH mit einem Einmal-Schlüssel, HKDF-SHA-256, AES-256-GCM).
   - Der **private Schlüssel** liegt nur verschlüsselt im Gerät. Den Schlüssel dazu liefert ein **Passkey** mit der WebAuthn-Erweiterung PRF. Der Sicherheitschip gibt ihn nur nach Face ID, Fingerabdruck oder Geräte-PIN heraus und begrenzt die Versuche.
2. **Was im Gerät liegt, ist verschlüsselt** (IndexedDB, Modul `frontend/src/app/offline/`):
   - die Antworten der App auf ausgewählte Anfragen (Medikamente, Werte, Analysen, Tagebuch, Formular der eigenen Werte), höchstens 90 Tage;
   - die Eingaben ohne Netz (Medikament genommen oder ausgelassen, eigene Werte, Tagebuch).

   Offen liegen nur Verwaltungsangaben: die Kennung des Passkeys, Salze, der öffentliche Schlüssel, Datum der Einrichtung und des letzten Abgleichs, die Anzahl wartender Einträge.
3. **Entsperren nur ohne Netz.** Online liest die App wie bisher vom Server und verschlüsselt im Hintergrund. Ohne Netz zeigt der Service Worker die Offline-Hülle (`/offline/app/`); die Person entsperrt per Passkey, die App liest die gespeicherten Antworten. Klartext gibt es nur im Arbeitsspeicher. Nach 5 Minuten im Hintergrund sperrt die App wieder.
4. **Eingaben ohne Netz** tragen ihre eigene Zeit (Tag, Uhrzeit, Zeitzone) und eine eigene Kennung. Kommt das Netz zurück, sendet die App sie der Reihe nach an dieselben Aufrufe wie online; dafür muss sie entsperrt sein. Der Server nimmt jede Kennung nur einmal an (`X-Kindly-Once`, Tabelle `offline_once`). Was der Server ablehnt (z. B. ein inzwischen gelöschtes Medikament), wird verworfen und der Person genannt. Einträge, die älter als 14 Tage sind, werden nicht mehr gesendet.
5. **Grenzen und Widerruf:**
   - Das Gerät ist beim Server angemeldet (`offline_device`); auf der Seite „Offline nutzen“ lassen sich Geräte entfernen. Beim nächsten Kontakt löscht ein entferntes Gerät alles.
   - Nach 30 Tagen ohne Abgleich lässt sich nicht mehr entsperren; die Daten werden gelöscht.
   - Beim Abmelden löscht der Server den Speicher der Seite (`Clear-Site-Data: "storage"`).
   - Meldet sich auf dem Gerät ein anderes Konto an, wird gelöscht (Kennung des Kontos in den Verwaltungsangaben).
6. **Nur für Personen.** Fachkonten, Verwaltungskonten und Angehörige im Namen einer Person nutzen es nicht.
7. **Wo PRF fehlt**, gibt es kein Offline-Lesen und kein Offline-Eintragen; die Offline-Seite sagt das. Die App prüft die Fähigkeit beim Einrichten.
8. **Keine neue Abhängigkeit:** WebCrypto und WebAuthn sind im Browser eingebaut.

## Alternativen

- **Einbahn-Verschlüsselung mit dem Schlüssel des Servers:** schützt gut, erlaubt aber kein Offline-Lesen. Für Medikamente abhaken bräuchte es die Liste, also Lesen.
- **Schlüssel im Browser (nicht exportierbar):** Schlüssel und Daten lägen zusammen auf dem Gerät; jedes Skript der Seite und wer das Profil kopiert, könnte entschlüsseln.
- **PIN oder Passphrase:** eine PIN ist offline in Sekunden durchprobiert; eine lange Passphrase gibt niemand für einen Blutdruckwert ein.
- **Eigene App mit Schlüsselspeicher des Betriebssystems:** am sichersten, aber ein eigenes, großes Projekt. Für später.

## Begründung

Der Passkey bindet das Entsperren an den Sicherheitschip des Geräts. Wer das Gerät ohne Biometrie oder Geräte-PIN hat, findet nur Chiffretext. Das Schlüsselpaar erlaubt, online im Hintergrund zu verschlüsseln, ohne die Person bei jedem Start nach Face ID zu fragen.

## Konsequenzen

- **Aufgegeben:** Wer das entsperrte Gerät oder Schadcode in der Seite hat, sieht die Daten, wie online. Daten liegen auch nach einer Änderung online noch im Gerät, bis es wieder Netz hat (begrenzt durch 30 Tage und 90 Tage).
- **Unterstützung** (Stand Dezember 2026, aus Bug-Trackern und Foren): Chrome und Android mit dem Google-Passwortmanager, iPhone ab iOS 18 mit Apple Passwörter; Safari auf dem Mac teilweise, Firefox noch nicht.
- **Passkeys brauchen einen Domainnamen.** Über eine IP-Adresse (kindly-dev, Staging) geht es nicht. Zum Testen hat kindly-dev zusätzlich den Namen `kindly-dev.lab`; die automatischen Tests nutzen einen virtuellen Authenticator von Chrome.
- **Analysen offline** zeigen den letzten Stand mit Datum; gerechnet wird auf dem Server.
- **Ändern eines wartenden Eintrags** ist nicht vorgesehen, nur verwerfen.
- Die Regeln als Test in `frontend/tests/rules.test.ts`: nur `app/offline/` greift auf IndexedDB zu, und nur mit verschlüsselten Werten.

## Regulatorik

- Zweckbestimmung unverändert; dieselben Daten, nur zusätzlich verschlüsselt auf dem Gerät der Person.
- Kein Medizinprodukt-Bezug neu.
- Keine neuen Empfänger. Ein synchronisierter Passkey (iCloud-Schlüsselbund, Google-Passwortmanager) enthält nur das Geheimnis zum Entsperren, keine Gesundheitsdaten.
- Datenschutzerklärung ergänzen: Offline-Kopie auf dem Gerät, verschlüsselt, mit Löschfristen.
