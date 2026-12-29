# ADR-0117: Fachmodell schärfen

- Status: Angenommen
- Datum: 2026-12-08
- Auftrag: [auftrag-datenarchitektur-2026-12-08.md](../auftrag-datenarchitektur-2026-12-08.md), AP 6 (DA-13, DA-27, DA-28, DA-31 bis DA-33), Entscheidungen E4, E8, E9

## Kontext

Die Einnahme von Medikamenten lag außerhalb des gemeinsamen Modells, entgegen ADR-0049. Die Analyse kannte sie nicht, die Neuberechnung erzeugte sie nicht. Für Fachrollen und Vorschläge gab es mehrere Vokabulare. Migrationen importierten lebenden Code, und welche Policies auf einer Tabelle gelten, war nur in der Datenbank zu sehen.

## Entscheidung

1. **Einnahme ins gemeinsame Modell (DA-13, E4):**
   - Jede Antwort („genommen“, „ausgelassen“) und jede Nebenwirkung mit Stärke wird zusätzlich ein Rohdatensatz der eigenen Einträge (`kindly`, Datenart `med_intake`). Er nennt das Medikament nur über seine uid, nie mit Namen.
   - Eine geänderte Antwort ersetzt ihren Rohdatensatz. Das geschieht unter der Sperre der Antwortzeile (ADR-0112).
   - Der Mapper `kindly/med_intake@1` erzeugt `kindly:med.taken` (1 genommen, 0 ausgelassen; je Tag der Anteil) und `kindly:med.effect_strength` (0–3). Beide stehen im Bereich „Medikamente“, sind also nach Konzept freigebbar.
   - Die Analyse kennt damit das Merkmal `obs:kindly:med.taken`. Ein Zusammenhang „Schlafdauer gegen Einnahme“ lässt sich rechnen, und `remap --all` erzeugt dieselben Werte neu (Test).
   - Vorhandene Antworten macht eine Migration zu Rohdatensätzen. Die Neuberechnung nach dem Deploy übersetzt sie.
   - `meds_medication` bleibt eine eigene Tabelle (Zustand mit verschlüsseltem Freitext). Die Einnahme wird bewusst doppelt gehalten, als Ereignis für die Seiten und als Rohdatensatz für das Modell.
   - **Offen:**
     - Merkmale je Medikament (heute: der Anteil über alle geplanten Einnahmen des Tages; bei einem Medikament ist das „Medikament X genommen“).
     - Die Menopause-Seite rechnet ihren Vorher-nachher-Vergleich noch selbst. Die Umstellung auf die Analyse ist ein eigener Schritt.
2. **„Zustände als Episode“ (DA-30):** entschieden in [ADR-0118](0118-zustaende-als-episode.md), ohne Umbau.
3. **Ein Vokabular für Vorschläge (DA-27):**
   - `core.suggestions` legt Herkunft (selbst, Fachperson, Assistent) und die gemeinsamen Zustände (vorgeschlagen, abgelehnt) fest. Kalender und Behandlungsplan importieren sie von dort.
   - Die Datenbank prüft sie (CHECK, ADR-0114) und beendet verwaiste Vorschläge (ADR-0114).
   - Die tote Abbildung `ROLE_OF_PROFESSION` in `sharing/domains.py` ist entfernt. Die im Adressbuch bleibt die einzige.
   - Eine gemeinsame Liste „Fachrolle“ in `core` (KON-09) ist noch offen; heute gibt es keinen zweiten Nutzer mehr.
4. **Migrationen (DA-28, E9):**
   - Neue Migrationen dieses Auftrags enthalten ihr SQL wörtlich und kopieren kleine Hilfen (Hash, Anzeigename), statt lebenden Code zu importieren. Ausnahme ist die Feldklasse `core.sealed.SealedTextField`: Eine Migration braucht die Klasse eines Feldes.
   - `tests/test_policies_golden.py` vergleicht alle Policies, Trigger und `kindly*`-Funktionen der Daten-DB mit `tests/schema/policies.sql`. Jede Änderung zeigt sich im Review als Änderung dieser Datei.
   - Kein Squash jetzt (E9).
5. **Hinweise DA-31 bis DA-33:**
   - Erledigt: Die IANA-Zone der Person steht in `profile_settings` (ADR-0113).
   - Offen, bei Gelegenheit:
     - DA-31: Uhrzeiten als Text („HH:MM“) mit CHECK auf das Format;
     - DA-32: Import mit `ON CONFLICT`;
     - DA-33: Kleinkram, etwa das unbenutzte Feld `home_layout.news_added` und `import_run.mapping_warnings` anzeigen oder streichen.
   - **E8** bleibt: Messwerte als `double precision`.

## Alternativen

- **Die ganze Medikation als Rohdaten (auch das Medikament):** Das Medikament ist ein Zustand mit Freitext und passt nicht in `observation` (E4).
- **Silo behalten:** Jede Auswertung mit Medikation bliebe Einzelcode (wie die Menopause-Seite heute).

## Konsequenzen

- Freigaben nach Konzept und der Assistent sehen die Einnahme als Werte, wenn der Bereich „Medikamente“ freigegeben ist.
- Wer eine Policy ändert, schreibt die Golden-Datei neu (`KINDLY_WRITE_POLICIES=1`, siehe Kopf des Tests).

## Regulatorik

- **Zweck und Empfänger:** unverändert. Die Einnahme war schon Teil der Medikation (ADR-0049). Sie ist jetzt zusätzlich auswertbar, wie die übrigen eigenen Einträge.
