# ADR-0124: Weniger Alkohol (Zielgruppe Z2), Bereich „Genussmittel“

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z2

## Kontext

Menschen, die weniger trinken wollen, sollen ihre Getränke einfach notieren und neben ihren Nächten sehen können. Das soll ruhig geschehen, ohne Moral und ohne Zähler. Zu entscheiden war auch, in welchen Bereich die Werte gehören.

## Entscheidung

- **Neues Thema `alcohol`** („Weniger Alkohol“), mit dem neuen Baustein „Getränke“ und der App `consumption`.
- **Eintrag:**
  - Je Tag Standardgläser von Bier (0,5 l, 5 %), Wein (0,2 l, 12 %), Sekt (0,1 l, 11 %) und Spirituosen (4 cl, 40 %).
  - Daraus werden Gramm Alkohol (ml × Vol.-% × 0,8) und Standardgläser zu je 10 g (`kindly:alcohol.grams`, `kindly:alcohol.drinks`).
  - „An diesem Tag nichts“ speichert 0 g. Das ist ein bekannter Tag, kein fehlender.
- **Bereich: neu „Genussmittel“** (`consumption`, angezeigt als „Alkohol und Tabak“), nicht „Ernährung“. Gründe:
  1. Freigaben wirken je Bereich. Wer seine Ernährung mit einer Ernährungsberatung teilt, soll nicht ungewollt auch das Trinken teilen.
  2. Rauchstopp (Z8) und Suchtberatung (Z10) gehören in denselben Bereich und lassen sich so gemeinsam und getrennt von allem anderen freigeben.
  3. Die Analyse bildet eine eigene Familie „Alkohol und Tabak“ und paart sie nicht mit Ernährung.
- **fddb:** Wo jemand Getränke im Ernährungstagebuch notiert, zeigt die Seite an Tagen ohne eigenen Eintrag den Alkohol von dort (`kindly:nutrition.alcohol`, gekennzeichnet). Gespeichert bleibt er im Bereich Ernährung.
- **Selbstversuch:** Die Vorlage „Vier Wochen ohne Alkohol“ (28 Tage) beobachtet Schlaf, Ruhepuls, HRV und die Gramm. Die Vorlagen „Kein Alkohol am Abend“ und „Zwei Tage pro Woche ohne“ werden auch mit diesem Thema angeboten.
- **Erwartbarer Zusammenhang:** Alkohol am Abend und die Nachtwerte am Folgetag (Schlaf, Puls, HRV, CPAP) gelten als erwartbar (`Constructed`, Versatz 1 Tag, nur in dieser Richtung). Das ist physiologisch bekannt und kein Befund über die Person.
- **Hinweis bei sehr hohem Konsum:**
  - Erst ab mehr als 280 g in sieben Tagen (im Schnitt über 40 g am Tag) erscheint ein ruhiger Satz mit Beratungsstellen (suchthilfeverzeichnis.de) und der Sucht & Drogen Hotline.
  - Es gibt keine Diagnose, keine Ampel und keine Bewertung kleinerer Mengen. Die Schwelle liegt bewusst weit über den Richtwerten für risikoarmen Konsum, damit kindly nicht mahnt.
- **Bogen „Beratung“:** Getränke pro Woche (Gramm, Standardgläser, eingetragene Tage, davon ohne Alkohol) neben Schlaf, Ruhepuls, HRV, Drang und Stimmung. Den Bogen nutzt auch Z10.
- Die Seite zeigt Abende und die Nächte danach als Tabelle. „Getränke heute“ steht als Tageseintrag in „Heute“ (ADR-0123).

## Alternativen

- **Bereich „Ernährung“:** verworfen, siehe Grund 1. Die Werte wären mit jeder Ernährungsfreigabe sichtbar.
- **Wochenziele oder Zähler „Tage ohne Alkohol in Folge“:** verworfen. Das wären Serien und Druck (konzept/selbstfuersorge.md).
- **Richtwerte nach Geschlecht anzeigen:** verworfen. Das wäre eine Bewertung, und das Geschlecht der Person müsste erfragt werden.

## Konsequenzen

- Für die Freigaben gibt es einen neuen Bereich. Bestehende Freigaben enthalten ihn nicht; die Person wählt ihn bewusst.
- Der Bogen „Beratung“ ist für Z10 vorbereitet.

## Regulatorik

- **Zweckbestimmung:** passt: sammeln, anzeigen, mit dem eigenen Verlauf vergleichen, teilen. Es gibt keine Diagnose einer Abhängigkeit und keine Empfehlung einer Menge.
- **Medizinprodukt:** grün. Der Hinweis nennt nur Anlaufstellen. Er beruht auf einer festen Mengenschwelle, nicht auf einer Bewertung der Person.
- **Neue Empfänger:** keine.
- **DSFA:** Alkoholkonsum ist Gesundheitsdatum (Art. 9). Er liegt wie alle Einträge verschlüsselt unter Pseudonym, in einem eigenen Freigabebereich. `dsfa.md` nennt neue Bereiche nicht einzeln; keine Änderung nötig.
