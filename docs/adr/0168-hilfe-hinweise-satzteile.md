# ADR-0168: Hilfe zur Seite, weniger Hinweise, Satzteile der Zusammenhänge

- Status: Angenommen
- Datum: 2026-12-12

## Kontext

Ben am 2026-12-12:

- „Diese ganzen Hinweise auf Krisentelefon und so will ich erst einmal nicht haben. Der Hilfebutton soll eine Hilfe zu der aktuell geöffneten Seite/Ansicht öffnen … ganz grob, kurze Erläuterungen.“
- „Außerdem möchte ich die vielen Hinweise zum besonderen Schutz der Daten entfernen. Diese führen eher zu Verunsicherung.“
- Texte der Zusammenhänge „ergeben (aufgrund des Namens eines Wertes) grammatikalisch und inhaltlich keinen Sinn“. Sein Vorschlag: Für „Wert A höher → Wert B niedriger“ liegt je Wert ein korrekter Text vor. Nach der Kritik daran hat er den Mittelweg gewählt.

## Entscheidung

1. **Krisenhinweise hinter einem Schalter**, `KINDLY_CRISIS_HINTS`, standardmäßig aus.
   - Aus sind: Krisenhilfe im Kopf, Krisennummern unter „Mehr“, auf der Offline-Seite und bei den Nachrichten, Hinweis nach auffälligen Tagebuch- oder Fragebogenantworten.
   - Es bleiben: der Krisenplan als Funktion, die Notrufnummern im Impressum, die Antwort des Assistenten bei einer akuten Krise (ADR-0144).
2. **„Hilfe“ im Kopf ist die Hilfe zur Seite** (`modules/help.py`): ein kurzer Text je Ort und Reiter der Navigation (ADR-0167), sonst ein allgemeiner.
3. **Keine beruhigenden Datenschutz-Randbemerkungen** mehr auf den Seiten. Weg sind etwa „Nur du siehst es“, „verschlüsselt gespeichert“, „Wir verkaufen keine Daten“, „Servern in Deutschland“ und „Der Schlüssel wird sofort verschlüsselt“. Es bleiben:
   - Einwilligung, Datenschutzerklärung, Verwaltung;
   - die Übermittlung an den Anbieter des Assistenten (Teil der Einwilligung);
   - was eine Entscheidung betrifft, etwa dass ein Passwort gespeichert werden muss, wer bei einer Freigabe was sieht, die Abmeldung nach zwei Minuten;
   - die öffentlichen Seiten vor der Anmeldung.
4. **Satzteile der Zusammenhänge** (`analysis/wording.py`), nur für Deutsch. Jeder Wert hat vier Satzteile: Wenn-Teil höher/niedriger, Folge-Teil höher/niedriger. Ein Satz ist „Wenn [Wenn-Teil von A], [Folge-Teil von B]: an etwa N von 100 solchen Tagen.“
   - **Nach Regel:** aus dem Namen im Satz (mit Artikel, ohne eigene Zeitangabe; Zählwerte als „die Zahl der …“), der Zahl (Einzahl/Mehrzahl) und dem Paar der Vergleichswörter:
     - höher/niedriger;
     - länger/kürzer;
     - später/früher;
     - stärker/schwächer für Empfundenes;
     - größer/kleiner;
     - je Wert festgelegt (`DIRECTION`).
   - **Von Hand** (`OVERRIDE`, 30 Werte), wo die Regel schlecht klingt: Ja/Nein-Werte, Uhrzeiten, Zählwerte wie Schritte, Luftdruckänderung, Schicht.
   - **Zum Gegenlesen:** `docs/zusammenhaenge-texte.md`, erzeugt mit `python manage.py wording_table`.
   - Werte, die sich gemeinsam bewegen, und die Zahlenzeile nutzen die Namen mit Artikel. Selbst definierte Bausteine heißen „der Wert ‚…‘“. Eine andere Sprache behält die Vorlagen.
5. **Selten gemessene Werte** (Labor, Hautfalten, Körpergröße, Zielbereiche, eigene Pulsgrenze) bilden keine Tageszusammenhänge mehr (`pairs.SPARSE`; Rezept „discover“ Version 13).

## Alternativen

- **Je Wert alle Satzteile von Hand, Du/Sie getrennt:** rund 2.300 Texte, keine Lösung für später definierte Bausteine und für zusammengefasste Werte (siehe Kritik im Gespräch).
- **Ein Name je Wert plus allgemeine Regeln** (der erste Versuch): zu viele holprige Sätze bei Ja/Nein-Werten, Uhrzeiten und Zählwerten.

## Konsequenzen

- **Neue Werte** brauchen einen Eintrag in `SUBJECT`, sonst schlägt `tests/test_wording.py` fehl. Nach Änderungen die Liste in `docs/` neu erzeugen.
- **Krisenhinweise zurückholen:** `KINDLY_CRISIS_HINTS=1`. Die Tests prüfen beide Zustände.

## Regulatorik

- Zweckbestimmung unverändert, kein Medizinprodukt (grün).
- Die Krisenhinweise waren eine freiwillige Hilfe, keine Pflichtangabe. Die Notrufnummern stehen weiter im Impressum.
