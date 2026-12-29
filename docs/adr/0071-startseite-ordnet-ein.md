# ADR-0071: Die Startseite ordnet ein

- Status: Angenommen
- Datum: 2026-12-05

## Kontext

Ben hat eine Evaluation der Startseite „Heute“ vorgelegt. Grundlage waren eine heuristische Prüfung und ein simulierter Test mit 8 Personas. Kernbefund: Die Startseite zeigte die Rohausgabe der Analyse ohne die Einordnung, die es auf der Analyse-Seite schon gab. Die Folgen:

- Ein CPAP-Zusammenhang mit Pfeil wurde als „die Maske schadet mir“ gelesen.
- Mittags wurden 83 Schritte mit dem Median ganzer Tage verglichen.
- Der Schlaf hieß auf der Startseite „▼ unter Median“, auf der Analyse-Seite „im Normalbereich“ und in den Empfehlungen „zu kurz“.

Bei der Prüfung gegen den Code zeigte sich, dass ein Teil der Methodik-Kritik schon erfüllt war:

- **Mehrfachtests:** Die Zusammenhangssuche korrigiert seit ADR-0017 nach Benjamini-Hochberg.
- **Störfaktoren:** Sie rechnet linearen Trend und Wochentag heraus, mit Newey-West-Fehlern gegen Autokorrelation.
- **Stabilität:** Ein Zusammenhang muss in beiden Datenhälften in dieselbe Richtung zeigen.
- **Stufen:** Die Stärke-Stufen sind festgelegt, „mäßig“ ab 0,3 und „deutlich“ ab 0,5 Standardabweichungen.

Was fehlte, war die Darstellung. Bei Therapiewerten kam ein echter methodischer Fehler hinzu: Ein linearer Trend fängt den Sprung bei Therapiebeginn nicht ab.

## Entscheidung

### Eine Einordnung je Messwert, überall gleich (`analysis/assess.py`, seit ADR-0098 `health/assess.py`)

- **Werte mit persönlichem Bereich** (HRV, Ruhepuls, Schlafdauer, AHI): Hauptzahl ist das 7-Tage-Mittel aus derselben täglichen Analyse, die die Analyse-Seite zeigt. Die letzte Nacht steht als Nebeninformation daneben.
- **Alle anderen Werte:** Maßgeblich ist der letzte vollständige Tag, verglichen mit der mittleren Hälfte der 90 Tage davor.
- **Mengen, die über den Tag wachsen** (Schritte, Kalorien, Essen): Sie zählen erst am Tagesende. Heute steht „bisher heute: 83 Schritte“, verglichen wird der gestrige Tag.
- **Bewertung in Worten**, etwa „in deinem üblichen Bereich“ oder „über deinem üblichen Bereich, meist ein gutes Zeichen“:
  - Farbe gibt es nur außerhalb des Bereichs und nur bei Werten mit bekannter günstiger Richtung.
  - Die Farbe steht nie allein, sondern immer mit Text.
  - Pfeile und „Median“ sind auf den Karten entfallen.
- **Startseite, „Meine Werte“ und Analyse-Seite** nutzen dieselbe Funktion.

### „Dein üblicher Bereich“ statt „Normalbereich“

- **Neuer Begriff:** „Normalbereich“ klang nach medizinischer Norm. Er heißt jetzt überall „dein üblicher Bereich“.
- **Empfehlung im selben Satz:** Wo es eine anerkannte Empfehlung gibt, steht sie mit im Satz. Beispiel: „in deinem üblichen Bereich, aber unter den empfohlenen 7 Stunden oder mehr“ (Watson et al. 2015).
- **HRV:** Ein Satz erklärt, dass es für die HRV keinen allgemeinen Normwert gibt.

### Tagesaussage oben auf der Startseite

Ein bis zwei Sätze ersetzen die Floskel „Nimm dir, was dir guttut“. Sie folgen einer festen Regel, ohne freie Textgenerierung:

