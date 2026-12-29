# ADR-0162: React-App, Django als API, PWA und eine Architektur für kleine Kontexte

- Status: Angenommen; Abschnitt 3 („Keine Eingaben ohne Netz“) ersetzt durch [ADR-0163](0163-offline-mit-passkey.md)
- Datum: 2026-12-11
- Entschieden von Ben am 2026-12-11: „Setze den (kompletten) Wechsel (React als Single-Page-App mit Vite, Django als API, dazu eine echte PWA) so um, wie von Dir empfohlen und berücksichtige alle soeben besprochenen Punkte. Entscheide selber.“

## Kontext

kindly besteht aus rund 200 Seiten, die der Server baut. Ben will drei Dinge:

1. **Ein flüssiges Erlebnis:** Seitenwechsel ohne Neuladen, später Eintragen ohne Netz und Begleit-Apps für Apple Health und Health Connect.
2. **Eine Architektur für kleine Kontexte:** Eine LLM soll eine Änderung mit wenigen, klar benannten Dateien erledigen können. Was sie dafür lesen muss, soll klein bleiben.
3. **Standards als Werkzeug:** Stil und typische Fehler prüft ein Programm, nicht ein Mensch.

Der Aufwand spielt nach Bens Aussage keine Rolle, solange die Arbeit mit einer LLM zu erledigen ist.

## Entscheidung

### 1. Zielbild

- **Ein Server wie bisher:** Django bleibt der einzige Server. Er liefert Anmeldung, Rechte, Daten (API) und die Hülle der App.
- **Die Oberfläche:** eine React-App (TypeScript, Vite) unter `frontend/`. Sie läuft im Browser und holt ihre Daten über `/api/v1/`.
- **Kein Next.js, kein zweiter Server:** kindly liegt hinter einer Anmeldung, Server-Rendering bringt nichts. Ein zweiter Server würde Anmeldung, zweiten Faktor und Rechte verdoppeln.
- **PWA:** Manifest und Service Worker. Die App ist installierbar, ihr Programm liegt im Gerät, ohne Netz erscheint eine Offline-Seite. Der Service Worker ist selbst geschrieben (rund 30 Zeilen in `frontend/vite.config.ts`), ohne Workbox: Er hält nur die Dateien des Programms und die Offline-Seite.

### 2. Sicherheit: was sich nicht ändert

- **Anmeldung:** die Django-Sitzung als Cookie auf derselben Adresse. Keine Tokens im Browser. Schreibende Aufrufe tragen den CSRF-Wert im Kopf `X-CSRFToken`.
- **Rechte:** Jede API-Anfrage läuft durch dieselbe Middleware wie eine Seite (zweiter Faktor, Einwilligung, Rollenwechsel, Personenkontext). Die Datenbank prüft weiter jede Zeile (Row-Level Security).
- **Die Hülle der App** liefert Django nur an angemeldete Konten, die die Seite sehen dürfen. Die Adressen der umgezogenen Seiten bleiben dieselben.
- **CSP:** unverändert streng, keine Inline-Skripte und keine Inline-Stile. Neu ist nur `manifest-src 'self'`.
- **Gesundheitsdaten im Browser:**
  - Sie liegen nur im Arbeitsspeicher der Seite. Nie in `localStorage`, `sessionStorage` oder im Cache des Service Workers.
  - Der Service Worker speichert das Programm und die Offline-Seite, keine Antwort der API.
  - Einzige spätere Ausnahme: eigene, noch nicht gesendete Eingaben in einer Warteschlange. Sie wird beim Abmelden und beim Rollenwechsel geleert. Die Warteschlange bekommt eine eigene ADR, bevor sie gebaut wird.
- **Bleibt bei Django-Seiten:** Anmeldung, Registrierung, zweiter Faktor, Einwilligung, die Verwaltung, die Gastansicht per Link, die öffentlichen und rechtlichen Seiten. Sie brauchen kein App-Gefühl und sind als Server-Seiten am sichersten.

### 3. Der Vertrag zwischen Server und Oberfläche

