# Quellenprüfung: ResMed (AirSense 11 und andere)

Stand: 2026-12-01. Recherche aus öffentlichen Seiten und Strukturanalyse des Kartenformats (AirSense 11).
Legende: **[P]** am Format beobachtet · **[S]** Sekundärquelle · **[I]** eigene Ableitung · **[U]** unklar.

## Kurzfazit

- **Keine API für Privatpersonen.**
  - Die Cloud-Daten (myAir) gibt es nur über ResMeds Partnerprogramm „Data Exchange“ für Firmen im Gesundheitswesen. [S]
  - Inoffizielle Bibliotheken für myAir gibt es. Sie scheitern in der EU an der Bestätigung per E-Mail und liefern ohnehin nur Tageswerte. [S]
- **Kein WLAN am Gerät.**
  - Der AirSense 11 sendet per eingebautem Mobilfunk direkt an ResMed. Bluetooth dient nur zur Kopplung mit der myAir-App. [S]
- **Die SD-Karte ist der beste Weg.** Sie enthält viel mehr als myAir:
  - Atemfluss und Maskendruck 25-mal pro Sekunde;
  - Ereignisse;
  - Leckage, Atemfrequenz und Atemzugvolumen;
  - SpO2, falls ein Oximeter angeschlossen ist;
  - Tageswerte und Einstellungen. [P]
- **Umsetzung:** Upload eines ZIP der Karte, Import im Worker. Siehe [ADR-0011](../adr/0011-datei-eingang.md).

## 1. Aufbau der Karte (AirSense 11) [P]

| Pfad | Inhalt |
|---|---|
| `Identification.json` (+ `.crc`) | Gerät: Produktname, Produktcode, **Seriennummer**, Software-Versionen. Beim AirSense 10 laut Sekundärquellen `Identification.tgt` mit Zeilen `#SRN …`. [S] |
| `SETTINGS/CurrentSettings.json` (+ `.crc`) | Aktuelle Einstellungen: Therapieprofil, EPR, Rampe, Befeuchtung, Schlauch, Maske, Anzeige usw. Dazu `Attributes.AppliedDateTime` (UTC, `…Z`) und `TimeZoneFeature.TimeZoneOffset` (nur ein Offset wie `+01:00`, **keine IANA-Zone**). |
| `STR.edf` | Ein Datensatz je **Therapietag**, ein Tag beginnt um **12:00 Uhr** Ortszeit. Rund 80 Signale, siehe Abschnitt 2. |
| `DATALOG/<Therapietag>/<YYYYMMDD_HHMMSS>_<Art>.edf` | Detaildaten je Sitzung. Der Ordner trägt den Therapietag, die Dateinamen die echte Startzeit. Nach Mitternacht gestartete Abschnitte haben also ein anderes Datum als der Ordner. |

Arten im `DATALOG` und ihre Zusammengehörigkeit:

| Art | Inhalt | Format |
|---|---|---|
| `EVE` | Ereignisse: Obstructive Apnea, Central Apnea, Apnea, Hypopnea, Arousal | EDF+D, nur Annotationen |
| `CSL` | Cheyne-Stokes-Atmung (CSR Start/End) | EDF+D, nur Annotationen |
| `BRP` | Atemfluss (`Flow.40ms`, L/s) und Maskendruck (`Press.40ms`, cmH2O), 25 Hz | EDF, 60-s-Datensätze |
| `PLD` | Alle 2 s: Masken-, Therapie- und EPR-Druck, Leckage, Atemfrequenz, Atemzugvolumen, Atemminutenvolumen, Schnarchen, Flusslimitierung | EDF, 60-s-Datensätze |
| `SA2` | Puls und SpO2 je Sekunde (Werte nur mit Oximeter) | EDF, 60-s-Datensätze |

- **`EVE` und `CSL`** teilen sich **einen Zeitstempel je Therapiesitzung**.
- **`BRP`, `PLD` und `SA2`** teilen sich **einen Zeitstempel je Abschnitt mit aufgesetzter Maske.** Eine Sitzung kann mehrere Abschnitte haben.

