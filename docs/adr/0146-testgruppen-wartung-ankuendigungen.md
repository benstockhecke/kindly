# ADR-0146: Bausteine und Themen für Testgruppen, Wartungsmodus, Ankündigungen

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0143 (Bausteine verwalten), ADR-0144 (Themen wie Plugins), ADR-0145 (Gruppen von Personen)

## Kontext

Ben (2026-12-10): „Ich möchte auch andere Themen und Bausteine gruppenspezifisch ein- und ausschalten können, damit ich in Zukunft neue Module zunächst testen lassen kann, und wenn das passt, für alle aktivieren kann. Außerdem hätte ich gerne einen Wartungsmodus. Dieser muss allerdings, wenn aktiviert, unabhängig sein, damit ich das Coreprodukt updaten kann, ohne dass der Hinweis auf die Wartung verschwindet. Weiterhin möchte ich eine Möglichkeit haben für eine Art Hinweisfenster für Ankündigungen, damit ich verschiedene Dinge ankündigen kann, wie bspw. eine bevorstehende Wartung.“

Bisher hatte ein Baustein oder Thema nur einen Zustand für alle: aktiv, zurückgezogen, inaktiv oder nicht installiert (ADR-0143). Gruppen gab es nur für die medizinischen Funktionen (ADR-0145).

## Entscheidung

### 1. Bausteine und Themen für Gruppen freigeben (Test)

- **Eigene Tabelle `block_audience`** in der Datenbank `data`, neben `block_state`. Sie enthält Art, Schlüssel und Gruppen-IDs, aber keine Person. Ohne Zeile gilt ein Baustein für alle.
- **Unabhängig vom Zustand:** Die Freigabe für Gruppen lässt sich schon vor der Installation setzen. Ein neues Thema ist dann nie, auch nicht für einen Moment, für alle sichtbar. Der Weg ist:
  1. für Gruppen freigeben;
  2. installieren;
  3. testen lassen;
  4. „Für alle freigeben“.
- **Wirkung:** Mitglieder einer der Gruppen bekommen den Baustein so, wie sein Zustand sagt. Für alle anderen ist er aus, als wäre er nicht installiert:
  - nicht angeboten;
  - Seiten, Kacheln und Erinnerungen verborgen;
  - die Daten bleiben.

  Fragen ohne Person (Besucher, öffentliche Themenseiten, „für alle“) sehen ihn ebenfalls aus.
- **Ein Thema nimmt seine eigenen Bausteine mit:** Das sind die, die kein anderes installiertes Thema bringt, wie beim Löschen mit Bausteinen (ADR-0144). Geteilte Bausteine bleiben für alle.
- **Gruppe gelöscht:** Die Freigabe verliert diese Gruppe. Hatte sie keine weitere Gruppe, gilt sie für niemanden, nicht plötzlich für alle.
- **Der Worker kennt die Freigaben**, etwa für Erinnerungen: Er liest `block_audience` und `group_membership` (ADR-0145).
- **Recht:** `modules.switch_block`, wie Aktivieren und Zurückziehen. Jede Änderung verlangt eine frische Anmeldung und steht im Änderungsverlauf.
- **Oberfläche:**
  - Auf der Seite jedes Bausteins oder Themas gibt es den Abschnitt „Für alle oder für Gruppen“.
  - In der Liste markiert „nur Gruppen“ solche Einträge, und es gibt einen Filter dafür.
  - Die Seite einer Gruppe zeigt, was sie gerade testet.

  Anders als bei den medizinischen Funktionen wird die Freigabe auf der Seite des Bausteins gesetzt, nicht auf der Seite der Gruppe. Ein Haken auf der Gruppenseite würde einen Baustein, den alle haben, sonst stillschweigend allen anderen wegnehmen.

### 2. Wartungsmodus, unabhängig von der Anwendung

- **Caddy zeigt die Wartungsseite, nicht Django.** Der Zustand liegt in wenigen Dateien auf einem eigenen Volume `maintenance` (`/srv/maintenance`):

  | Datei | Inhalt |
  |---|---|
  | `on` | vorhanden: Modus an |
  | `page.html` | die fertige Seite: Text, voraussichtliches Ende, ohne Datei des Release |
  | `bypass` | Zugangs-Token (für die Verwaltung) |
  | `pass/<token>.token` | leere Datei: Caddy fragt nur, ob es sie gibt |
  | `state.json` | seit wann, von wem |

  Caddy prüft bei jeder Anfrage nur, ob Dateien da sind; es liest keinen Inhalt. Ein leerer Ordner (Modus aus, neues Volume) erzeugt so keine Fehler. Ein erster Entwurf verglich das Cookie mit dem Inhalt von `bypass`; ohne die Datei lieferte Caddy dann 500. Die Regeln stehen im Snippet `docker/caddy/maintenance.caddy`, in beide Caddyfiles importiert, vor allen anderen Handlern.