- **API mit Django Ninja:** Jede Django-App bekommt eine `api.py` mit typisierten Ein- und Ausgaben. `config/api.py` hängt sie zusammen.
- **OpenAPI als Vertrag:** `shared/openapi.json` wird aus dem Code erzeugt und liegt im Repository. Ein Test schlägt fehl, wenn Code und Datei auseinanderlaufen.
- **Typen im Frontend:** `frontend/src/api/schema.d.ts` wird aus dem Vertrag erzeugt. Wer die Oberfläche ändert, liest den Vertrag, nicht den Server-Code.
- **Zahlen und Zeiten:** Die API liefert Rohwerte (Zahlen, ISO-Zeiten mit Zone) und die Zeitzone der Person. Formatiert wird im Browser in der Sprache der Person.
- **Aussagen des Produkts** (Nachtrag 2026-12-11): Bewertungen und ihre Zahlen als Text („in deinem üblichen Bereich“, „7 h 12 min“, Hinweis zur Leitlinie) kommen fertig vom Server, in Sprache und Anrede der Person. Sie stehen so an einer Stelle (`health.assess`) und können in der App nicht abweichen. Roh kommt, was die App selbst zeichnet (Kurven, Bänder).

### 4. Aufbau für kleine Kontexte

- **Ein Ordner je Funktion**, im Server wie in der Oberfläche:

  ```
  src/<app>/                      models.py · service.py · api.py · CLAUDE.md
  frontend/src/features/<name>/   Seiten · Bausteine · messages.ts · *.test.tsx · CLAUDE.md
  frontend/src/ui/                gemeinsame Bausteine (Designsystem)
  frontend/src/app/               Hülle, Navigation, Router
  frontend/src/api/               Client und erzeugte Typen
  shared/openapi.json             der Vertrag
  ```

- **`src/` bleibt `src/`:** Ein Umzug nach `backend/` würde jede Pfadangabe in Docker, CI und Deploy ändern, ohne Gewinn für den Kontext.
- **Eine `CLAUDE.md` je Ordner:** Zweck, Regeln, Einstieg, Testbefehl, höchstens eine Bildschirmseite. Sie entsteht mit dem Umzug der Funktion.
- **Regeln als Tests** statt als Prosa:
  - keine Datei der Oberfläche über 400 Zeilen;
  - eine Funktion importiert keine andere Funktion, nur `ui/`, `api/` und `app/`;
  - kein Zugriff auf `localStorage`, `sessionStorage` oder `indexedDB` außerhalb von `app/storage`;
  - kein `style`-Attribut im HTML der Hülle;
  - jeder Text hat eine deutsche Fassung, und wo sie anredet, auch eine in der Sie-Form;
  - der Vertrag stimmt mit dem Code überein.
- **Texte je Funktion:** `messages.ts` im Ordner der Funktion, Du und Sie als Varianten desselben Eintrags. Die großen Kataloge der Server-Seiten schrumpfen mit jedem Umzug.
- **Designsystem:** Farben, Abstände und Schrift stehen als Variablen an einer Stelle (`ui/tokens.css`), übernommen aus `kindly.css`. Jeder Baustein bringt sein eigenes Stylesheet mit.

### 5. Werkzeuge und Standards

- **Python:** Ruff als Linter und Formatierer (PEP 8, Pyflakes, Importe, bugbear, Django- und Sicherheitsregeln), Zeilenlänge 120. Typprüfung mit mypy und django-stubs, streng für `api.py` und neue Module, der Rest schrittweise.
- **TypeScript:** `strict`, Biome als Linter und Formatierer.
- **Tests:**
  - Server: pytest wie bisher. Die Tests der umgezogenen Seiten prüfen die API statt des HTML.
  - Oberfläche: Vitest und Testing Library je Funktion, in Sekunden.
  - Ganze Abläufe und Barrierefreiheit: Playwright und axe gegen den laufenden Stack.

### 6. Umstieg

- **Zwei Stufen für die Hülle:**
  - Stufe 1: React füllt den Inhaltsbereich. Kopf, Menü, Assistent, „Fehler melden“ und die Sitzungswarnung kommen weiter aus `base.html`. So geht beim Umzug nichts verloren.
  - Stufe 2: Wenn alle Seiten umgezogen sind, zieht auch der Kopf in die App.
  - In Stufe 1 wechselt die App nur innerhalb eines Rahmens (`frame`) ohne Neuladen. Ein Rahmen ist eine Gruppe von Seiten mit denselben, vom Server gebauten Reitern.
