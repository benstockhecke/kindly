# ADR-0096: Regler in 5er-Schritten, mit Beispielen und Farben, je Regler ein Widget

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Ben: Die Werte sollen einzelne Widgets sein. Die Anspannung soll in 5er-Schritten von 0 bis 100 gehen und farblich nach der Anspannungsskala der DBT eingestellt sein. Zu jedem Schritt soll es ein bis drei Beispiele geben, weil das Einschätzen vielen schwerfällt. Bei den anderen Werten soll es analog sein.

## Entscheidung

- **Schritte:** Alle Tagebuch-Regler gehen in 5er-Schritten (0, 5, …, 100).
- **Beispiele:** Zu jedem Schritt gibt es ein bis drei kurze Alltagsbeispiele, für Stimmung, Energie, Anspannung, Stress und Schmerz (`mind/anchors.py`).
  - Die Tagesfragen („Wie war dein Tag?“, „Wie ausgeruht?“, höchste Anspannung, stärkster Schmerz, Stress des Tages) nutzen dieselben Beispiele.
  - Die Beispiele erscheinen beim Bewegen unter dem Regler. Ein Screenreader liest sie mit (`aria-live`).
- **Farben:**
  - **Anspannung:** nach den DBT-Bereichen und den eigenen Grenzen der Person aus den Skills-Einstellungen, sonst 40 und 70.
    - grün unter der Grenze „mittel“: Achtsamkeit und Angenehmes wirken;
    - gelb dazwischen: Gefühle sind stark, Denken und Wählen gehen noch;
    - rot ab „hoch“: Das Denken wird eng, es kommen Impulse, es helfen nur noch Skills für hohe Anspannung.
  - **Stress und Schmerz:** grün bis 30, gelb bis 70, darüber rot.
  - **Stimmung und Energie:** umgekehrt, also rot bis 30, gelb bis 70, darüber grün.
  - Die Zahl ist ebenso gefärbt. Weil die Beispiele die Stufe auch in Worten sagen, hängt nichts an der Farbe allein.
- **Je Regler ein Widget:**
  - Das Widget „Wie geht es dir?“ zeigt nur noch einen Regler. Welcher, stellt man im Widget ein; der Titel nennt ihn.
  - Bestehende Startseiten werden beim nächsten Öffnen aufgeteilt: aus dem alten Sammel-Widget werden bis zu drei Widgets an seiner Stelle.
  - Die einfache Ansicht zeigt zwei davon.

## Konsequenzen

- **Ältere Werte:** Werte, die vorher in 1er-Schritten eingetragen wurden, bleiben, wie sie sind.
- **Übersetzung:** Die Beispiele haben einen eigenen Übersetzungskontext („slider example“). Kurze Wörter wie „down“ bedeuten an anderer Stelle etwas anderes.
