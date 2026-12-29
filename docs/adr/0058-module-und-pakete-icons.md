# ADR-0058: Module und Pakete, Icons

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

kindly hat viele Funktionen, und nicht jeder braucht alle. Ben: Funktionen als Module, Skills als ein Modul (nicht einzeln), Pakete als Hilfe; abgeschaltete Module sollen für Fachleute nicht mehr sichtbar sein, mit einem Hinweis; Fachleute bekommen die Pakete vorgestellt und können sie empfehlen. Ein Einführungs-Assistent bei der Registrierung kommt später.

## Entscheidung

1. **Register** (`modules/registry.py`):
   - **Bereiche** sind Psyche, Körper und Schmerz, Frauengesundheit, Medikamente und Behandlung, Schlaf/Training/Ernährung, Organisieren, Auswerten.
   - **19 Module:** Tagebuch, Skills und Anspannung, Aktivitäten, Krisenplan, Frühwarnzeichen, Fragebögen, Schmerz, Zyklus, Schwangerschaft, Wechseljahre, Medikamente, Plan, Labor, Mitbringbogen/Notfallpass, Schlaf und CPAP, Training, Ernährung, Ziele, Analysen.
   - **11 Pakete**, z. B. Niedergeschlagenheit, Anspannung (DBT), Frauengesundheit, Chronisch krank, Schmerz, Schlaf, Training, Gewicht, Jemanden begleiten, Daten.
   - Jedes Modul nennt Icon, Beschreibung, Abhängigkeiten und die Seiten, die ihm gehören.
   - **Kern ohne Schalter:** Heute, Werte, Kalender, Erinnerungen, Dokumente, Adressbuch, Teilen.
2. **Speicherung** am Konto (`modules`, `modules_chosen`):
   - Neue Konten starten mit dem Paket „Einstieg“ (Tagebuch, Mitbringbogen); die Startseite lädt zum Wählen ein.
   - Bestehende Konten behielten alles.
3. **Schalten** (`modules/service.apply`) zieht nach:
   - die Themen des Tagebuchs, die Frauengesundheit und die Frühwarnzeichen;
   - die Erinnerungen der Module (`module_paused`);
   - die **Freigaben**: Ein Bereich, dessen Module alle aus sind, wandert von `domains` nach `paused_domains` (vom Wächter-Trigger geschützt). Die Datenbank-Regeln lesen nur `domains`, die Fachperson sieht ihn also nicht mehr. Auf ihrer Seite steht, was geteilt war und dass die Person es ausgeschaltet hat. Beim Einschalten kehrt der Bereich zurück.
4. **Seiten abgeschalteter Module** führen zur Modulseite, dort mit „Jetzt einschalten“ (Middleware).
5. **Skills** verlangen beim Einschalten die Bestätigung des Drang-Hinweises (wie ADR-0042).
6. **Fachleute:**
   - eine Seite „Pakete“ mit dem Inhalt jedes Pakets;
   - auf der Seite einer Person „Paket empfehlen“ (eine Aufgabe der Art `package`, gleicher Weg und gleiche Datenbank-Regeln wie Vorschläge);
   - die Person sieht die Empfehlung auf der Modulseite und nimmt sie an.
7. **Icons:**
   - **Lucide** 1.87.0 (ISC, einzelne Icons aus Feather, MIT), 56 Icons als SVG-Sprite in `static/icons/` mit Lizenzdatei, ohne JavaScript;
   - Template-Tag `{% icon "pill" %}`, neben einem Wort für Screenreader unsichtbar;
   - Ben stimmte den Empfehlungen zu („setze alles nach deinen Empfehlungen um“).

## Alternativen

- **Jeder Skill ein Modul:** von Ben abgelehnt; einzelne Skills stellt man im Modul ein.
- **Module in der Datenbank-Regel prüfen** statt Bereiche zu pausieren: Dafür müssten alle Regeln neu geschrieben werden. Das Pausieren nutzt die bestehenden Regeln.

## Konsequenzen

- Die Themenseite der Psyche ist in der Modulseite aufgegangen.
- Der Einführungs-Assistent baut später auf Paketen und Modulen auf.