- **Sitzung:** Jede Antwort der API trägt die verbleibende Sitzungszeit (`X-Session-Left`). Die Sitzungswarnung richtet sich danach.
- **Nebeneinander:** Alte und neue Seiten laufen unter denselben Adressen. Ein Link von einer neuen auf eine alte Seite lädt normal, umgekehrt ebenso.
- **Speichern über die API** (Nachtrag 2026-12-11): Ein schreibender Aufruf nutzt dieselbe Funktion wie das bisherige Formular und gibt zurück, was sie der Person sagt (`core/said.py`: „Gespeichert.“, ein unplausibler Wert, der Hinweis auf Hilfe). Die App prüft Eingaben nicht selbst. Aufgegeben wird damit: Meldungen sind Text des Servers, nicht Schlüssel, die die App übersetzt.
- **Diagramme** (Nachtrag 2026-12-11): Die Diagramm-Bibliothek der Seite (`chartkit.js`, `boardcharts.js`, rund 1.500 Zeilen) zeichnet weiter alle Diagramme der Auswertungen, auch in der App: Die Hülle lädt sie für Seiten mit Diagrammen, die App ruft sie auf (`ui/Chart.tsx`). So gibt es während des Umzugs nur einen Code, der zeichnet. Portiert wird sie, wenn die Seiten der Auswertungen umziehen. Aufgegeben wird damit: Bis dahin ist dieser Teil nicht typisiert und nicht in React.
- **Ausnahme Startseite** (Nachtrag 2026-12-11): Sie besteht aus rund 40 Widget-Arten und kann nicht in einem Schritt umziehen. Die neue Fassung wächst unter `/start/next/`, Art für Art; ein noch nicht umgezogenes Widget sagt das an seinem Platz. `/` wechselt erst, wenn alle Arten und das Anpassen der Seite umgezogen sind. Aufgegeben wird damit: Bis dahin gibt es die Startseite zweimal. Am 2026-12-11 umgestellt: `/` ist für persönliche Konten die App; Fachkonten bekommen dort weiter die Seite des Servers, bis „Teilen und Fachansicht“ umzieht.
- **Je Funktion ein Schritt:**
  1. API mit Tests;
  2. Seite in React mit Tests;
  3. Adresse auf die Hülle umstellen;
  4. alte Ansicht und Vorlage löschen;
  5. `CLAUDE.md` schreiben.
- **Reihenfolge:**
  1. Fundament: API, Hülle, Navigation, PWA, Regeln, Werkzeuge.
  2. Nachtverlauf als erste Seite, weil sie am meisten Interaktion hat.
  3. Startseite, Eintragen, Meine Daten.
  4. Themen, Plan, Auswertungen.
  5. Teilen und Fachansicht.
  6. Einstellungen.
- **Abschluss:** Wenn keine Seite des Nutzerbereichs mehr aus einer Vorlage kommt, entfallen `base.html` für diesen Bereich, die zugehörigen Skripte in `static/js/` und der Großteil von `kindly.css`.

## Neue Abhängigkeiten (alle permissiv)

| Paket | Lizenz | Wofür |
|---|---|---|
| django-ninja, pydantic | MIT | typisierte API, OpenAPI |
| ruff | MIT | Linter und Formatierer |
| mypy, django-stubs | MIT | Typprüfung |
| react, react-dom | MIT | Oberfläche |
| vite, @vitejs/plugin-react | MIT | Build |
| typescript | Apache-2.0 | Typen |
| @tanstack/react-router, @tanstack/react-query | MIT | Adressen, Daten |
| openapi-typescript, openapi-fetch | MIT | Typen und Client aus dem Vertrag |
| vitest, @testing-library/react, jsdom | MIT | Tests (brauchen Node 22) |
| @biomejs/biome | MIT oder Apache-2.0 | Linter und Formatierer |

## Alternativen

