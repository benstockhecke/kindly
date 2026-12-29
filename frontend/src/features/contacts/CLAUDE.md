# Adressbuch (`features/contacts`)

Die Seite `/contacts/` (ADR-0043): die Menschen, die die Person begleiten. Fachleute mit kindly-Konto lassen sich aus dem Verzeichnis verknüpfen und halten ihre Angaben dann selbst aktuell; hat sich etwas geändert, sagt die Seite, was.

## Dateien

- `api.ts`: `GET /api/v1/contacts`, `GET /contacts/directory?q=`, `POST /contacts`, `PUT /contacts/{id}`, `POST /contacts/{id}/{seen|unlink|delete}` (Server: `src/contacts/api.py`; Logik: `src/contacts/views.py`: `listing`, `directory`, `act`).
- `ContactsPage.tsx`: Seite. `AddContact.tsx`: neuer Kontakt mit Suche im Verzeichnis. `ContactCard.tsx`: eine Karte mit „Ändern“. `messages.ts`.

## Regeln

- **Das Verzeichnis zeigt nur freigegebene, gelistete Fachleute** und ist je Person begrenzt; der Server entscheidet beides. Gefundene werden für Screenreader angesagt.
- **Verknüpfen läuft über ein Token** des Servers (eine Stunde gültig), nie über eine Kennung aus dem Browser.
- Die Angaben eines verknüpften Kontakts ändert nur dessen Konto; die Person ändert Rolle, Notiz und Krisenplan.
- Kontakte sind Daten der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/contacts
```
