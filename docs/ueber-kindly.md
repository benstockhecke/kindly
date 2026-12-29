# Über kindly

*English: [about.md](about.md)*

kindly ist eine Plattform für persönliche Gesundheits-, Fitness- und Lebensstildaten, die man selbst betreibt.
Sie sammelt, was Uhr, Waage, Apps und man selbst über den Tag festhalten, an einem Ort, zeigt es verständlich
und vergleicht es mit dem eigenen Verlauf. Diese Seite erklärt, woher das Projekt kommt, für wen es gedacht
ist, warum manches darin nach einem größeren Dienst aussieht und in welchem Rahmen man es nutzen kann.

## Wie kindly entstanden ist

kindly begann Ende November 2026 als privates Projekt eines einzelnen Menschen. Zwei Dinge kamen zusammen:

- **Der Wunsch nach einem eigenen Ort für die eigenen Daten.** Schlaf liegt in der App der Uhr, Training in
  einer zweiten, Ernährung in einer dritten, Blutdruck auf einem Zettel, Laborwerte in einem PDF. Jede App
  zeigt ihren Ausschnitt, keine das Ganze, und die Daten liegen bei jeweils einem anderen Anbieter.
- **Die Frage, wie weit man heute mit einem KI-Assistenten Software bauen kann**, wenn man die Architektur
  selbst verantwortet, den Code aber nicht selbst schreibt.

Der Code stammt deshalb fast vollständig von einem KI-Assistenten (Claude Code). Die Entscheidungen hat ein
Mensch getroffen. Sie sind einzeln festgehalten: Unter [adr/](adr/) liegen rund 200 kurze Architekturnotizen,
jede mit den Alternativen, der Entscheidung und dem, was man dafür aufgibt. Wer wissen will, warum etwas so
ist, wie es ist, findet es dort. Die Notizen sind ein Arbeitsprotokoll und nicht nachträglich geglättet; sie
nennen den Betreiber beim Vornamen und geben auch verworfene Wege wieder.

Der Weg in Kürze:

1. **Fundament:** Anmeldung, Datenquellen verbinden, Rohdaten importieren.
2. **Themen und Bausteine:** vom Tagebuch über Schlaf, Blutdruck und Kopfschmerz bis zu Frauengesundheit.
   Jeder Mensch wählt, was er braucht; der Rest bleibt unsichtbar.
3. **Begleitung:** Fachkonten für Ärztinnen, Therapeuten, Trainerinnen und Konten für Angehörige, mit denen
   eine Person ausgewählte Bereiche teilen kann.
4. **Geschlossene Beta:** einige eingeladene Menschen, mit Verwaltung, Einwilligung, Datenschutztexten und
   einem Weg, Fehler zu melden.
5. **Die Entscheidung gegen einen Dienst:** Mitte Dezember 2026 stand fest, dass kindly nicht als
   Angebot für viele betrieben wird, weder kommerziell noch sonst. Es bleibt ein Werkzeug für den eigenen
   Haushalt.
6. **Veröffentlichung:** Damit andere dasselbe für sich tun können, liegt der Code offen (AGPL-3.0).

## Für wen kindly gedacht ist

**Für Menschen, die ihre Gesundheitsdaten selbst behalten wollen**, für sich oder ihren Haushalt, und dafür
einen kleinen Server mieten oder ein Gerät zu Hause laufen lassen. Technisches Wissen braucht man dafür
nicht: Die [Installationsanleitung](install/de.md) geht davon aus, dass ein KI-Assistent die Einrichtung
übernimmt.

kindly passt gut, wenn du

- mehrere Quellen hast (Uhr, Trainings-App, Ernährungstagebuch, CPAP-Gerät) und sie zusammen sehen willst,
- etwas über längere Zeit beobachten willst: Schlaf, Blutdruck, Kopfschmerz, Stimmung, Zyklus, Gewicht,
- zu einem Termin mit geordneten Werten und Fragen kommen willst statt mit Screenshots,
- einzelne Bereiche mit einem Menschen teilen willst, dem du vertraust, und das jederzeit beenden kannst.