- **Django mit htmx:** kleiner Umbau, aber kein Offline, keine gemeinsame Basis mit späteren Begleit-Apps.
- **Next.js, React Router 7, Nuxt, SvelteKit als Server:** ein zweiter Server vor Gesundheitsdaten, ohne Nutzen hinter einer Anmeldung.
- **Inertia.js:** kein eigener Vertrag. Die Begleit-Apps bräuchten später trotzdem eine API.
- **Svelte oder Vue:** schlanker, aber ohne den Weg zu React Native und mit weniger barrierefreien Bausteinen.

## Was aufgegeben wird

- **Ohne JavaScript geht der Nutzerbereich nicht mehr.** Anmeldung, Verwaltung, Gastansicht und rechtliche Seiten gehen weiter ohne.
- **Der Code der Oberfläche ist für Ben schwerer selbst zu lesen.** Tests, Typen und die Regeln oben tragen die Prüfung.
- **Barrierefreiheit muss aktiv gepflegt werden:** Fokus und Ansage beim Seitenwechsel, Formulare, Tastatur. Die Hülle kümmert sich um Fokus und Ansage; axe prüft je Seite.
- **Während des Umstiegs gibt es zwei Welten.**

## Regulatorik

- **Zweckbestimmung und MDR:** keine Änderung. Was eine Seite zeigt und rechnet, ändert der Umzug nicht.
- **Datenschutz:** keine neuen Empfänger. Neu ist Speicher im Gerät, aber nur für das Programm der App. In der Datenschutzerklärung wird das als technisch notwendiger Speicher genannt, sobald die erste Seite umgezogen ist.
- **DSFA:** Sie bekommt das Risiko „Daten im Browser“ mit den Maßnahmen aus Abschnitt 2.

## Nachtrag 2026-12-11: Druckdokumente kommen fertig vom Server

**Frage:** Der Mitbringbogen (ADR-0052) besteht aus vielen Vorlagen des Servers, je Fachbereich eigene; dieselben Vorlagen zeigen Teile davon in der Freigabe-Ansicht (Fachleute) und drucken ihn. Soll die App ihn aus typisierten Daten nachbauen?

**Entscheidung:** Nein. Ein Druckdokument kommt als fertiges HTML aus den Vorlagen des Servers (`GET /api/v1/visit/report`: Feld `document`). Die App wählt Fassung und Zeitraum, hält die Fragen der Person und druckt; den Bogen zeigt sie nur an.

**Warum:** Ein Dokument, das an Ärztinnen geht, darf es nur einmal geben. Zwei Fassungen (Server für Freigabe und Druck, App für die Person) würden auseinanderlaufen. Es ist dieselbe Regel wie beim ersten Nachtrag (Aussagen des Produkts kommen fertig), auf ein ganzes Dokument angewandt.

**Was man dafür aufgibt:** Der Bogen ist für die App undurchsichtig (keine Typen, keine Regeln als Test in `frontend/`); geprüft wird er weiter in den Server-Tests. Was die Person getippt hat, escaped die Vorlage; die App fügt das HTML ungeprüft ein, deshalb darf dieses Feld nur aus Vorlagen des Servers kommen, nie aus zusammengesetzten Zeichenketten.

**Gilt auch für:** die Hilfe-Zeile (Telefonseelsorge, Krisenplan) bei Fragebögen und im Plan.


## Nachtrag 2026-12-12: Was eine Auswertung sagt, kommt fertig vom Server

**Frage:** Die Seiten der Auswertungen bestehen fast nur aus Sätzen mit festem Vorbehalt („Wenn … höher als sonst war, war … öfter …: an etwa 62 von 100 solchen Tagen. Das heißt nur, dass beides zusammen auftrat …“), mit Mehrzahlformen, Zahlenformaten und kleinen Zeichnungen (Punktdiagramm der Drittel, Mini-Linien). Dieselben Sätze stehen auf der Startseite. Soll die App sie aus Zahlen nachbauen?

