# ADR-0083: Der Assistent – ein belesener Freund im Chat

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben möchte einen Assistenten, der wie ein „sehr gebildeter Freund“ im Alltag hilft, Fragen beantwortet und begleitet. Seine Vorgaben:
- Er hält sich an wissenschaftliche Erkenntnisse.
- Er darf im Grundsatz an alle Daten. Die Person wählt sie auf einer Konfigurationsseite ab oder an, mit Paketen nach Datenkategorie und Schutzbedürftigkeit.
- Er hat ein Gedächtnis, das er selbst füllt, und lernt die Person nach und nach kennen.
- Das Modell stellt die Person mit dem eigenen Schlüssel bei OpenAI oder Anthropic. Für „andere Aufgaben“ stellt kindly ein eigenes Modell; das kommt später.
- Ohne Schlüssel ist die Funktion ausgegraut, aber sichtbar.
- Ein Knopf unten rechts mit einer angehängten, scrollbaren Sprechblase. Der Bot weiß, auf welcher Seite er angezeigt wird, und meldet sich auch von selbst.

**Rechtliche Einordnung:** Claudes Kritik betraf Medizinprodukte-Recht (MDR), AI Act, verletzliche Nutzer, Gedächtnis als Profiling und den Schlüssel als Hürde. Ben dazu: „Die rechtlichen Implikationen will ich bis auf weiteres ein wenig flexibler handhaben, bis das Produkt reifer ist. Das ist eine bewusste Entscheidung von mir, und ich bin mir der Risiken im Klaren.“ Vor einer Vermarktung sind deshalb offen: MDR-Einstufung, Transparenzpflichten nach AI Act, DSFA sowie Auftragsverarbeitung und Drittlandtransfer.

## Entscheidung

### Aufbau

- **Neue App `assistant`** in der Daten-Datenbank mit drei Tabellen, alle mit Row-Level Security:
  - `AssistantSettings`: Anbieter, Modell, erlaubte Bereiche, „darf sich melden“, verschlüsselter Schlüssel;
  - `Message`: der Chat;
  - `Memory`: das Gedächtnis.
- **Eigener Container `assistant`:** `run_assistant`, gleiches Image wie der Worker.
  - Er nutzt die Datenbankrolle und die Schlüssel des Workers und das Netz `egress`.
  - Er fragt die Datenbank alle 0,5 s ab, damit ein Chat nie hinter einem Import wartet.
  - Die Produktion darf bereits nach außen über 443. Es braucht deshalb keinen Firewall-Auftrag.
- **Ablauf:**
  - Das Web-Programm hat keinen Internetzugang. Es legt die Frage und eine wartende Antwort an.
  - Der Assistenz-Prozess fragt den Anbieter und schreibt die Antwort alle 0,4 s in die Nachricht.
  - Der Browser fragt alle 0,7 s nach. So erscheint der Text, während er entsteht.
  - Es gibt weder WebSockets noch eine Warteschlange. Das Muster ist dasselbe wie bei der Kagi-Suche (ADR-0065).

### Anbieter

- **SDKs:** `anthropic` (Apache-2.0) und `openai` (Apache-2.0), von Ben freigegeben. Ihre neuen Abhängigkeiten (pydantic, httpx2, jiter …) stehen alle unter MIT, BSD oder Apache.
- **Ein Ablauf für beide** (`assistant/providers.py`): Die Antwort wird gestreamt. Ruft das Modell Werkzeuge auf, führt kindly sie aus, danach geht es weiter, höchstens 8 Runden.
  - Anthropic: Messages API mit Prompt-Caching des festen Systemtexts.
  - OpenAI: Responses API mit `instructions`.
- **Websuche:** die des Anbieters (`web_search_20260209` bzw. `web_search`). Die Quellen stehen unter der Antwort.
- **Modelle:**
  - Standard: `claude-sonnet-5-5` bzw. `gpt-6.2-sol`.
  - Stärkstes Modell in der ausführlichen Ansicht: `claude-opus-5-5` bzw. `gpt-6.2-astra`.
  - Andere Modellnamen nimmt kindly nicht an.

### Was der Assistent sehen darf

- **14 Bereiche in drei Paketen nach Schutzbedarf** (`assistant/data.py`):
  - **Alltag:** Bewegung, Schlaf, Training, Ernährung, Körper. Vorausgewählt.
  - **Gesundheit:** Vitalwerte, Stress, Atemtherapie, Labor, Medikamente.
  - **Besonders schützenswert:** Stimmung und Befinden, Tagebuchnotizen (wörtlich), Zyklus und Schwangerschaft, Prostata und Sexualität.
- **Durchsetzung im Code, nicht im Prompt:**
  - Die Werkzeuge liefern nur Werte aus erlaubten Bereichen.
  - Werkzeuge für nicht erlaubte Bereiche bekommt das Modell gar nicht angeboten.
- **Werkzeuge:**
  - `list_data`, `get_values` (bis 365 Tage, bis 6 Werte), `get_meals`, `get_medications`, `get_diary_notes`;
  - `remember` und `forget` für das Gedächtnis;
  - `propose_entry`: ein Wert, den die Person mit einem Knopf bestätigt. Selbst einzutragen ist dem Assistenten nicht möglich.