Weitere Beobachtungen [P]:
- **Startzeit:** Die Startzeit im EDF-Kopf stimmt bei allen Dateien sekundengenau mit dem Zeitstempel im Dateinamen überein.
- **Prüfsumme:** Jede Datei hat ein Signal `Crc16`. Den Algorithmus kennen wir nicht, wir prüfen es nicht. [U]
- **Größen:** `BRP` hat bis 3,5 MB pro Abschnitt, eine ganze Karte kann über 1 GB haben, als ZIP etwa die Hälfte.
- **Patienten- und Aufzeichnungsfeld** im EDF-Kopf sind belegt (Inhalt nicht angesehen). Wir übernehmen sie nicht in die Datensätze, sie bleiben nur in den Originaldateien.
- **`STR.edf` reicht weniger weit zurück als `DATALOG`.** `DATALOG` kann Tage enthalten, die in `STR.edf` fehlen, und umgekehrt (dafür gibt es leere Tagesordner).
  - Ob das Gerät alte Tage aus `STR.edf` herausrotiert, ist offen. [U]
  - **Folge [I]:** Die Karte regelmäßig hochladen. kindly behält alles, was einmal angekommen ist, auch wenn es später von der Karte verschwindet.
- Auf einer Kopie können auch liegen: `.DS_Store` (macOS) und unvollständige Dateien eines abgebrochenen Kopiervorgangs (`.…edf.XXXXXX`). Beides wird ignoriert.

## 2. `STR.edf` (Tageswerte) [P]

- **Aufbau:** Ein Datensatz von 86 400 s je Tag.
- **`Date`:** Tage seit 1970-01-01, passend zum Kopf.
- **`MaskOn`/`MaskOff`:** je 20 Plätze, Minuten. Unbenutzte Plätze haben den Wert −1, also außerhalb des Digitalbereichs. Bezug: Minuten ab Tagesbeginn (12:00). Die Intervalle liegen zwischen 0 und 1440, und ihre Summe ist genau `Duration`. Der Mapper macht daraus Episoden „CPAP-Nutzung“ ([ADR-0016](../adr/0016-verknuepfung-waehlbare-verfahren.md)).
- **Weitere Signale (Auswahl):**
  - `Duration`, `MaskEvents`;
  - Indizes: `AHI`, `HI`, `AI`, `OAI`, `CAI`, `UAI`, `RIN`, `CSR`;
  - Perzentile: `Leak.50/70/95/Max`, `MaskPress.*`, `TgtIPAP.*`, `TgtEPAP.*`, `RespRate.*`, `TidVol.*`, `MinVent.*`, `SpO2.*`;
  - Klima: `AmbHumidity.50`, `HumTemp.50`, `HTubeTemp.50`;
  - **Einstellungen des Tages** `S.*`: Modus, Drücke, EPR, Rampe, Befeuchtung, Maske, Schlauch.
- **Ungültige Werte:** Digitale Werte außerhalb des Bereichs bedeuten „kein Wert“.

## 3. Was kindly daraus macht (Adapter `resmed`, Version 1)

| Datenart | Quelle | Schlüssel | Inhalt |
|---|---|---|---|
| `daily` | `STR.edf` | Therapietag | alle Signale als physikalische Werte (ungültige = `null`), dazu die Einheiten |
| `sessions` | `EVE` + `CSL` | Zeitstempel | Therapietag, Ereignisse mit Beginn in Sekunden ab Start, Dauer und Art; Cheyne-Stokes-Abschnitte |
| `recordings` | `BRP`/`PLD`/`SA2` | Zeitstempel | Therapietag, Dauer, Signale je Datei (Name, Einheit, Abtastrate). **Die Messwerte selbst nur in den Originaldateien** |
| `settings` | `CurrentSettings.json` | `AppliedDateTime` | unverändert. Jede Änderung der Einstellungen wird ein neuer Datensatz, so entsteht über mehrere Uploads ein Verlauf |
| `device` | `Identification.json`/`.tgt` | `identification` | unverändert |