**Entscheidung:** Nein. Sätze und kleine Zeichnungen eines Befunds kommen als fertiges HTML aus den Vorlagen der Auswertungen (`src/analysis/templates/analysis/_*.html`): Karte eines Zusammenhangs, eines Musters, eines Trends, der Text eines Ergebnisses, „Über diese Analyse“, Energie und Gewicht. Typisiert kommt, was die App selbst baut oder womit sie etwas tut: Tabs, Methoden, Empfehlungen, Formularfelder, die Daten der Diagramme, Adressen.

**Warum:** Es ist die Regel des ersten Nachtrags, auf Befunde angewandt. Ein Befund ist eine Hypothese; sein Wortlaut und sein Vorbehalt sind geprüft und dürfen nicht auf zwei Seiten verschieden lauten.

**Was man dafür aufgibt:** Diese Teile sind für die App undurchsichtig und werden weiter in den Server-Tests geprüft. Links darin gehen über einen Klick-Fänger der Funktion (`features/analysis/Frame.tsx: useInFrame`) ohne Neuladen weiter. Das HTML darf nur aus Vorlagen kommen, nie aus zusammengesetzten Zeichenketten.

**Diagramm-Bibliothek:** Der Nachtrag vom 2026-12-11 sagte, sie werde portiert, wenn die Seiten der Auswertungen umziehen. Das wird getrennt: Erst ziehen die Seiten um und rufen die Bibliothek weiter auf; die Portierung nach TypeScript ist ein eigener Schritt in Stufe 2, mit Bildvergleich vorher/nachher. Grund: rund 1.500 Zeilen Zeichencode ohne Bildtests in einem Zug mit den Seiten umzuschreiben, wäre das größte Fehlerrisiko des Umzugs.

## Nachtrag 2026-12-12: Formulare, deren Felder der Server bestimmt, und frische Anmeldung an der API

**Frage:** Einige Formulare hängen an Regeln des Servers: Eine Freigabe hat je nach Beziehung andere Felder (Vollmacht nur für Angehörige, nur Link für Nahestehende), das Profil je nach Kontoart. Dazu verlangen Freigaben, Export und Löschen eine frisch bestätigte Anmeldung. Soll die App diese Formulare und Regeln nachbauen?

**Entscheidung:**

1. **Solche Formulare bleiben Django-Formulare.** Der Server beschreibt sie für die App (`core/formdesc.py`: Felder mit Name, Beschriftung, Art, Auswahl, Wert, Hilfe, Fehlern), die App zeigt sie (`frontend/src/ui/ServerForm.tsx`), ordnet sie an und schickt die Werte zurück. Sie prüft nichts selbst. Formulare mit festen Feldern (Tagebuch, Medikament, Kalender) bleiben typisierte Aufrufe wie bisher.
2. **Frische Anmeldung gilt an der API wie an der Seite.** Die Hülle solcher Seiten verlangt sie wie die alte Seite (`reauthentication_required`); jeder zugehörige Aufruf prüft sie selbst (`core.reauth.fresh_for_api`) und antwortet sonst mit 401. Die App lädt dann die Seite neu, und dort fragt der Server nach dem Passwort. Vom abgewiesenen Aufruf bleibt nichts gespeichert.
3. **Was nur einmal gezeigt wird, gibt die API nur einmal heraus:** Link und Zugangscode einer Freigabe (`GET /api/v1/sharing/link`), wie zuvor die Seite.

**Warum:** Wer welche Felder sieht und was gültig ist, ist bei Freigaben eine Datenschutzregel (nichts vorab angehakt, Vollmacht nur für Angehörige). Sie darf nur an einer Stelle stehen, und das ist der Server. Die frische Anmeldung schützt vor einem offen gelassenen Gerät; sie nur an der Seite zu prüfen, ließe die API offen.

**Was man dafür aufgibt:** Die Felder dieser Formulare sind im Vertrag nicht einzeln typisiert (ein Feld ist ein Feld); die App kann ein Feld nur am Namen erkennen, wenn sie es besonders anordnet. Nach einer abgelaufenen Bestätigung geht die Eingabe im Formular verloren, wie bisher.

## Nachtrag 2026-12-12: Die Kontoseiten unter „Einstellungen“ bleiben Seiten des Servers