kindly passt **nicht**, wenn du

- ein Gerät suchst, das Alarm schlägt. kindly überwacht niemanden und alarmiert niemanden,
- eine Diagnose oder eine Therapieempfehlung suchst. Dafür gibt es Ärztinnen, Ärzte und zugelassene
  Medizinprodukte,
- einen fertigen Dienst suchst, bei dem sich jemand anderes um Betrieb, Sicherung und Updates kümmert,
- eine Praxis- oder Kliniksoftware suchst.

Die Oberfläche ist derzeit deutsch. Die Texte sind übersetzbar angelegt; eine englische Fassung fehlt noch.

## Warum kindly nach mehr aussieht, als es ist

kindly war eine Zeit lang als **Dienst für mehrere, einander fremde Menschen** gedacht. Diese Idee ist
aufgegeben, ihre Spuren sind geblieben. Wer kindly für sich allein installiert, begegnet deshalb Dingen, die
für einen Haushalt mehr sind, als es bräuchte:

| Was du siehst | Woher es kommt |
|---|---|
| Ein eigenes **Verwaltungskonto**, das keine Gesundheitsdaten hat und die der anderen nicht sieht | Ein Betreiber sollte die Daten seiner Nutzer nicht lesen können. |
| **Einladungen**, ohne die sich niemand registrieren kann | Die geschlossene Beta. |
| **Einwilligung** vor dem ersten Eintrag, **Datenschutzerklärung**, **Impressum**, die Frage nach dem Alter | Pflichten eines Dienstes gegenüber seinen Nutzern (DSGVO). |
| **Fachkonten** mit Prüfung, **Angehörigenkonten**, **Gruppen**, **Rollen** in der Verwaltung | Begleitung durch Menschen außerhalb des eigenen Haushalts. |
| **Medizinische Funktionen**, die einzeln geschaltet werden, mit einem Not-Aus | Die Abgrenzung zum Medizinprodukt (nächster Abschnitt). |
| **Hinweistexte** wie „kindly ersetzt keine ärztliche Untersuchung“, vorsichtige Formulierungen, kein Versprechen von Diagnose oder Behandlung | Ein Dienst muss so schreiben, damit seine Zweckbestimmung glaubhaft bleibt. Ein Test im Projekt prüft das bis heute. |
| Texte, die dich wie einen Kunden ansprechen, etwa auf den öffentlichen Seiten unter `/fuer/` | Sie wurden für den einen ursprünglichen Betrieb geschrieben. |

Nichts davon stört im eigenen Haushalt, und manches ist auch dort gut: Getrennte Konten für Verwalten und
für die eigenen Daten sind eine saubere Gewohnheit, und vorsichtige Texte schaden niemandem. Zwei Dinge
solltest du aber wissen:

- **Texte über den Betrieb brauchen deine Angaben.** Wer kindly betreibt, wo es läuft und welche Anbieter
  beteiligt sind, weiß nur der Betreiber. Es steht in der Datei `.env`
  ([Betrieb](handbuch/05-betrieb.md)); fehlt etwas, zeigt die Datenschutzerklärung eine markierte Lücke. Wer
  kindly für andere betreibt, muss diese Texte prüfen.
- **Die Mehrnutzerteile sind gebaut und getestet, aber nie im großen Maßstab erprobt.** Die Beta war klein.

## kindly und das Medizinprodukterecht

**Dieser Abschnitt ist keine Rechtsberatung.** Das Projekt hat ihn selbst erarbeitet, anhand der unten genannten
Vorschriften und Leitlinien im Wortlaut (Stand Dezember 2026). Eine Anwältin oder ein Anwalt hat ihn nicht
geprüft. Behörden und Gerichte können einzelne Punkte anders sehen. Er ist aus der Sicht der Europäischen
Union und Deutschlands geschrieben; anderswo gelten andere Regeln. Wer kindly anderen in einem beruflichen
oder geschäftlichen Rahmen anbietet, braucht eigenen Rat.