1. Gesamtlage;
2. höchstens eine Auffälligkeit, geordnet nach medizinischer Bedeutung (AHI, Ruhepuls, Schlaf, HRV);
3. ein Link „Was dir helfen kann“.

Sie stützt sich nur auf 7-Tage-Mittel, nie auf einen einzelnen Tag. Fällt nichts auf, heißt es: „Heute fällt nichts auf.“

### Therapie-Zusammenhänge

- **Kennzeichnung:** CPAP-Werte gelten als Therapiewerte (`features.therapy`).
- **Rechnung nur in der Therapiephase:** Ein Zusammenhang wird erst ab der ersten Maskennacht gerechnet. Vorher war der Maskenanteil per Definition 0 %, und jede langsame Veränderung des Körpers fiele mit dem Therapiebeginn zusammen.
- **Neue Version:** Die Zusammenhangssuche läuft deshalb als Version 5 neu.
- **Nie auf der Startseite:** Therapie-Zusammenhänge erscheinen dort nicht, auf der Analyse-Seite nur mit festem Hinweis:
  > Das heißt nicht, dass die Therapie das bewirkt: Beides trat nur gemeinsam auf. Ändere deine Therapie nur nach Rücksprache mit deiner Ärztin oder deinem Arzt.

### Zusammenhänge ohne Pfeil

Statt „A höher → B niedriger“ heißt es: „War **A** höher, war **B** in derselben Nacht im Schnitt niedriger.“

### Muster abgesichert

- **Kein Niveauwechsel in den ersten 30 Tagen** einer Messreihe (neues Gerät, neue Messweise).
- **Mindestgrößen über der Messgenauigkeit:**

  | Wert | Mindestgröße |
  |---|---|
  | SpO₂ | 3 Punkte |
  | Atemfrequenz | 1,5 pro Minute |
  | Ruhepuls | 3 Schläge |
  | Schlafdauer | 20 Minuten |

- **Wochentagsmuster** erst ab 8 Werten je Wochentag.
- **Keine Muster** auf dem Zähler „Tage seit dem letzten Training“.
- **Uhrzeiten als Uhrzeit:** „seit Juli früher: im Schnitt 6:43 statt 8:35“ statt „515 min → 403 min“.
- **Neuer Titel** „Muster in deinen Werten“ mit dem Zusatz „Beschrieben, nicht erklärt“.

### Weiteres

- **Datenquellen:**
  - Die Karte leitet ihren Stand aus den vorhandenen Daten ab (neueste Messung, letzter Import).
  - Datei-Uploads wie die ResMed-SD-Karte haben keinen Sync-Zustand, deshalb stand dort „noch keine Daten“.
- **Begriffe:**
  - „Schritte“ statt „Schritte pro Tag … /d“; Stunden als „6 h 1 min“.
  - „Geglätteter Verlauf“ statt „Trendkurve (LOESS)“.
  - „Body Battery (Garmin, 0–100)“ und „fddb (Ernährungstagebuch)“.
  - Kurze Trends nennen nur eine Zahl.
- **Diagramm „üblicher Bereich“:**
  - Eine Legende sagt: Das Band gehört zum 7-Tage-Mittel, die Punkte sind einzelne Tage, der Kreis markiert einen ungewöhnlichen Tag.
  - Die Einheit steht an der Achse.
- **Ansicht:**
  - Den Schalter „einfach / ausführlich“ gibt es jetzt auch auf der Startseite.
  - „Einfach“ war für neue Konten schon Standard.
- **Schnelleingabe:** Sie erscheint auf der Startseite nur bei eingeschalteter Ernährung.
- **Krisenhilfe:**
  - Sie stand schon vorher nur bei Stimmungs- oder Anspannungs-Bausteinen oder einem eigenen Krisenplan im Kopf.
  - Das Symbol ist jetzt ruhig statt rot.
