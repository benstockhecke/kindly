# ADR-0047: Einfache und ausführliche Ansicht, Mappe, „Heute“

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

kindly ist gewachsen. Ben wünscht eine einfache, für Anfänger intuitive Ansicht der ganzen Seite und eine ausführliche für engagierte Nutzer. Die nächsten Funktionen (Medikation, Fragebögen, Behandlungsplan, Frauengesundheit usw.) sollen nicht überfrachten.

## Entscheidung

1. **Einstellung je Konto** `view_mode`: „einfach“ oder „ausführlich“.
   - Neue Konten beginnen einfach. Bestehende Konten wurden auf ausführlich gesetzt, damit nichts verschwindet, was sie kennen.
   - Umschalten geht im Profilmenü (ein Klick) und im Profil.
   - Fachkonten haben keine einfache Ansicht.
2. **Menü:**
   - Einfach: Meine Werte · Psyche · Kalender · Mappe.
   - Ausführlich zusätzlich: Analysen · Manuelle Eingaben.
   - „Dokumente“ wandert in die **Mappe**.
3. **Mappe** (`/folder/`): eine Seite mit Kacheln für alles, was man aufbewahrt statt misst. Heute sind das Dokumente, Adressbuch und Krisenplan; Medikamente, Notfallpass und Mitbringbogen kommen dazu. Jede Kachel sagt in einer Zeile, wofür sie ist und wie viel darin liegt. Neue Bereiche tragen sich in `home/folder.py` ein, nicht ins Menü.
4. **Startseite einfach:**
   - feste, ruhige Anordnung: „Heute“, „Wie geht es dir?“, bis zu vier Hauptwerte, „Wert eintragen“;
   - kein Anordnen, keine Widget-Einstellungen;
   - die eigene Anordnung bleibt für die ausführliche Ansicht gespeichert.
5. **Neues Widget „Heute“:** Es zeigt die Kalendereinträge des Tages und, was fällig ist. Spätere Bausteine (Erinnerungen, Medikation, Aufträge) melden sich über `home.views.TODAY` an.
6. **Auf einzelnen Seiten** blendet das Merkmal `data-advanced` Werkzeuge für Fortgeschrittene in der einfachen Ansicht aus, etwa Verknüpfung, Reihenfolge der Quellen oder Codes. Die Funktionen bleiben erreichbar; die Seiten sind nur ruhiger.
7. **Bereich „Frauengesundheit“** nur für Konten, die ihn einschalten (`womens_health`). kindly schließt nichts aus Namen oder Formeln. Er kommt mit einem späteren Schritt.

## Alternativen

- **Zwei getrennte Oberflächen:** Das bedeutet doppelte Pflege; neue Funktionen müssten zweimal gebaut werden.
- **Funktionen einzeln an- und abschalten:** Das ist flexibler, überfordert aber gerade Anfänger mit einer weiteren Einstellungsseite.
- **Automatisch umschalten nach Nutzung:** Das ist überraschend und schwer nachzuvollziehen.

## Konsequenzen

- Jede neue Funktion entscheidet, ob sie in die einfache Ansicht gehört. Die Regel: Was man im Alltag braucht, gehört hinein (Heute, Eintragen, Erinnerungen, Medikamente). Was man auswertet oder einrichtet, gehört in die ausführliche.
- Die Tests legen Konten standardmäßig ausführlich an; die einfache Ansicht hat eigene Tests.
