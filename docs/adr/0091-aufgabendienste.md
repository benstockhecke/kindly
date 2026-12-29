# ADR-0091: Aufgabendienste Todoist und ClickUp: lesen als Zahlen, schreiben nur nach Bestätigung

- Status: Angenommen
- Datum: 2026-12-07
- Geändert durch: [ADR-0177](0177-aufgaben-widget-titel.md)

## Kontext

Ben möchte Todoist und ClickUp anbinden. Zwei Ziele:

- **Hinweise zu Stress und Zeitmanagement:** wie viel offen und überfällig ist, wie viel erledigt wird.
- **Aufgaben anlegen:** Der Assistent soll später Aufgaben anlegen können, zum Beispiel „Medikament nachbestellen“.

Eine Aufgabe ist der erste Weg, auf dem kindly Gesundheitsdaten von sich aus nach außen gibt. Dazu kommt: Ein ClickUp-Bereich ist oft mit Kollegen oder Familie geteilt. Beide Dienste geben mit dem persönlichen Schlüssel Vollzugriff aufs Konto. Todoist böte über OAuth eine Berechtigung „nur Aufgaben hinzufügen“. Das bräuchte aber eine App-Registrierung und eine Rückleitung über den Web-Prozess, der kein Internet hat.

## Entscheidung

### Lesen: Struktur, kein Text

- **Zugang:** zwei Quellen mit persönlichem Schlüssel (`sources/todoist`, `sources/clickup`, gemeinsamer Code in `sources/tasks.py`).
- **Datentypen:**
  - offene Aufgaben (vollständige Liste);
  - erledigte Aufgaben (Zeitfenster von 30 Tagen);
  - eine tägliche Zählung;
  - Projekte bzw. Listen, nur mit Namen, für die Auswahl unten.
- **Gespeichert wird je Aufgabe nur:** Kennung, Projekt/Liste, Fälligkeit, Priorität, angelegt am, Teilaufgabe ja/nein. Bei erledigten Aufgaben, wann sie erledigt wurden.
- **Titel und Beschreibungen werden verworfen.** Sie handeln oft von Arbeit oder anderen Menschen, und andere können sie in eine geteilte Liste schreiben (Prompt Injection).
- **ClickUp:** Es zählen nur Aufgaben, die der Person zugewiesen sind.
- **Werte** im Bereich „Stress“:
  - `kindly:tasks.done`: erledigt, summiert je Tag;
  - `kindly:tasks.open`: offen, aus der täglichen Zählung;
  - `kindly:tasks.overdue`: überfällig, aus der täglichen Zählung.
  - Die tägliche Zählung ist ein Datensatz pro Tag. Ältere bleiben stehen (`listed_back = 0`), so entsteht der Verlauf.

### Schreiben: nur nach Knopfdruck, nur an einen Ort

1. **Ein Ort pro Dienst.** Auf der Seite des Dienstes wählt die Person ein Projekt bzw. eine Liste für kindlys Aufgaben (`SourceConnection.options["target"]`). Der Hinweis dabei: Wer Zugriff auf diesen Ort hat, liest die Aufgaben mit. Ohne Auswahl legt kindly nichts an.
2. **Der Assistent schlägt nur vor** (`propose_task`), im neuen Bereich „Aufgaben“ (Paket „Gesundheit“).
   - Der Titel hat 3 bis 120 Zeichen, eine Zeile, keine Links oder Adressen.
   - Die Fälligkeit liegt höchstens 90 Tage voraus.
   - Pro Antwort gibt es einen Vorschlag.
3. **Die Person sieht genau, was entsteht:** Titel, Fälligkeit, Dienst und Ort. Erst ihr Knopfdruck erzeugt eine `SourceAction` („create_task“).
4. **Der Worker legt die Aufgabe an** (`sources/actions.py`) und prüft vorher erneut: Ist der Ort noch derselbe, ist der Titel noch zulässig? Eine wartende Aufgabe, deren Ort inzwischen geändert wurde, scheitert.
   - Beim Anlegen gibt es keine automatische Wiederholung, damit keine doppelten Aufgaben entstehen.
5. **Nachverfolgung:** kindly merkt sich die Kennung der angelegten Aufgabe. Aus den gelesenen Daten ergibt sich ihr Zustand: wird angelegt, angelegt, offen, erledigt oder gescheitert. Die Seite des Dienstes zeigt das, der Assistent sieht es über `get_tasks`.

Das Muster ist dasselbe wie bei `propose_entry` (ADR-0083) und bei Hevy-Routinen (ADR-0056). Der Prompt bittet den Assistenten, Gesundheitsdetails aus dem Titel herauszuhalten, wenn die Person sie dort nicht will.

## Konsequenzen

- **Ein eingeschleuster Text kann höchstens einen Vorschlag auslösen,** den die Person sieht und ablehnen kann. Er kann nichts selbst anlegen und nichts an einen anderen Ort schreiben.
- **Der Schlüssel bleibt mächtig.** Ein persönlicher Schlüssel könnte technisch alles im Konto. Die Grenzen setzt kindly im Code. OAuth mit „nur Aufgaben hinzufügen“ (Todoist) bleibt ein späterer Schritt.
- **Mehrere Dienste:** Sind beide verbunden, nimmt der Vorschlag den ersten mit gewähltem Ort, außer der Assistent nennt den Dienst. Bei den Werten zählt je Tag die zuerst gereihte Quelle, sie werden nicht addiert.
- **ClickUp-Grenze:** 100 Anfragen pro Minute und Schlüssel. kindly bleibt mit 90 pro Minute darunter, gemeinsam für alle Personen. Das reicht für die Beta.
- **Ungetestet gegen echte Konten.** Die Tests nutzen nachgebaute Server nach der offiziellen Dokumentation.


## Nachtrag (2026-12-13, ADR-0177)

Titel offener Aufgaben behält kindly jetzt, verschlüsselt, aber nur aus den Spaces bzw. Projekten, die die Person in einem Aufgaben-Widget gewählt hat. Der Assistent liest sie weiterhin nicht.
