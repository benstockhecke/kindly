# ADR-0030: Quellenmodule, abschaltbare Datenarten und Reihenfolge der Quellen

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Bei intervals.icu wird jede Quelle als eigenes Modul verwaltet, und man kann je Quelle Datenarten an- und abwählen. Ben regte drei Dinge an:
- eine feste Definition, was ein Quellenmodul ist, damit weitere Quellen einfacher hinzukommen,
- Quellen oder Datenarten abschalten können, wobei die Auswertungen nichts Leeres zeigen sollen („kein CPAP, keine CPAP-Werte“),
- bei gleichen Werten aus mehreren Quellen eine Quelle vorziehen können.

Seit ADR-0005 hatte jede Quelle ein eigenes Paket mit einer festen Schnittstelle für den Abruf (`Adapter`). Die Übersetzung ins gemeinsame Modell lag aber für alle Quellen in einer zentralen Datei (`health/mappers.py`). Es gab auch keine Prüfung, was ein Modul mitbringen muss.

## Entscheidung

### 1. Quellenmodul

Ein Quellenmodul ist ein Paket `sources/<quelle>/` mit:
- `apps.py`: eine `SourceModule`-Konfiguration, die die Adapterklasse nennt. Sie meldet beim Start Adapter und Übersetzungen an.
- dem **Adapter**: Verbinden und Abrufen, dazu die Datenarten. Jede hat eine Beschreibung in Alltagssprache (`description`) und gibt an, welche andere Datenart derselben Quelle sie braucht (`requires`, derzeit bei keiner Datenart nötig).
- `mappers.py`: was die Rohdaten im gemeinsamen Modell bedeuten. Eine Datenart ohne Übersetzung wird gespeichert, aber noch nicht ausgewertet, und die Seite sagt das.

Die Definition steht in `sources/modules.py`. `tests/test_modules.py` prüft jedes installierte Modul dagegen.

**Bewusst zentral bleiben:**
- **Der Wertekatalog:** „Schlafdauer“ ist ein Wert, egal welche Quelle ihn liefert. Sonst ließen sich Quellen nicht vergleichen.
- **Die Analysen:** Sie fragen nie nach einem Modul, nur nach Werten („gibt es AHI-Werte?“). Liefert später ein zweites Gerät AHI, funktioniert alles weiter.

### 2. Datenarten abschalten

- Abschalten heißt **„nicht mehr abrufen“** beziehungsweise bei Dateiquellen „nicht mehr übernehmen“, einschließlich der Originaldateien.
- Gespeichertes bleibt und zählt weiter in den Auswertungen, bis die Person es ausdrücklich löscht. Löschen geht nur bei abgeschalteter Datenart, sonst käme es mit dem nächsten Abruf zurück.
- Beim Löschen gehen die Datensätze, alles daraus Abgeleitete und die Originaldateien dieser Datenart. Der Abruffortschritt beginnt neu, und die Auswertungen rechnen bald neu.
- Wieder eingeschaltet, setzt der Abruf dort fort, wo er stand, beziehungsweise nach einem Löschen von vorn.
- Leere Auswertungen gibt es nicht, weil alle Auswertungen sich nach vorhandenen Werten richten. Als einziger fester Text erwähnte die Seite „Nächte“ immer die CPAP; jetzt nur noch, wenn es CPAP-Daten gibt.

### 3. Reihenfolge der Quellen

- **Grundregel wie bisher:** Labor vor Medizingerät vor Uhr vor App. Bei gleicher Art entschied bisher der Name der Quelle; das war willkürlich.
- **Eigene Reihenfolge je Bereich** (Schlaf, Training, Körper …), nicht je Wert. Sie gilt vor der Grundregel und darf diese auch überstimmen. Stellt sie eine weniger verlässliche Art vor eine verlässlichere, sagt die Seite das mit Begründung.
- **Angeboten wird nur, was zu entscheiden ist:** Bereiche, in denen mindestens zwei Quellen denselben Wert liefern.
- **Gilt überall:** Sie wirkt in „Meine Werte“, Monatskalender, Verlauf, Startseite und Analysen, beim Hauptschlaf der Nacht ebenso.
- **Gilt rückwirkend:** Nach einer Änderung rechnen die Analysen in den nächsten Minuten neu, ohne die übliche Mindestpause.
- Gespeichert in `health_source_priority` (RLS, im Export).

## Alternativen

- **Ein allgemeines Modulsystem für ganz kindly** (Quellen, Analysen, Widgets): Die Bereiche haben fast nichts gemeinsam, und es gibt keine fremden Entwickler. Die einfachen Listen reichen.
- **Abschalten blendet vorhandene Daten aus:** verwirrend, denn die Daten sind da, aber nirgends zu sehen.
- **Reihenfolge je Wert:** bei über hundert Werten nicht pflegbar.
- **Eine einzige Reihenfolge für alles:** zu grob, wenn eine Quelle den Schlaf und eine andere die Schritte besser misst.
- **Werte mehrerer Quellen mitteln:** Zwei Geräte messen oft unterschiedlich, und ein Mittel entspricht keiner echten Messung.

## Begründung

Eine neue Quelle soll ein Paket sein, das man hinzufügt, ohne an anderer Stelle etwas zu ändern. Der Modultest verhindert, dass dabei ein Teil vergessen wird.

Abschalten dient der Datensparsamkeit: Was kindly nicht abruft, liegt auch nicht bei kindly. Dass dabei nichts verloren geht, solange man nicht ausdrücklich löscht, macht das Abschalten gefahrlos.

## Konsequenzen

- Eine neue Quelle braucht ein Paket nach dieser Definition. Ohne Beschreibung je Datenart schlägt der Modultest fehl.
- `requires` ist vorbereitet, aber derzeit leer. Analysen lesen nur das gemeinsame Modell, nie Rohdaten einer Quelle, deshalb gibt es heute keine Abhängigkeiten zwischen Datenarten.
- Die Seite „Nächte“ zeigt weiter alle Quellen einer Nacht nebeneinander. Die Reihenfolge entscheidet nur, welcher Wert in Tageswerten und Analysen zählt.