Zur Einordnung: Das frühere deutsche Medizinproduktegesetz (MPG) ist für Medizinprodukte am 26. Mai 2021
abgelöst worden. Seitdem gelten die **EU-Verordnung über Medizinprodukte** (Verordnung (EU) 2017/745, „MDR“)
und in Deutschland das **Medizinprodukterecht-Durchführungsgesetz** (MPDG). Gemeint ist im Folgenden dieses
Recht.

### Worauf es ankommt

**1. Wozu ist die Software bestimmt?**

- Ein Medizinprodukt ist, was „dem Hersteller zufolge“ einen medizinischen Zweck erfüllen soll, unter anderem
  „Diagnose, Verhütung, Überwachung, Vorhersage, Prognose, Behandlung oder Linderung von Krankheiten“
  (Art. 2 Nr. 1 MDR). Software ist dort ausdrücklich genannt.
- Maßgeblich ist die Zweckbestimmung: die Verwendung, für die das Produkt nach den Angaben des Herstellers
  auf der Kennzeichnung, in der Gebrauchsanweisung und in Werbe- oder Verkaufsangaben bestimmt ist (Art. 2
  Nr. 12). Es zählt also auch, wie man ein Produkt beschreibt und bewirbt. Irreführende Angaben sind
  verboten (Art. 7).
- Software „für Zwecke in den Bereichen Lebensstil und Wohlbefinden“ ist kein Medizinprodukt
  (Erwägungsgrund 19). Die Leitlinie der EU-Koordinierungsgruppe (MDCG 2019-11 rev. 1, Juni 2025) nennt
  Wellness- und Fitness-Apps ausdrücklich als Software, die kein Medizinprodukt ist. Ebenso wenig ist es
  Software, die Daten nur speichert, archiviert, überträgt oder einfach durchsucht.
- Dieselbe Leitlinie betrachtet **Module einzeln**: Module mit medizinischem Zweck fallen unter die
  Verordnung, Module ohne ihn nicht. Der Hersteller muss die Grenze klar ziehen und benennen.
- Software, die Informationen für diagnostische oder therapeutische Entscheidungen liefert, gehört
  mindestens zur Klasse IIa (Anhang VIII, Regel 11). Für diese Klasse braucht es eine Benannte Stelle.
- Unabhängig vom Krankheitsbezug gelten Produkte zur Empfängnisverhütung oder -förderung als Medizinprodukte
  (Art. 2 Nr. 1). Die Leitlinie nennt als Beispiel eine App, die aus Basaltemperatur und Zyklustagen
  fruchtbare Tage berechnet.

**2. Wird sie auf dem Markt bereitgestellt?**

- Die Verordnung regelt das Inverkehrbringen, die Bereitstellung auf dem Markt und die Inbetriebnahme von
  Medizinprodukten (Art. 1 Abs. 1). Was jemand nur für sich selbst baut und benutzt, erwähnt sie nicht.
- „Bereitstellung auf dem Markt“ ist „jede entgeltliche oder unentgeltliche Abgabe eines Produkts […] im
  Rahmen einer gewerblichen Tätigkeit“ (Art. 2 Nr. 27). **Unentgeltlich schützt also nicht.** Es kommt auf
  den geschäftlichen Rahmen an.
- Was „gewerblich“ heißt, erläutert der Leitfaden der EU-Kommission zu den Produktvorschriften („Blue Guide“
  2022, Abschnitt 2.2): die Bereitstellung in einem unternehmensbezogenen Kontext. Auch Organisationen ohne
  Gewinnabsicht können so handeln. Geprüft wird im Einzelfall, nach Regelmäßigkeit, Eigenschaften des
  Produkts und Absichten. Gelegentliche Lieferungen durch karitative Organisationen oder durch Menschen, die
  ein Hobby verfolgen, sollen in der Regel nicht darunter fallen. Der Leitfaden ist nicht bindend.

