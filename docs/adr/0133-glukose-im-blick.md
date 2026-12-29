# ADR-0133: Glukose im Blick (Zielgruppe Z11, Diabetes)

- Status: Angenommen, **hinter dem Schalter `KINDLY_GLUCOSE`, ausgeschaltet**
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z11

## Kontext

Menschen mit Diabetes tragen oft einen Glukosesensor. Sie möchten den Verlauf neben Schlaf, Training und Mahlzeiten sehen und den Anteil der Zeit in ihrem eigenen Zielbereich kennen. Eine Sekundäranzeige von CGM-Daten kann selbst ein Medizinprodukt sein. Deshalb bleibt alles ausgeschaltet, bis die MDR-Einordnung anwaltlich geklärt ist.

## Entscheidung

- **Thema `glucose`** („Glukose im Blick“) mit dem Baustein „Glukoseverlauf“ (App `glucose`). Es gibt einen neuen Freigabebereich „Glukose“.
- **Betreiberschalter `KINDLY_GLUCOSE`** (aus):
  - Thema und Baustein werden nirgends angeboten (`MODULE_SWITCHES`, `PACKAGE_SWITCHES`).
  - Die Quellen werden nur mit dem Schalter installiert: LibreView immer, Dexcom nur zusätzlich mit Client-ID.
- **Dexcom (`sources.dexcom`):**
  - Offizielle API v3 mit OAuth 2.0: Einwilligungsseite bei Dexcom; der Worker tauscht den Code und erneuert das Zugriffstoken (zwei Stunden) vor dem Abruf.
  - Abgerufen werden geschätzte Glukosewerte (EGVs) in Fenstern bis 29 Tage, ein Datensatz je Tag nach Gerätezeit.
  - Entwickelt und getestet **nur gegen die Sandbox** (`KINDLY_DEXCOM_BASE_URL`, Voreinstellung `https://sandbox-api.dexcom.com`), mit simulierten Antworten im Test.
  - Für mehr als fünf Nutzer braucht es Dexcoms Prüfung und einen Datenlizenzvertrag (Ben, Abschnitt 4.3).
- **Libre (`sources.libreview`):**
  - Keine inoffizielle Schnittstelle. Der CSV-Export aus LibreView kommt über den Datei-Eingang (ADR-0011); geparst wird im Worker.
  - Deutsche und englische Spalten werden erkannt, mg/dL und mmol/L ebenso.
  - Das Gerät ist die Seriennummer im Export.
- **Tageswerte:** Mittel, niedrigster und höchster Wert (`kindly:glucose.*`). Die Zuordnung ist für alle Quellen gleich (`health/glucose.py`).
- **Eigener Zielbereich:**
  - Die Person oder ihr Diabetesteam trägt ihn ein (`kindly:glucose.target_low/high`). kindly schlägt keinen vor.
  - Die Zeit im Bereich wird beim Anzeigen aus den Werten des Tages gezählt.
- **Anzeige:** 14 Tage, je Tag Glukose neben Schlaf, Trainingsminuten und gegessener Energie. Bogen „Diabetologie“ mit Zielbereich und Laborwerten.
- **Nicht gebaut:** Hinweise zu Insulin, Korrekturen, Warnungen bei niedrigen oder hohen Werten, Vorhersagen.
  - Die Seite sagt das ausdrücklich: „Über die Behandlung entscheidet dein Diabetesteam.“
  - `tests/legal_terms.txt` sperrt Insulin-Empfehlungen und Unterzucker-Warnungen.

## Alternativen

- **LibreLinkUp oder andere inoffizielle Schnittstellen:** verworfen, laut Auftrag.
- **Zeit im Bereich nach Leitlinie (70–180 mg/dL) voreinstellen:** verworfen. Das wäre eine Vorgabe; der Bereich kommt von der Person oder ihrem Team.

## Konsequenzen

- Migrationen: `sharing 0024` (neuer Bereich in der Auswahl).
- Der Bereich „Glukose“ erscheint in der Freigabe-Auswahl, auch wenn das Thema aus ist; ohne Daten ist er leer.
- Vor dem Einschalten braucht es:
  - die anwaltliche MDR-Prüfung (Abschnitt 4.2);
  - für Dexcom das Entwicklerkonto und später den Datenlizenzvertrag (Abschnitt 4.3);
  - eine Ergänzung der DSFA (Dexcom als Empfänger und Quelle).

## Regulatorik

- **Zweckbestimmung:** passt zur Beschreibung: anzeigen, mit dem eigenen Verlauf vergleichen, teilen.
- **Medizinprodukt:** rot bis gelb, offen; deshalb der Schalter (siehe Kontext).
- **Neue Empfänger:** Dexcom (USA bzw. EU-Endpunkt). Für Dexcom ist ein Drittlandbezug zu prüfen; das Verarbeitungsverzeichnis wird beim Einschalten ergänzt.
- **DSFA:** **muss ergänzt werden**, bevor der Schalter eingeschaltet wird.
