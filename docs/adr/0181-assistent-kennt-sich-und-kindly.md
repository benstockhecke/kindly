# ADR-0181: Der Assistent kennt sich selbst und kindly

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Der Assistent kannte seine Werkzeuge und die freigegebenen Datenbereiche. Er wusste nicht, was kindly kann und wo es steht, was er außerhalb des Chats tut (Morgenanalyse, Tagesbemerkung), was er nicht kann, und was die Person eingeschaltet oder verbunden hat. Auf „Wo stelle ich das Menü um?“ konnte er nur raten. Ben (2026-12-14): Der Assistent soll vollumfänglich über seine und die Fähigkeiten von kindly sowie die aktiven Themen, Funktionen, Datenquellen und Integrationen informiert sein, sofern die Information freigegeben ist.

## Entscheidung

Zwei Texte im Systemtext eines Chats (`assistant/abilities.py`):

- **Allgemein, für alle gleich** (im gleichbleibenden Teil, den der Anbieter zwischenspeichert): was der Assistent kann und was nicht (lesen, zur Bestätigung anbieten, fragen, sein Widget, nachschlagen; Morgenanalyse und Tagesbemerkung mit ihren Grenzen; keine Einstellungen, keine Einträge, keine Erinnerungen; Aufbewahrung und Obergrenzen), dazu die **Karte von kindly**: jeder Ort der Navigation mit Adresse, Reitern und Hilfetext, die Einstellungen mit Adressen, alle Themen, alle Funktionen, alle Datenquellen und Integrationen.
- **Zur Person, je Antwort:** eingeschaltete Themen und Funktionen, verbundene Datenquellen mit Zustand, die ausgeschalteten Datenbereiche des Assistenten, Morgenanalyse und Tagesbemerkung an oder aus.
- **Freigabe:** Dass jemand eine Funktion nutzt, sagt etwas über die Gesundheit (deshalb liegen diese Einstellungen bei den Gesundheitsdaten, ADR-0116). Eine Funktion wird nur genannt, wenn die Person dem Assistenten ihren Bereich erlaubt (`NEEDS`); ein Thema nur, wenn alle seine Funktionen genannt werden dürfen; eine Datenquelle nur, wenn sie einen erlaubten Bereich liefert. Alles andere wird nur gezählt („2 weitere in nicht freigegebenen Bereichen“). Alkohol, Rauchfrei und Abstinenz deckt kein Bereich: nie genannt. Organisatorisches (Auswertungen, Ziele, Wochenplan, Arzttermin, Notfall, Vorsorge) wird immer genannt.
- **Aus den Registern, nicht von Hand:** `core.modules`, `sources.registry`, die Navigation und die Hilfetexte (`modules.nav.describe`, über `core.contributions.kindly_map`, weil der Assistent die Navigation nicht importieren darf, ADR-0098). Nur `NEEDS` ist von Hand; ein Test verlangt einen Eintrag je Funktion.
- **Nur im Chat:** Tagesbemerkung und Morgenanalyse bekommen die Texte nicht; sie brauchen sie nicht und blieben sonst teurer.

## Alternativen

- **Ein Werkzeug „was kann kindly“**, das der Assistent bei Bedarf aufruft: spart Zeichen, aber er fragt nur, wenn er schon ahnt, dass es etwas gibt. Gerade der Hinweis „das gibt es, es ist nur nicht eingeschaltet“ käme dann selten.
- **Alles nennen, was eingeschaltet ist:** einfacher, verrät aber Bereiche, die die Person dem Assistenten nicht gegeben hat (Zyklus, Stimmung, Alkohol).
- **Eine von Hand geschriebene Beschreibung:** liest sich besser, veraltet mit jeder neuen Seite.

## Begründung

Wer Rat gibt, muss wissen, was es gibt und wo. Die Karte ist für alle gleich und verrät nichts über die Person; was die Person nutzt, folgt derselben Freigabe wie ihre Daten.

## Konsequenzen

- Rund 16.000 Zeichen (gemessen 2026-12-14: 16.304) mehr im gleichbleibenden Teil je Antwort, die der Anbieter zwischenspeichert, und einige hundert im wechselnden. Das ist der Preis für „vollumfänglich“; wird es zu teuer, sind die Beschreibungen der Funktionen der erste Kürzungskandidat.
- **Neue Funktion:** in `NEEDS` eintragen, zu welchem Bereich sie gehört (der Test erinnert). Eine aus einer Definitionsdatei ohne Eintrag wird nur gezählt.
- **Neue Fähigkeit oder Grenze des Assistenten:** den Text `OWN` anpassen.
- Der Text nennt Namen und Hilfetexte in der Sprache der Person; die Rahmensätze sind englisch wie der übrige Systemtext.

## Regulatorik

- Datenschutz: Was die Person eingeschaltet hat, geht nur im Umfang der freigegebenen Bereiche an den Anbieter (Art. 9 DSGVO, Einwilligung je Bereich wie bisher). Kein neuer Speicher.
- Zweckbestimmung: unverändert; der Assistent erklärt kindly, er bewertet nichts Neues.