**3. Zwei Fälle, in denen es auch ohne Abgabe gilt**

- **Gesundheitseinrichtungen:** Produkte, die eine Gesundheitseinrichtung selbst herstellt und verwendet,
  gelten als in Betrieb genommen (Art. 5 Abs. 4). Die Erleichterungen dafür haben strenge Voraussetzungen
  (Art. 5 Abs. 5).
- **Dienste aus der Ferne:** Wer ein Produkt im Rahmen einer gewerblichen Tätigkeit, gegen Entgelt oder
  unentgeltlich, einsetzt, um diagnostische oder therapeutische Dienstleistungen über das Internet oder
  andere Kanäle zu erbringen, braucht dafür ein Produkt, das der Verordnung entspricht (Art. 6 Abs. 2).

Hersteller ist, wer ein Produkt herstellt oder herstellen lässt und es unter eigenem Namen vermarktet
(Art. 2 Nr. 30). Verstöße können in Deutschland als Straftat oder Ordnungswidrigkeit verfolgt werden
(§§ 92 bis 94 MPDG).

### Was kindly ist und was nicht

Die [Zweckbestimmung](zweckbestimmung.md) von kindly lautet: ein persönliches Tagebuch für Gesundheits-,
Fitness- und Lebensstildaten. kindly ist **nicht** dazu bestimmt, Krankheiten zu erkennen, vorherzusagen, zu
überwachen, zu behandeln oder zu lindern, Therapien zu steuern oder die Wirksamkeit von Medizinprodukten zu
beurteilen. kindly ist nicht als Medizinprodukt bestimmt, trägt kein CE-Kennzeichen und ist von keiner Stelle
geprüft.

Eine Zweckbestimmung trägt nur, wenn die Funktionen zu ihr passen. Deshalb sind die Funktionen, die das
Projekt als medizinnah einstuft, **eigene, benannte Teile, und nach der Installation sind sie alle aus**:
Hinweise auf mögliche Frühwarnzeichen, Auswertungen von Tagen mit und ohne Medikament, die Anpassung eines
Trainingsplans, die Anzeige von Glukosewerten eines Sensors, die persönliche Beratung durch den Assistenten,
die Einstufung von Fragebogen-Punktwerten, die Einordnung des AHI bei Atemtherapie, die Schwelle der
Leitlinien beim Blutdruck und weitere. Die vollständige Liste steht unter
[Medizinische Funktionen](handbuch/07-medizinische-funktionen.md). Diese Funktionen sind im Code enthalten,
weil sie gebaut und erprobt wurden. Sie sind **nicht klinisch bewertet**. Fruchtbare Tage berechnet kindly
nicht, auch nicht mit Schalter.

**Wo die Grenze auch im Auslieferungszustand nahe liegt.** Einige Funktionen, die an sind, hält das Projekt
für vertretbar, aber nicht für zweifelsfrei. Wer kindly nur für sich nutzt, muss das nicht kümmern. Wer es
anderen in einem geschäftlichen Rahmen anbietet, sollte genau diese Punkte prüfen lassen:

- **Atemtherapie (CPAP):** kindly zeigt die Werte des Geräts, etwa den AHI, und ihren Verlauf (auch neben den
  Wochen davor), und bezieht sie in allgemeine Auswertungen ein. Gut oder schlecht nennt es sie nicht. Die Leitlinie zählt Module, die die medizinische
  Leistung eines Medizinprodukts überwachen sollen, zu den Medizinprodukten.