- **Transparenz:** Unter jeder Antwort steht „Verwendete Daten“.
- **Seitenkontext:** Pfad, Titel und Hauptüberschrift der Seite gehen mit jeder Frage mit.

### Gedächtnis

- Der Assistent speichert von selbst kurze Sätze über Dauerhaftes: Ziele, Umstände, Vorlieben, was geholfen hat.
- Auf der Einstellungsseite sieht die Person jeden Eintrag und kann ihn ändern oder löschen, einzeln oder alle.
- Höchstens 200 Einträge.

### Von selbst melden

- **Wann:** Höchstens einmal am Tag, beim Öffnen der Startseite. Abschaltbar.
- **Was:** Fällt dem Modell nichts Hilfreiches auf, antwortet es „NOTHING“. Dann erscheint nichts, und es gibt an diesem Tag keinen weiteren Versuch, damit keine Kosten entstehen.
- **Wie:** Die Bemerkung erscheint als Zähler am Knopf, nie als Pop-up.

### Krise

- **Prüfung ohne Modell:** Eine einfache Mustersuche in der Nachricht der Person (`assistant/crisis.py`) zeigt bei Hinweisen auf Suizidgedanken oder Selbstverletzung sofort eine Karte. Sie enthält die Telefonseelsorge (0800 111 0 111 / 0800 111 0 222), die 112 und den Link zum Krisenplan, unabhängig davon, was das Modell antwortet.
- **Im Systemprompt:** ruhig bleiben, auf Menschen verweisen, im Gespräch bleiben.

### Schutz der Daten

- **API-Schlüssel:** HPKE-verschlüsselt wie die Zugangsdaten der Quellen.
  - Das Web-Programm kann ihn speichern, aber nicht zurücklesen. Dafür gibt es kein `SELECT` auf `ciphertext`, das `for_web()` beachtet.
  - Nur der Assistenz-Prozess entschlüsselt ihn.
- **Chat und Gedächtnis:** verschlüsselt mit dem Notiz-Schlüssel (ADR-0041 hatte genau dafür vorgesehen, dass ein künftiger Assistent die Notizen lesen kann).
- **Wer was sieht:** Die Verwaltung sieht nichts davon. Freigaben an Fachpersonen enthalten weder Chat noch Gedächtnis.
- **Seitenabbilder:** Der Chat ist aus den Abbildern der Beta-Rückmeldungen ausgenommen.
- **Löschen und Export:** Nach 90 Tagen löscht der Assistenz-Prozess den Chat selbst; das Gedächtnis bleibt. Beides steht im Datenexport, der Schlüssel nie.
- **Wer den Chat bekommt:** Personen, nicht Fach- oder Verwaltungskonten. Er erscheint nicht, solange der zweite Faktor fehlt oder jemand für eine andere Person handelt.

### Oberfläche

- **Knopf:** unten rechts, mit „Assistent“ und Zähler. Ohne Schlüssel grau. Ein Tippen zeigt dann, was der Assistent kann, und den Knopf „Assistent einrichten“.
- **Sprechblase:** am Knopf angesetzt, scrollbar, mit Eingabefeld (Enter sendet).
  - Auf dem Handy füllt sie den Bildschirm und bleibt beim Seitenwechsel zu.
  - Auf großen Bildschirmen bleibt sie offen.
- **Einstellungsseite** `/assistant/` in vier Schritten: Zugang mit Anleitung zum Schlüssel, was er sehen darf, was er sich merkt, Chatverlauf. Dazu ein Datenschutz-Hinweis.
- **Gegen ausufernde Kosten:** höchstens 300 Fragen am Tag und nie zwei Antworten gleichzeitig.

## Alternativen

- **Anfragen direkt aus dem Web-Programm:** Das Web-Programm bliebe nicht mehr ohne Internet. Verworfen.
- **Der Worker beantwortet den Chat:** Antworten würden hinter langsamen Importen warten. Verworfen; stattdessen ein eigener Container.
- **WebSockets oder Server-Sent Events:** flüssiger, aber neue Technik (ASGI) im Stack. Das Abfragen alle 0,7 s reicht.
- **Gedächtnis nur nach Bestätigung:** Ben wollte, dass der Assistent selbst speichert. Die sichtbare, bearbeitbare Liste ist der Ausgleich.
- **Eigene Datenbankrolle für den Assistenten:** wäre sparsamer mit Rechten, braucht aber eine Änderung an der Datenbank-Einrichtung der Produktion. Zunächst die Rolle des Workers, mit eigenen Policies.

## Konsequenzen

- **Nicht mit echtem Konto geprüft:** Die Anbieter-Anbindung ist nur gegen ein nachgebautes Modell getestet (`tests/test_assistant.py`). Den ersten echten Lauf macht der Betreiber mit einem eigenen Schlüssel. Erst dann zeigt sich, ob Streaming, Werkzeuge und Websuche bei beiden Anbietern wie dokumentiert laufen.
- **Systemaufgaben mit dem kindly-Schlüssel** (Bens Punkt 1) sind noch offen.
- **Vor einer Vermarktung:** MDR, AI Act, DSFA sowie Auftragsverarbeitung und Drittlandtransfer klären (siehe Kontext).
