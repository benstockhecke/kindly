# ADR-0098: Schichten der Apps

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Eine Architekturdurchsicht (`docs/auftrag-architektur-aufraeumen.md`) hat gezeigt: Die 24 Django-Apps sind nach Themen geschnitten, aber nicht in Schichten geordnet.

- 22 Paare von Apps importieren sich gegenseitig.
- `accounts` importiert 17 andere Apps, vor allem für Export und Löschung.
- `modules` kennt Fach-Apps direkt.

Wer eine App ändert, weiß deshalb nicht, was alles mitbetroffen ist. Neue Funktionen machen das Geflecht dichter. Bens Prioritäten sind: saubere Struktur, gute Weiterentwicklung, Ressourcensparsamkeit.

## Entscheidung

Die Apps stehen in fünf Schichten, die unterste zuerst:

| Schicht | Apps, in dieser Reihenfolge |
|---|---|
| 0 Grundlage | `core` |
| 1 Daten | `contacts`, `sources` (Abruf, Ablage, Synchronisation), `health` (gemeinsames Modell) |
| 2 Auswertung und Erfassung | `analysis`, `documents`, `reminders`, `questionnaires`, die Quellpakete (`sources/<name>/` mit Adapter und Mappern) |
| 3 Fachmodule | `nutrition`, `goals`, `meds`, `mind`, `planner`, `careplan`, `selfcare`, `women`, `visit`, `assistant` |
| 4 Zusammensetzung | `feedback`, `accounts`, `sharing`, `modules`, `home` |

`config` ist nur Verdrahtung (Einstellungen, URLs) und gehört keiner Schicht an.

**Regel:** Eine App importiert nur aus tieferen Schichten oder aus einer App, die in ihrer eigenen Schicht vor ihr steht. Damit sind gegenseitige Importe ausgeschlossen. Importe innerhalb von Funktionen zählen mit, denn sie verstecken die Abhängigkeit nur.

**Nach oben** läuft nichts über Importe, sondern so:

- **Anmeldung:** Eine App meldet ihre Beiträge in `AppConfig.ready()` bei einer Liste in `core` an (`core/contributions.py`). Beispiele sind Export und Löschung der eigenen Daten, Widgets, Menüpunkte, Module, Aufgaben des Workers und Bereiche der Verwaltung. Die tiefere Schicht fragt die Liste ab und kennt die Fach-Apps nicht.
- **Signale:** Bei Ereignissen wie „neue Daten sind da“ sendet die tiefere Schicht ein Django-Signal aus `core`, und die höhere hört zu.

**Abwägungen in Grenzfällen:**

- **`sources` gegenüber den Quellpaketen:** Das Paket `sources` (Abruf, Ablage, Synchronisation, Oberfläche) liegt unter `health`, denn `health` wertet die Rohdaten aus. Die Quellpakete wie `sources/garmin` übersetzen die Rohdaten mit ihren Mappern in das Modell von `health` und liegen deshalb darüber. Gemeinsame Mapper (iCal, Aufgaben) gehören zu einem Quellpaket, nicht in den Kern von `sources`.
- **`feedback` vor `accounts`:** Die Berichte aus der Beta haben eigene Seiten in der Verwaltung. Was jede Verwaltungsseite braucht (Zugriffsprüfung, Änderungshistorie), liegt in `core/administration.py`. Die Verwaltung in `accounts` zeigt die Berichte an.
- **`accounts` liegt oben:** Die App ist die Kontooberfläche und die Verwaltung, die viele Bereiche zusammenführt. Was andere Apps von ihr brauchen, also Kontoarten, Initialen und Einladungen, holen sie über `core` oder über Anmeldung. Das Handeln für jemand anderen (`proxy`) gehört fachlich zu `sharing`.
- **`nutrition` und `assistant`:** Die Ernährung braucht die KI der Person, der Assistent nutzt die Ernährung als Werkzeug. Der Zugang zur KI meldet der Assistent deshalb in `core` an, und die Ernährung fragt ihn dort ab.
- **Die Bereiche der Freigabe** (`sharing.domains`) sind ein Vokabular der Daten, das schon die Datentypen der Quellen benutzen. Sie gehören deshalb in die Datenschicht (`health`).
- **Die Liste der Module** wandert nach `core`. Jede Fach-App meldet ihr Modul selbst an. `modules` ist danach nur noch die Oberfläche zum Ein- und Ausschalten und kennt die Pakete.

**Prüfung:** `tests/test_architecture.py` wertet das Importbild aus und lässt die Testsuite scheitern, wenn eine Schicht nach oben importiert.

- Die Verstöße vom Stand dieses ADR stehen dort als Ausnahmeliste: 38 Paare.
- Die Liste darf nur kürzer werden. Der Test schlägt auch fehl, wenn eine Ausnahme nicht mehr gebraucht wird.

## Konsequenzen

- Wer eine App ändert, sieht an der Schicht, welche Apps betroffen sein können: nur die darüber.
- Eine neue Fach-App meldet sich an, statt dass `accounts`, `home`, `modules` oder `sharing` angepasst werden müssen.
- Anmeldungen sind weniger direkt lesbar als ein Import. Jede Liste in `core/contributions.py` sagt deshalb, wer sich anmeldet und wofür.
- Die Ausnahmeliste wurde in eigenen Schritten abgebaut und ist leer (2026-12-07). Die letzten vier Verstöße saßen im Worker; sie fielen mit der Auftragstabelle weg (ADR-0099).
- Was dafür verschoben oder angemeldet wurde:
  - Notizen-Verschlüsselung nach `core.notes`;
  - Freigabe-Bereiche nach `health.domains`;
  - Wochenrückblick und Einordnung nach `health.review` bzw. `health.assess`;
  - Modul-Liste nach `core.modules` (jede App meldet ihre Module in `blocks.py` an);
  - Themen und Willkommensseite nach `modules`, Vertretung nach `sharing.proxy`;
  - Export, „Heute“-Zeilen, Ordner-Kacheln und „Meine Einträge“ über `core.contributions`;
  - die neuen Daten an die Analyse über `core.signals.data_changed`.