- **Blutdruck-Messwoche:** kindly rechnet den Mittelwert einer Messwoche, ohne ihn zu beurteilen.
- **Üblicher Bereich:** Werte wie Ruhepuls, Schlaf und Herzfrequenzvariabilität werden mit dem eigenen
  Verlauf verglichen, mit allgemeinen Hinweisen zu Erholung und Lebensstil.
- **Akute Beschwerden:** Feste, für alle gleiche Hinweise aus Patienteninformationen sagen, wann man zum Arzt
  geht, zum Beispiel nach drei Tagen Fieber. Zur Ursache sagt kindly nichts.
- **Laborwerte:** Ein Wert wird nur mit dem Bereich verglichen, den das Labor selbst angibt.
- **Fragebögen:** Der Punktwert veröffentlichter Fragebögen wird zusammengezählt.
- **Namen:** Bausteine heißen nach dem, was man festhält. Einige Themen heißen nach ihrem Anlass, auch wenn
  der eine Erkrankung ist („Bluthochdruck“, „Schlafapnoe“).

### Wer kindly veröffentlicht

Der Quelltext wird von einer Privatperson unentgeltlich veröffentlicht, ohne Betrieb für andere, ohne
Bezahlung und ohne geschäftlichen Rahmen. Nach dem Verständnis des Projekts ist das keine Bereitstellung auf
dem Markt im Sinn der Verordnung, und die Zweckbestimmung ist nicht medizinisch. Wer kindly unter eigenem
Namen weitergibt, verändert oder als Dienst anbietet, beurteilt das für sich neu.

### In welchem Rahmen du kindly nutzen kannst

| Rahmen | Einschätzung des Projekts |
|---|---|
| **Du nutzt kindly für dich selbst**, so wie es installiert wird. | Unbedenklich. Die Zweckbestimmung ist ein Tagebuch, und du stellst niemandem etwas bereit. |
| **Du nutzt kindly für dich selbst und schaltest medizinnahe Funktionen ein.** | Du stellst weiterhin niemandem etwas bereit. Die Verordnung regelt die Abgabe und die Inbetriebnahme von Produkten, nicht, welche Software du privat auf deine eigenen Daten anwendest. Du handelst aber auf eigene Verantwortung: Die Funktionen sind ungeprüft und können falsch liegen. Triff keine Entscheidung über Medikamente oder Behandlung auf dieser Grundlage. |
| **Dein Haushalt oder dein privater Kreis nutzt kindly mit**, unentgeltlich und ohne geschäftlichen Bezug. | Nach dem Verständnis des Projekts keine Abgabe im Rahmen einer gewerblichen Tätigkeit, also wie oben. Jeder Mensch entscheidet für sich; schalte für andere nichts ein, was sie nicht selbst wollen und verstehen. Je größer und fremder der Kreis und je regelmäßiger das Angebot, desto eher sieht es nach einem Dienst aus. Beachte das Datenschutzrecht (unten). |
| **Du bietest kindly anderen in einem beruflichen oder geschäftlichen Rahmen an**, mit den Funktionen im Auslieferungszustand. Dazu zählen auch ein Verein oder eine Einrichtung ohne Gewinnabsicht und ein kostenloses Angebot. | Nach Einschätzung des Projekts ein Tagebuch für Lebensstil und Wohlbefinden und kein Medizinprodukt, **solange du es auch so beschreibst und bewirbst**. Sicher ist das nicht: Lass die oben genannten Grenzfälle prüfen oder schalte sie ab. Die Pflichten des Datenschutzrechts für Gesundheitsdaten gelten in vollem Umfang ([Sicherheit und Datenschutz](handbuch/06-sicherheit-und-datenschutz.md)). |
| **Du bietest kindly anderen in einem solchen Rahmen an und schaltest medizinnahe Funktionen ein**, oder du bewirbst es mit einem medizinischen Nutzen. | **Nicht ohne Rechtsrat und nicht ohne Konformitätsbewertung.** Du gibst der Software damit selbst einen medizinischen Zweck und stellst sie anderen bereit. Dann treffen dich die Pflichten der Verordnung, je nach Funktion mit Benannter Stelle (Regel 11). Dass du kein Geld nimmst, ändert daran nichts. |
| **Eine Praxis, Klinik oder Beratungsstelle setzt kindly ein, um über Diagnose oder Behandlung zu entscheiden**, oder betreut Menschen damit aus der Ferne. | Das ist ein medizinischer Zweck. Dafür ist kindly nicht bestimmt und nicht zugelassen, und für Gesundheitseinrichtungen und Ferndienste gilt die Verordnung auch ohne Abgabe (oben, Nr. 3). Die Fachkonten sind dafür gedacht, dass eine Person einer Fachperson **zeigt**, was sie selbst festgehalten hat, so wie sie ein Tagebuch mitbrächte. |

