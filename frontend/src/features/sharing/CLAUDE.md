# Teilen (`features/sharing`)

Die Seiten unter `/sharing/` (ADR-0014, ADR-0033, ADR-0036, ADR-0153): meine Freigaben, eine neue Freigabe (erst die Beziehung, dann das Formular), der Link mit Zugangscode (einmal gezeigt), Freigabe ändern, Anfrage für einen Schwerpunkt entscheiden. Nachrichten und was _mit mir_ geteilt wird (`/care/`) sind noch Seiten des Servers.

- `api.ts`: `/api/v1/sharing` (Server: `src/sharing/api.py`; Logik: `src/sharing/views.py`). `tellNext`/`takeSaid`: was der Server nach dem Speichern sagt, zeigt die Übersicht einmal.
- `SharesPage.tsx`: die Übersicht. `NewSharePage.tsx`: Beziehung wählen und das Formular. `Pages.tsx`: Link, Ändern, Anfrage.
- `Messages.tsx`: Gesprächsliste und ein Gespräch.
- `ShareFields.tsx`: was eine Freigabe umfasst (Bereiche, feinere Auswahl, Dokumente, Rechte), für Neu und Ändern.

## Regeln

- **Die Formulare gehören dem Server** (`core/formdesc.py`, ADR-0162 Nachtrag „Formulare“): Welche Felder es gibt, wie sie heißen, was wählbar ist und was falsch ist, sagt der Server je Konto und Beziehung. Die App zeigt sie (`ui/ServerForm.tsx`), ordnet sie an und schickt die Werte zurück. Sie prüft nichts selbst und erfindet kein Feld.
- **Nichts ist vorab angehakt**, was der Server nicht angehakt hat (Art. 25 Abs. 2 DSGVO). „Diese anhaken“ lädt das Formular mit `usual=1` neu. Bei einer Anfrage sind Werte, die einen neuen Bereich öffnen würden, nicht angehakt, „nur diesen Wert“ dagegen schon.
- **Frische Anmeldung:** Alles, was ändert, wer was sieht, verlangt der Server frisch bestätigt. Antwortet er mit 401, lädt `api/client.ts` die Seite neu; dort fragt der Server nach dem Passwort. Die App fängt das nicht selbst ab.
- **Link und Code gibt es genau einmal** (`GET /sharing/link`); `LinkPage` fragt nur einmal und merkt sie sich nirgends.
- **Beenden fragt an Ort und Stelle nach** (kein `window.confirm`).
- Die Einwilligung ist ein Pflichtfeld des Servers; nie vorbelegen.
- **Nachrichten sind kein Notfallweg.** Die Zeile „Nicht für Notfälle …“ mit den Telefonnummern kommt als HTML vom Server (`help`) und steht über jedem Gespräch. Ein Gespräch öffnen heißt lesen: Der Server markiert dabei die Nachrichten der anderen Seite als gelesen.

## Prüfen

```
cd frontend && npx vitest run src/features/sharing
```