- **Originaldateien:** Alle Dateien des Formats werden unverändert und verschlüsselt als Originaldatei gespeichert (`raw_file`).
- **Teil-Uploads (2026-12-01):** Es muss nicht die ganze Karte sein.
  - Ein ZIP mit beliebig vielen Tagesordnern reicht, mit oder ohne `DATALOG/` davor. Im Finder einfach die Ordner auswählen und komprimieren.
  - `CurrentSettings.json`, `STR.edf` und `Identification.json` gehen auch einzeln, ohne ZIP. kindly erkennt sie am Inhalt.
  - Alle Dateien landen unter denselben Pfaden wie beim Upload der ganzen Karte. Doppelte erkennt kindly deshalb immer.
  - Geprüft: Einzelne Tagesordner und die Einstellungen allein werden als „schon bekannt“ erkannt.
- **Konto-ID** ist die Seriennummer des Geräts.
  - Sie steht in `Identification.json` und **im Kopf jeder EDF-Datei** (Aufzeichnungsfeld `SRN=…`; [P]). Alle Angaben eines Uploads müssen übereinstimmen, sonst lehnt kindly ihn ab.
  - `CurrentSettings.json` nennt das Gerät nicht. Allein hochgeladen wird es dem bekannten Gerät der Verbindung zugeordnet. Beim allerersten Upload geht das deshalb nicht.
  - **Mehrere Geräte:** Unter „Datenquellen“ → „Geräte“ lassen sich Geräte hinzufügen und entfernen, etwa ein Reisegerät oder ein Ersatzgerät. Uploads von nicht eingetragenen Geräten werden abgelehnt, die Daten der Geräte bleiben getrennt (ADR-0011, Abschnitt 5).
- **Zeit:**
  - Die Karte kennt nur Ortszeit.
  - Beim Upload wählt der Nutzer die Zeitzone des Geräts (Vorgabe Europe/Berlin). Daraus entstehen `occurred_at` (UTC) und `occurred_tz`.
- **Dauer:** Der Import einer Karte mit über 1 GB dauert etwa 80 s.

## 4. Offene Punkte

1. **AirSense 10, AirCurve und S9:** Diese Geräte sind nur mit Sekundärquellen und synthetischen Tests abgedeckt (`Identification.tgt`). Signalnamen können abweichen. Der Adapter liest die Signale aus dem Kopf und speichert alles, was er findet.
2. **Auswertung der Messreihen** (Atemfluss, Leckage usw.) gehört zu Baustein 2. Der Mapper liest dafür die Originaldateien. Der EDF-Leser (`sources/edf.py`) kann das bereits.
3. ~~Gerätewechsel, mehrere Geräte~~: Geräteliste (ADR-0011, Abschnitt 5).
4. **Prüfsummen** (`Crc16`, `.crc`) auswerten, sobald der Algorithmus klar ist.
5. **Rechtlich:** ResMeds Bedingungen betreffen die Cloud, nicht die eigene SD-Karte. Für eine Kommerzialisierung ist das trotzdem zu prüfen, ebenso die Einordnung als Medizinprodukt-Daten.

## Quellen

- ResMed Data Exchange: https://www.resmed.com/en-us/?p=3458
- AirSense 11 Datenblatt (VitalAire): https://vitalaire.de/sites/default/files/2024-11/AirSense_11_Autoset_Datenblatt.pdf
- AirSense 11 Bedienungsanleitung DE (Linde): https://www.linde-healthcare-elementar.de/wcsstore/DE_Homecare_Store/Attachment/manuals/398115_airsense11_user-guide_de_multi.pdf
- Kartenaufbau (Sekundär): https://cpapclarity.com/learn/resmed-airsense-11-data, https://aerivue.app/cpap-data/sd-card, https://www.apneaboard.com/wiki/index.php?title=S9_Data_Format
- EDF+-Spezifikation: https://edfplus.info/specs/edfplus.html
- Inoffiziell (nicht genutzt): https://github.com/prestomation/resmed_myair_sensors, https://pypi.org/project/myair-py/
