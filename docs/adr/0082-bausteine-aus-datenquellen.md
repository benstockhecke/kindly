# ADR-0082: Welche Bausteine die Datenquellen füllen

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben: „Ich möchte irgendwie sehen, welche Bausteine ich über aktuelle Datenquellen nutzen kann, also sowohl in der Ansicht Pakete als auch unter der Sammelansicht mit den Einzelbausteinen.“

Bisher wussten Bausteine nichts über Datenquellen. Die Quellen kennen dagegen ihre Datenarten mit Bereichen (`DataType.domains`: sleep, training, stress, nutrition …).

## Entscheidung

### Bausteine nennen ihre Datenbereiche

- **Neues Feld:** `Module.data` nennt die Bereiche, die ein Baustein aus Quellen zeigt.
  - Schlaf → sleep, CPAP → breathing, Training → training, Ernährung → nutrition, Stress → stress.
  - Ziele und Auswertungen arbeiten mit allen Daten (`ANY`).
- **Zuordnung:** `modules.service.fed_by_sources` gleicht diese Bereiche mit den Datenarten der Quellen ab.
  - Verbundene Quellen der Person zählen als „deine“, die übrigen als „möglich“.
  - Datenarten, die die Person bei einer Quelle abgeschaltet hat, zählen nicht.
  - Die eigenen Einträge (`listed = False`) sind keine Datenquelle und erscheinen nicht.

### Anzeige auf beiden Ansichten

- **Oben auf der Seite:** ein Kasten „Mit deinen Datenquellen (Garmin, Hevy)“ mit den Bausteinen, die diese Quellen füllen.
  - Eingeschaltete erscheinen mit Haken.
  - Ausgeschaltete erscheinen mit Plus und lassen sich mit einem Tippen einschalten.
  - Ohne verbundene Quelle steht dort ein Hinweis mit Link zu den Datenquellen.
- **Am Baustein selbst:** Ben wollte keinen Zusatztext („ich will, dass man das am Objekt selber sieht“). Jeder Baustein, den eine eigene Quelle füllt, trägt deshalb einen kleinen Stecker (Lucide „plug“), in einem Kreis in der Akzentfarbe. Der erste Entwurf mit dem Download-Pfeil wirkte wie „herunterladen“ (Ben). Der Stecker steht jetzt auch im Menü bei „Datenquellen“; der Pfeil bleibt beim Export „Deine Daten“.
  - Das gilt für die Chips der Pakete, die Liste der Einzelbausteine und die Chips im Kasten.
  - Das Symbol nennt die Quellen als Tooltip und für Screenreader („Daten aus deinen Quellen: Garmin, Hevy“).
  - Der Kasten erklärt das Symbol in einem Satz.
  - Quellen, die man verbinden könnte, werden nicht markiert. Das hält die Seite ruhig.
- **Kurze Namen:** Quellen erscheinen mit ihrem kurzen Namen (`short_label`, neu auch „ResMed“).

## Alternativen

- **Zuordnung über die Freigabebereiche (`SHARE_AREAS`):** Sie ist zu grob. Das Schlaftagebuch gehört zum Bereich Schlaf, wird aber von Hand geführt.
- **Zuordnung über die gemappten Werte:** Sie wäre genauer, aber die Mapper sind Funktionen ohne Verzeichnis ihrer Werte. Bereiche reichen für „welche Bausteine“.
- **Zeile mit Text an jeder Paketkarte** („Mit deinen Datenquellen: …“): erste Fassung, auf Bens Wunsch durch das Symbol ersetzt.
- **Filter „nur mit meinen Quellen“:** Er versteckt zu viel, denn die meisten Bausteine leben von eigenen Eingaben. Der Kasten oben zeigt das Gleiche ohne Filter.

## Konsequenzen

- **Neue Bausteine** mit Daten aus Quellen müssen `data` setzen, sonst erscheinen sie nicht im Kasten.
- **Garmin bei Ernährung:** Garmin liefert Trinkmengen (Bereich nutrition) und steht deshalb auch bei „Ernährung“. Das stimmt, ersetzt aber kein Ernährungstagebuch.