- **Erfolgsmeldungen** wie „Angemeldet als …“ verschwinden nach 6 Sekunden. Fehler bleiben stehen.
- **Barrierefreiheit:** Die Wertekarten tragen ihre ganze Aussage als zugänglichen Namen. Die Navigation hat sichtbaren Text als Namen; der Befund „ohne Namen“ ließ sich im Markup nicht bestätigen.

## Alternativen

- **Zeit als Kovariate statt Therapiephase:** Das hätte nur einen linearen Trend entfernt, keinen Sprung. Die Therapiephase ist einfacher zu erklären und schärfer.
- **Schritte bis zur aktuellen Uhrzeit vergleichen:** Das bräuchte Stundenwerte. Auf Gestern auszuweichen ist robust und sofort möglich.
- **Tagesaussage frei formulieren lassen (KI):** Sie wäre nicht prüfbar und nähme Medizinprodukt-Fragen vorweg. Deshalb gilt eine feste Regel.

## Konsequenzen

- **Externe Prüfung:** Die Evaluation beruht auf simulierten Personas. Vor der Kommerzialisierung braucht es echte Verständnistests, ein Statistik-Review und die MDR-Einordnung von Aussagen zu Therapiegeräten.
- **Diagramme und Barrierefreiheit:** Ben sagte „ja, erledige alles“. Damit ist auch axe-core als Prüfwerkzeug angenommen (MPL-2.0, nur in der CI, nicht im Produkt).
  - **Tooltip:** Er zeigt jetzt auch den geglätteten Wert desselben Tages.
  - **Legende:** Ihre Proben tragen die Farbe der Linie.
  - **Glättung:** Das letzte Zehntel ist gestrichelt und in der Legende als „am Rand unsicherer“ erklärt.
  - **Textersatz:** Linien- und Band-Diagramme haben eine vorlesbare Zusammenfassung (Zeitraum, zuletzt, niedrigster, höchster Wert). Darunter steht eine aufklappbare Tabelle „Werte als Tabelle“; in den kleinen Startseiten-Kacheln gibt es nur die Zusammenfassung.
  - **Gerätewechsel:** Muster melden keinen Niveauwechsel in den 14 Tagen um einen Gerätewechsel. Erkannt werden ein weiteres ResMed-Gerät (Seriennummer) und eine neue `deviceId` bei Garmin.
  - **Erster Besuch:** Ein Kasten erklärt die Menüpunkte. Nach „Verstanden“ merkt sich der Browser das; auf dem Server wird nichts gespeichert.
  - **Spenden:** Die Freigaben-Kachel und die Freigaben-Seite sagen: „Wir verkaufen keine Daten. kindly finanziert sich durch private Spenden.“ Das ist Bens Entscheidung.
  - **CI-Schritt „Accessibility“:**
    - Er startet den ganzen Stack mit einem synthetischen Konto (`ci/a11y/`) und prüft 19 Seiten in drei Ansichten mit axe-core 4.14.1. Die Version ist festgelegt, die npm-Prüfsumme wird kontrolliert.
    - Er schlägt bei schweren oder kritischen Verstößen fehl.
    - Die axe-Regeln umfassen den Kontrast. Erstlauf gegen kindly-dev: 57 Seitenansichten, kein Verstoß, nachdem die Namen der Wertekarten korrigiert waren.
- **Funde von axe:**
  - Behoben: Der Zeitfenster-Regler unter „Erkunden“ war kleiner als 24 px. Breite Tabellen ließen sich nicht mit der Tastatur scrollen.
  - Neu: Die Prüfung schlägt auch fehl, wenn eine Seite auf die Bausteine-Seite umleitet. Sonst prüfte sie unbemerkt eine andere Seite.
- **Noch offen:** ein manueller Test mit VoiceOver und NVDA und mit betroffenen Menschen. Das kann kein Werkzeug ersetzen.
