# ADR-0132: Sucht mit Beratungsstelle (Zielgruppe Z10)

- Status: Angenommen, **hinter dem Schalter `KINDLY_RECOVERY`, ausgeschaltet**
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z10

## Kontext

Menschen in Begleitung einer Suchtberatung profitieren davon, Konsum und Verlangen festzuhalten und einen Plan für riskante Momente zu haben. Die Daten sind besonders heikel. Ein Selbstmarketing-Einstieg könnte Menschen ohne Begleitung allein lassen.

## Entscheidung

- **Thema `recovery`** („Mit der Suchtberatung“) mit dem Baustein „Mein Weg“ (App `recovery`).
- **Betreiberschalter `KINDLY_RECOVERY`** (aus): Thema und Baustein werden nirgends angeboten, auch nicht per Link. Ein schon eingeschalteter Baustein ist wieder aus, solange der Schalter aus ist (`core.modules.MODULE_SWITCHES`).
- **Nur gemeinsam mit einer Beratung:**
  - Einschalten lässt sich der Baustein nur, solange die Person eine aktive Konto-Freigabe an ein geprüftes Fachkonto der neuen Berufsart **„Suchtberatung“** hat. Die Berufsart gehört zur Berufsprüfung (R-12).
  - Die Bedingung prüft die App `sharing` (`core.modules.MODULE_CONDITIONS`). Sie greift für jeden Weg des Einschaltens, auch für das Paket, das die Beratung über den Plan empfiehlt.
  - Es gibt keine öffentliche Seite und keinen Einstieg über `/start/`.
- **Tageseintrag:**
  - Verlangen 0–5 mit einem Tippen, über die vorhandene geschützte Frage „Drang zu Alkohol oder Drogen“. Sie liegt im eigenen Freigabebereich „Drang und Selbstverletzung“ und wird als eigener Moment gespeichert, damit der Tagesrückblick der Person nicht überschrieben wird.
  - Konsum heute ja/nein (`kindly:recovery.used`, Bereich „Genussmittel“).
  - Getränke über das Getränke-Tagebuch aus Z2.
- **Plan für riskante Momente**, nach dem Muster des Krisenplans (ADR-0042):
  - Warnzeichen, riskante Situationen, was stattdessen hilft, wen ich anrufen kann, die ersten Schritte nach einem Ausrutscher.
  - Verschlüsselt (`mind_settings.relapse`), nie geteilt, im Datenexport enthalten.
- **Bogen „Beratung“** (aus Z2) gilt auch für dieses Thema.
- **Keine Rückfall-Vorhersage**, keine Bewertung. Die Seite sagt: „Ein Ausrutscher gehört zu vielen Wegen.“

## Alternativen

- **Ein offenes Thema wie „Weniger Alkohol“:** verworfen. Das ist der Auftrag; Selbstmarketing ist ausgeschlossen.
- **Der Plan als Teil des Krisenplans:** verworfen. Die Inhalte unterscheiden sich, und der Krisenplan bleibt für Krisen.

## Konsequenzen

- Migrationen: `accounts 0027` (Berufsart), `mind 0004` (Feld `relapse`).
- Neu im Kern: `MODULE_SWITCHES`, `MODULE_CONDITIONS` und `allowed_for` regeln alle Wege des Einschaltens.
- Vor dem Einschalten des Schalters braucht es die Datenschutz-Folgenabschätzung und die Rechtsprüfung (Abschnitt 4.2).

## Regulatorik

- **Zweckbestimmung:** passt: sammeln, planen, teilen mit der Beratung.
- **Medizinprodukt:** gelb, deshalb der Schalter. Begleitung in einer Suchtbehandlung liegt nahe an einer therapeutischen Zweckbestimmung; es gibt keine Vorhersage und keine Steuerung.
- **Neue Empfänger:** nur die Beratungsstelle, die die Person selbst freigibt.
- **DSFA:** **Muss ergänzt werden**, bevor der Schalter eingeschaltet wird: Suchtdaten, Folgen einer ungewollten Offenlegung, Beratung als Empfänger.