Drei Dinge gelten in jedem Rahmen:

- **kindly ersetzt keine ärztliche oder psychotherapeutische Untersuchung oder Behandlung.** Bei Beschwerden,
  in einer Krise oder vor einer Änderung an Medikamenten wende dich an eine Fachperson.
- **Werte können fehlen oder falsch sein.** Sie kommen aus Verbrauchergeräten und aus Importen, die brechen
  können, wenn ein Anbieter etwas ändert.
- **Die Software kommt ohne Gewährleistung**, soweit das Gesetz das zulässt (Abschnitte 15 und 16 der
  Lizenz). Wer kindly für andere betreibt, haftet ihnen gegenüber nach allgemeinem Recht selbst.

### Angrenzendes Recht

- **Datenschutz (DSGVO):** Die DSGVO gilt nicht für die Verarbeitung durch natürliche Personen „zur Ausübung
  ausschließlich persönlicher oder familiärer Tätigkeiten“ (Art. 2 Abs. 2 Buchst. c), also ohne Bezug zu
  einer beruflichen oder wirtschaftlichen Tätigkeit (Erwägungsgrund 18). Gerichte legen das eng aus. Sobald
  dein Betrieb darüber hinausgeht, bist du Verantwortlicher, und Gesundheitsdaten sind besonders geschützt
  (Art. 9).
- **KI-Verordnung der EU** (Verordnung (EU) 2024/1689): Der Assistent in kindly ist nach der Installation
  aus und arbeitet nur mit einem eigenen Schlüssel des Betreibers. Wer KI rein persönlich und nicht beruflich
  nutzt, hat als Betreiber keine Pflichten aus der Verordnung (Art. 2 Abs. 10). Wer den Assistenten anderen
  anbietet, sollte auch dieses Recht prüfen lassen, vor allem die Transparenzpflichten (Art. 50) und, falls
  die Software ein Medizinprodukt wäre, die Regeln für Hochrisiko-KI (Art. 6 Abs. 1, Anhang I).

### Quellen

- Verordnung (EU) 2017/745 über Medizinprodukte: Erwägungsgrund 19; Art. 1, 2, 5, 6, 7; Anhang VIII Regel 11.
- MDCG 2019-11 rev. 1 (Juni 2025): Leitlinie zur Einordnung und Klassifizierung von Software.
- Bekanntmachung der Kommission 2022/C 247/01: Leitfaden für die Umsetzung der Produktvorschriften der EU
  („Blue Guide“), Abschnitt 2.2.
- Medizinprodukterecht-Durchführungsgesetz (MPDG); Verordnung (EU) 2016/679 (DSGVO); Verordnung (EU)
  2024/1689 (KI-Verordnung).

## Weiterlesen

- [Installationsanleitung](install/de.md)
- [Handbuch](handbuch/README.md): Bedienung, Verwaltung, Betrieb, Sicherheit, Entwicklung
- [Architekturentscheidungen](adr/)
- [Mitmachen](../CONTRIBUTING.md) · [Sicherheitslücken melden](../SECURITY.md)
