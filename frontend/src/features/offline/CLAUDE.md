# Offline nutzen (`features/offline`)

ADR-0163: ohne Verbindung Medikamente abhaken, Werte und Tagebuch eintragen, Werte und Analysen ansehen. Auf dem Gerät liegt nur Chiffretext; geöffnet wird er mit einem Passkey (WebAuthn PRF).

- `SetupPage.tsx`: die Seite `/settings/offline/`: einrichten, Stand, abgleichen, wartende Einträge senden, Geräte entfernen.
- `OfflineApp.tsx`: die App ohne Netz (Hülle `templates/app/offline_app.html`, vom Service Worker für jede Seite gezeigt): gesperrt, entsperren, die gespeicherten Seiten, nach 5 Minuten im Hintergrund wieder gesperrt.
- `OutboxBar.tsx`: online auf jeder Seite der Hinweis, dass Einträge warten. `Sending.tsx`: entsperren, senden, wieder sperren.
- `api.ts`: die Geräte beim Server (`src/offline/api.py`).

Die Technik liegt in `app/offline/` (kein Feature, weil `api/client.ts` und `main.tsx` sie brauchen):
`crypto.ts` (Schlüsselpaar pro Gerät, versiegeln, öffnen), `vault.ts` (Passkey, entsperren, sperren, löschen), `store.ts` (die einzige Stelle mit IndexedDB), `copy.ts` (Antworten versiegelt mitführen und offline zurückholen), `outbox.ts` (Einträge ohne Netz), `fetch.ts` (hält einen Eintrag zurück, wenn kein Netz da ist), `package.ts` (was online vorgeladen wird), `bridge.ts` (Prüfungen bei jedem Start online).

## Regeln

- **Nie Klartext in den Speicher.** In IndexedDB gehen nur `Sealed`-Werte; offen liegen nur Verwaltungsangaben (`Meta`). Regel als Test in `tests/rules.test.ts`.
- **Der private Schlüssel lebt nur im Arbeitsspeicher**, solange entsperrt; das PRF-Geheimnis verlässt `vault.ts` nicht. Nach dem Senden online wird sofort wieder gesperrt.
- **Was offline warten darf, steht in `outbox.ts: WAITING`.** Neues nur, wenn der Aufruf seine Zeit mitträgt (oder `stamped` sie setzt) und der Server ihn mit `X-Kindly-Once` einmal annimmt.
- **Was mitgeführt wird, steht in `copy.ts: KEPT`.** Nie Freigaben, Nachrichten, Dokumente oder Fremdes.
- Ein Plan mit `ahead` (Medikamente) zeigt nach Mitternacht den richtigen Tag (`copy.ts: onToday`).
- Passkeys brauchen einen Domainnamen; über eine IP-Adresse geht es nicht.

## Prüfen

```
cd frontend && npx vitest run src/features/offline src/app/offline
```
