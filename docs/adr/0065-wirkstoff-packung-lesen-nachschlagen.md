# ADR-0065: Wirkstoff, Packung lesen und im Internet nachschlagen

- Status: Angenommen (Ben 2026-12-04: Wirkstoff und Name werden gleich geteilt; „der Wirkstoff etc. soll kindly im Internet anhand des Fotos recherchieren und vorschlagen“; „ich glaube es braucht keine KI, eine halbwegs smarte Suche reicht“; „wir nehmen Kagi“)
- Datum: 2026-12-04

## Kontext

Zu Medikamenten und Nahrungsergänzungen gehört der Wirkstoff. Ihn von Hand herauszusuchen ist mühsam. Ein Foto der Packung gibt es seit ADR-0064.

Der Web-Prozess hat bewusst keinen Internetzugang (ADR-0006), nur der Worker. Die Texterkennung Tesseract ist seit ADR-0044 vorhanden.

## Entscheidung

1. **Feld „Wirkstoff“** (optional, verschlüsselt wie der Name). Es steht auf der Karte, im Mitbringbogen, auf der Fachseite und im Notfallpass. Geteilt werden Name und Wirkstoff gleich, ohne Sonderregel.
2. **Packung lesen:** Nach dem Hochladen liest der Worker das Foto mit Tesseract.
   - Sprache Deutsch; der Modus „verstreuter Text“ passt zu Packungen.
   - Die Zeilen werden nach Schriftgröße sortiert, weil der Produktname meist am größten gedruckt ist.
   - Die Zeilen werden verschlüsselt gespeichert. Die Person tippt die richtige an, und sie wird zum Namen.
3. **Nachschlagen mit Kagi:** Der Knopf „Wirkstoff im Internet nachschlagen“ legt einen Auftrag an, der Worker sucht.
   - **Gesendet wird nur Name und Stärke**, so wie die Person sie bestätigt hat, mit dem Zusatz „Wirkstoff“. Kein Foto, nichts über die Person. Der Knopf sagt genau, was gesendet wird.
   - Kagi Search API v1 mit Region Deutschland. Die ersten drei Seiten werden mit „extract“ als bereinigter Text mitgeliefert. kindly lädt selbst keine Seiten.
   - **Keine KI:** kindly sucht in den Treffern nach festen Mustern („Wirkstoff: …“, „Wirkstoffe: …“, „enthält …“) und nimmt, worin die meisten Treffer übereinstimmen. Die Stärke kommt aus den Titeln.
   - Gezeigt wird ein Vorschlag mit den Seiten als Beleg. „Übernehmen“ füllt Wirkstoff und, falls leer, die Stärke. Ohne eindeutigen Fund erscheinen nur die Links.
   - Suchbegriff und Ergebnis werden verschlüsselt gespeichert; der Suchbegriff wird nie protokolliert.
   - Nur `meds/lookup.py` kennt Kagi. Ein anderer Suchanbieter wäre eine kleine Änderung.
4. **Ohne Schlüssel** sagt kindly „Das Nachschlagen ist noch nicht eingerichtet“. `KINDLY_PRODUCT_LOOKUP=false` blendet den Knopf ganz aus.
5. **Warten:** Solange gelesen oder nachgeschlagen wird, lädt die Seite alle 3 Sekunden neu, höchstens 20-mal.

## Den Kagi-Schlüssel eintragen (Ben)

Der Schlüssel liegt nur im Secrets-Volume des Workers. Der Betreiber gibt ihn in einem eigenen Terminal ein, nicht im Gespräch mit einem KI-Assistenten:

```sh
cd ~/projekte/kindly
docker --context kindly-dev compose run --rm --entrypoint sh secrets-init -c \
  'stty -echo; printf "Kagi-Schlüssel: "; read -r k; stty echo; echo; umask 077;
   printf %s "$k" > /run/kindly-secrets/worker/kagi_api_key;
   chown 10001:10001 /run/kindly-secrets/worker/kagi_api_key; chmod 400 /run/kindly-secrets/worker/kagi_api_key'
docker --context kindly-dev compose up -d --force-recreate worker
```

## Alternativen

- **KI mit Websuche:** robuster bei ungewöhnlichen Packungen, aber teurer und weniger nachvollziehbar. Ben: braucht es nicht.
- **Brave Search:** günstiger (etwa 5 $ je 1.000 Suchen). Kagi liefert per „extract“ mehr Text je Treffer und kann Kontoeinstellungen übernehmen. Ben hat Kagi gewählt.
- **Lizenzierte Arzneimittel-Datenbank per PZN:** am genauesten, aber mit laufenden Kosten und Lizenzvertrag. Später für die Kommerzialisierung prüfen.

## Konsequenzen

- **Kosten je Nachschlagen:** etwa 1,2 Cent für die Suche plus 3 × 0,4 Cent für „extract“ (Preise laut Kagi, Dezember 2026).
- **Vor dem Echtbetrieb:** Datenschutzerklärung und Auftragsverarbeitung mit Kagi (USA) klären, und in der Datenschutzerklärung von kindly nennen.
- Der Worker darf Fotos und Aufträge nur lesen, solange sie warten (eigene Richtlinien `worker_pending`), und schreibt nur das Ergebnis.
