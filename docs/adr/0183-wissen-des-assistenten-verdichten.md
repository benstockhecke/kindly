# ADR-0183: Was mit jeder Antwort mitgeht, wird verdichtet

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Mit jeder Antwort schickt kindly dem Sprachmodell den Systemtext, das Gedächtnis und den Chatverlauf. Der Systemtext ist gleichbleibend und zwischengespeichert, die Übersicht auf drei Tage gedeckelt (ADR-0180). Zwei Teile wachsen mit der Zeit: das Gedächtnis (bis zu 200 Einträge, alle bei jeder Antwort) und der Chatverlauf (die letzten 30 Nachrichten in voller Länge). Ben (2026-12-14): Nach einigen Tagen soll das Wissen des Assistenten komprimiert werden, damit er ökonomisch sinnvoll läuft.

## Entscheidung

- **Gedächtnis in zwei Stufen** (`assistant/digest.py`): Einträge der letzten **14 Tage** gehen wörtlich mit. Ältere arbeitet ein kleines Modell in ein **Profil** von höchstens 1.500 Zeichen ein, höchstens einmal in sieben Tagen und nur, wenn neue Einträge alt geworden sind. Das bisherige Profil geht dabei mit hinein, es wird fortgeschrieben.
- **Die Einträge bleiben.** Die Person liest und ändert sie wie bisher; der Assistent findet sie mit dem Werkzeug `search_memory`. Verdichtet wird nur, was an das Modell geht.
- **Immer wörtlich:** Einträge, die die Person selbst formuliert hat (in den Einstellungen geändert) oder mit „Immer wörtlich“ festgehalten hat.
- **Nichts überlebt seinen Eintrag:** Wird ein Eintrag geändert oder gelöscht, der im Profil steckt, verschwindet das Profil; bis zum nächsten gehen die Einträge wieder wörtlich mit. „Alles löschen“ löscht auch das Profil.
- **Das Profil ist sichtbar und änderbar** (Einstellungen des Assistenten, „Was er sich merkt“): Die Person korrigiert es oder löscht es; dann entsteht es neu.
- **Chatverlauf:** Die letzten zehn Nachrichten gehen wörtlich mit. Was davor liegt, wird zu einer **Zusammenfassung** von höchstens 1.200 Zeichen gefaltet, sobald sich sechs weitere Nachrichten angesammelt haben; die bisherige Zusammenfassung geht mit hinein. Wörtlich gehen damit höchstens etwa 17 statt 30 Nachrichten mit.
- **Nach der Antwort, nie davor:** Beides läuft im Assistentenprozess nach einer Antwort des Chats; die Person wartet nicht darauf. Schlägt es fehl, bleibt alles wie vorher.
- **Ablage:** je eine Nachricht eigener Art (`digest`, `recap`), verschlüsselt wie jede Nachricht, nie im Chat gezeigt. Das Profil fällt nicht unter die 90 Tage des Chats, es lebt so lange wie das Gedächtnis.
- **Die Grenze von 14 Tagen ist fest**, keine Einstellung: kurz genug, um zu sparen, lang genug für eine Krankheit samt Erholung oder einen Selbstversuch.

## Alternativen

- **Nur die neuesten n Einträge mitschicken:** einfach, vergisst aber Dauerhaftes (ein Ziel vom Frühjahr, eine Unverträglichkeit).
- **Einträge nach Bedeutung auswählen** (Suche je Frage): braucht einen Suchindex über verschlüsselte Texte oder einen Aufruf vor jeder Antwort; die Person wartete länger.
- **Die Originale durch die Zusammenfassung ersetzen:** spart Speicher, den niemand braucht, und nimmt der Person die Kontrolle über das, was über sie festgehalten ist.
- **Grenze wählbar (7, 14, 30 Tage):** eine Einstellung mehr, deren Wirkung kaum jemand einschätzen kann.
- **Fähigkeiten und Karte von kindly kürzen** (ADR-0181, rund 16.000 Zeichen): gleichbleibend und beim Anbieter zwischengespeichert, deshalb billig; erst der nächste Schritt, falls nötig.

## Begründung

Gespart wird dort, wo es wächst. Die Person behält jeden Eintrag und sieht, was daraus gemacht wurde; ein Fehler der Zusammenfassung ist sichtbar und korrigierbar, und er kann einen gelöschten Eintrag nicht überdauern.

## Konsequenzen

- Zwei kleine zusätzliche Aufrufe auf dem Schlüssel der Person: das Profil höchstens wöchentlich, die Zusammenfassung des Chats etwa alle sechs Nachrichten (kleines Modell, höchstens 500 bzw. 700 Tokens Antwort).
- Details alter Einträge kennt der Assistent nur noch, wenn das Profil sie nennt oder er nachschlägt.
- Die Zusammenfassung des Chats ist rollend: sehr Altes verblasst mit jeder Faltung.
- Morgenanalyse und Tagesbemerkung bekommen Profil und wörtliche Einträge wie der Chat; sie stoßen das Verdichten selbst nicht an.

## Regulatorik

- Datenschutz: keine neue Datenart und kein neuer Empfänger; Profil und Zusammenfassung entstehen beim selben Anbieter aus dem, was er ohnehin bekommt (Einwilligung nach ADR-0103). Löschung: mit dem Gedächtnis bzw. dem Chat. In `docs/recht/datenarten.md` ergänzt.
- Zweckbestimmung: unverändert.