**Frage:** Die Reihenfolge des Umstiegs nennt als letzten Punkt „Einstellungen“ (Profil, Benachrichtigungen, Sicherheitsprotokoll, Daten herunterladen, Konto löschen, Rolle wechseln). Sollen sie in die App umziehen?

**Entscheidung:** Nein. Sie bleiben Django-Seiten, wie die Seiten für E-Mail, Passwort, zweiten Faktor und Sitzungen, mit denen sie sich die Navigation „Einstellungen“ teilen. Punkt 6 der Reihenfolge entfällt.

**Warum:**

1. **Sie gehören nicht nur zum Nutzerbereich.** Verwaltungs- und Fachkonten nutzen dieselben Seiten. Was diese Konten erreichen, ist eine Liste erlaubter Seiten (ADR-0141, `accounts/middleware.py`); die API gehört bewusst nicht dazu. Ein Umzug hieße, die API für Verwaltungskonten zu öffnen: eine Aufweichung dieser Grenze ohne Nutzen.
2. **Es sind Sicherheitsabläufe:** frische Anmeldung, Export, Löschen, Rollenwechsel, Abmelden auf allen Geräten. ADR-0162 lässt solche Seiten ausdrücklich beim Server („am sichersten“).
3. **Die Hälfte bliebe ohnehin:** E-Mail, Passwort, zweiter Faktor und Sitzungen sind Seiten von allauth. Eine Navigation, die zwischen App und Server wechselt, wäre schlechter als eine einheitliche.
4. **Kein Gewinn an Bedienung:** Es sind selten besuchte Formulare ohne Interaktion.

**Was man dafür aufgibt:** `base.html` und die Formular-Stile von `kindly.css` bleiben auch nach Stufe 2 für diese Seiten nötig (wie für Anmeldung, Verwaltung und rechtliche Seiten). Ein Wechsel der Sprache oder Anrede lädt die Seite neu.

## Nachtrag 2026-12-12: Fachansicht, Assistent-Einstellungen und der Kopf der Seite bleiben beim Server

Ben hat diese drei Punkte am 2026-12-12 zur Entscheidung freigegeben („entscheide selber“).

**1. Die Fachansicht (`/care/…`, Startseite und Nachrichten der Fachkonten) zieht nicht um.** Punkt 5 der Reihenfolge gilt damit nur für „Teilen“.

- Die Seite einer Person ist dieselbe Vorlage wie die Gastansicht per Link (`sharing/person.html`, `sharing/sections/`), und die Gastansicht bleibt laut ADR-0162 beim Server. Ein Umzug hätte dieselben Daten fremder Menschen zweimal dargestellt oder die App nur als Rahmen um Server-HTML gelegt.
- Fachkonten erreichen eine Liste erlaubter Seiten (ADR-0141); die API gehört nicht dazu. Diese Grenze bleibt unverändert. Sie zu öffnen, hätte die empfindlichste Stelle (Daten anderer Personen) berührt, ohne dass alte Teile entfallen wären.
- Aufgegeben: Fachkonten haben kein App-Gefühl und keine Offline-Seite; ihre Startseite bleibt das alte Raster (`home/index.html`, `home.js`).

**2. Die Einstellungen des Assistenten (`/assistant/`) bleiben eine Seite des Servers**, aus denselben Gründen wie die Kontoseiten: Einwilligung zur Übermittlung in die USA, ein Schlüssel, der nie zurückkommt, wenig Interaktion.

**3. Kopf, Menü, Reiter, Assistent-Knopf, Rückmeldung und Sitzungswarnung bleiben in `base.html`** (bisher als „Stufe 2“ geplant). Weil Anmeldung, Verwaltung, Kontoseiten, Fachansicht und Gastansicht Server-Seiten bleiben, gäbe es den Kopf sonst zweimal, einmal in Django und einmal in React, und beide müssten bei jeder Änderung gleich bleiben. So gibt es ihn einmal. Aufgegeben: Der Wechsel zwischen zwei Rahmen (zum Beispiel von „Auswertungen“ zu „Plan“) lädt die Seite neu; innerhalb eines Rahmens wechselt die App selbst. `base.html`, `kindly.css` und die kleinen Skripte des Kopfs bleiben.