- **Warum so:** Ein Update erneuert die Images von web, worker und Caddy, aber kein Volume. Der Modus bleibt also über ein Update, einen Neustart und sogar einen Ausfall der Anwendung hinweg an, bis ihn jemand ausschaltet. Ein Schalter in der Datenbank oder in Django hätte diese Eigenschaft nicht: Während web neu startet oder migriert, gäbe es keine Wartungsseite, sondern Fehler.
- **Antwort:**
  - 503 mit `Retry-After` und `Cache-Control: no-store`.
  - Frei bleiben `/static/`, `/version/` (fragen die Deploy-Skripte), Mailpit (Staging).
  - `deploy.sh` prüft web direkt, nicht über Caddy, und funktioniert deshalb auch während der Wartung.
- **Zugang während der Wartung:**
  - Browser mit dem Cookie `kindly_maintenance` und dem Token kommen durch. Beim Einschalten in der Verwaltung bekommt der eigene Browser das Cookie.
  - Die Adresse `/maintenance/pass/<token>/` setzt es für einen anderen Browser. Das erledigt Caddy selbst, damit es auch geht, wenn web gerade nicht läuft.
  - Das Token wechselt mit jeder Wartung.
  - Anmelden muss man sich trotzdem.
- **Schalten:**
  - in der Verwaltung unter „Betrieb“ (Recht `notices.switch_maintenance`, frische Anmeldung, Änderungsverlauf);
  - von der Kommandozeile: `manage.py maintenance on|off|status`.
- **Rechte im Volume:** web schreibt (Benutzer `kindly`, UID 10001), Caddy liest nur. Beide Images legen `/srv/maintenance` mit Eigentümer 10001 an. So hat das neue, leere Volume diesen Eigentümer, egal welcher Container es zuerst einhängt.

### 3. Ankündigungen

- **Modell `notices.Announcement`** (Datenbank `default`):

  | Feld | Werte |
  |---|---|
  | Titel und Text | frei, nur Text |
  | Art | Information, Wartung, Wichtig |
  | Anzeige | Streifen über der Seite oder Fenster |
  | Zeitraum | von, bis (leer: offenes Ende) |
  | für wen | alle, Personenkonten, Fachkonten oder Mitglieder von Gruppen |
  | Anmeldeseite | optional auch vor der Anmeldung, dann nur „für alle“ |
  | schließbar | ja/nein |

- **Ein Fenster muss mit „Verstanden“ geschlossen werden.** Escape schließt es nicht, und es ist immer schließbar. Ein Streifen kann bis zum Ende stehen bleiben. Die Datenbank hält diese Regeln fest:
  - ein Fenster ist schließbar;
  - „Anmeldeseite“ gilt nur „für alle“;
  - das Ende liegt nach dem Beginn.
- **Geschlossen:** Für Konten speichert `notices.Dismissal` das Schließen; es wird mit dem Konto gelöscht. Vor der Anmeldung steht es in der Sitzung. Beim Bearbeiten lässt sich die Ankündigung allen wieder zeigen.
- **„Wartung ankündigen“** füllt eine Ankündigung vor: Art Wartung, auch auf der Anmeldeseite, ein Text mit Platzhaltern für Tag und Uhrzeit.
- **Verwaltungskonten** sehen keine Ankündigungen als Person. Sie sehen die Liste unter „Betrieb“ (jetzt, geplant, vorbei) und einen roten Hinweis, solange der Wartungsmodus an ist.
- **Nicht im Export:** Welche Ankündigung jemand geschlossen hat, ist eine Anzeigeeinstellung der Verwaltung und keine Aussage über die Person (Begründung in `tests/test_account_data.py`).

## Konsequenzen

- Neue Bausteine und Themen lassen sich mit einer kleinen Gruppe testen und dann mit einem Klick für alle freigeben, ohne Code und ohne Release.
- Ein Update kann jetzt so laufen:
  1. Wartung ankündigen;
  2. Wartungsmodus einschalten;
  3. ausrollen;
  4. mit Zugang prüfen;
  5. ausschalten.

  Der Hinweis bleibt die ganze Zeit stehen.
- Neu ist das Volume `maintenance`. Bei einem Umzug des Hosts muss es nicht gesichert werden; ist es leer, ist der Modus aus.
- Der Verwaltungspunkt „Betrieb“ bündelt Wartung und Ankündigungen, damit die Navigation nicht weiter wächst.
- Aufgegeben: eine Wartungsseite in der Sprache jedes Besuchers. Sie wird beim Einschalten einmal in der Standardsprache (Deutsch, „du“) geschrieben.