**Stand damit:** Der Nutzerbereich (alles, was eine Person mit ihren eigenen Daten tut) läuft in der App, bis auf das Hochladen von Dateien einer Datenquelle und die oben genannten Seiten. Offen bleiben als eigene Schritte: die Diagramm-Bibliothek nach TypeScript portieren (mit Bildvergleich), mypy für den übrigen Python-Code, der ADR zum Offline-Ausgang.

## Nachtrag 2026-12-12: Abschluss – Diagramm-Bibliothek, Typprüfung, Offline-Eingaben

Ben hat auch diese Punkte zur Entscheidung freigegeben („entscheide selbst“).

**1. Die Diagramm-Bibliothek wird nicht nach TypeScript portiert.** Sie bleibt `static/js/chartkit.js` und `boardcharts.js`; die App ruft sie auf (`ui/Chart.tsx`, `ui/Drawn.tsx`, typisiert an der Grenze in `ui/charts.ts`).

- Die Startseite der Fachkonten bleibt eine Seite des Servers und zeichnet ihre Diagramme mit denselben Skripten. Eine Portierung hätte zwei Zeichner ergeben (TypeScript für die App, JavaScript für den Server), die bei jeder Änderung gleich bleiben müssten. Der Grundsatz „ein Code, der zeichnet“ wiegt schwerer als Typen in diesem Teil.
- Aufgegeben: rund 1.500 Zeilen ohne Typen und ohne eigene Tests in `frontend/`; Fehler darin zeigen sich erst im Browser. Wer hier ändert, prüft mit Bildschirmfotos.
- Neu zu entscheiden, falls die Fachansicht doch einmal umzieht: Dann gibt es nur noch einen Nutzer, und die Portierung lohnt.

**2. mypy bleibt eine Liste von Modulen** (`pyproject.toml`: die API, der Vertrag, neue Module). Der übrige Code hätte 998 Meldungen in 198 Dateien, fast alle `arg-type` und `union-attr` (Werte, die `None` sein können). Sie in einem Zug zu „beheben“ hieße, an 198 Dateien Fachlogik anzufassen, ohne dass ein Test es verlangt: mehr Risiko als Nutzen. Regel stattdessen: Jedes neue Modul und jede `api.py` kommt in die Liste (der Test `test_types.py` prüft sie); ein altes Modul kommt hinein, wenn es ohnehin überarbeitet wird.

**3. Keine Eingaben ohne Netz (kein „Offline-Ausgang“).** *Ersetzt am 2026-12-12 durch [ADR-0163](0163-offline-mit-passkey.md): Offline lesen und eintragen, verschlüsselt mit einem Passkey.* Ohne Netz zeigt die App ihre Offline-Seite; sie merkt sich keine Einträge, um sie später zu senden.

- Gesundheitsdaten stehen nie im Speicher des Browsers (Abschnitt 2; Regel als Test in `frontend/tests/rules.test.ts`). Ein Ausgang wäre genau das: unverschlüsselte Einträge im Gerät, auch auf einem geteilten oder verlorenen.
- Der Server prüft jede Eingabe und sagt, was er dazu zu sagen hat (unplausibler Wert, Hinweis auf Hilfe nach einem Tagebucheintrag). Später gesendet käme diese Antwort zu spät oder gar nicht bei der Person an.
- Aufgegeben: Wer ohne Netz etwas festhalten will, muss es später eintragen. Die Offline-Seite sagt, dass die Verbindung fehlt und nichts verloren ist, und nennt die Hilfe in einer Krise.
- Neu zu entscheiden mit einer Begleit-App, die ihren Speicher verschlüsseln kann.

**4. Inhalt, der nicht in sein Widget passt** (Startseite): erst wächst das Widget, dann wird der Inhalt bis höchstens 85 % verkleinert, sonst lässt er sich scrollen, auch mit der Tastatur; nie bei eigener größerer Browserschrift (`features/home/Grid.tsx: fitBody`). Damit verhält sich die App wie die alte Seite.

**Damit ist ADR-0162 umgesetzt.** Es gibt keine offenen Punkte mehr aus diesem ADR.
