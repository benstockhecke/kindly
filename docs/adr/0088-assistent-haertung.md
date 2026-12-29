# ADR-0088: Assistent – drei weitere Härtungen gegen Prompt Injection

- Status: Angenommen; die Bestätigung teilweise ersetzt durch [ADR-0101](0101-forschungswissen-ohne-fremden-text.md)
- Datum: 2026-12-07
- Ergänzt: [ADR-0085](0085-assistent-schutz-vor-prompt-injection.md), [ADR-0087](0087-gedaechtnis-und-forschungswissen.md)

## Kontext

Die Übersicht der Schutzstellen (ADR-0085, ADR-0087) nannte drei mögliche nächste Härtungen. Ben: „Setze alle um.“

## Entscheidung

### 1. Fremde Namen aus Lebensmittel-Datenbanken werden bereinigt (`assistant/foreign.py`)

Das war der schwächste Punkt. Produktnamen aus fddb und YAZIO legen andere Nutzer an, und sie erreichen den Assistenten direkt, der Datenzugriff hat. Bisher waren sie nur als fremder Text gekennzeichnet, ein Schutz allein über die Anweisung. Jetzt bereinigt kindly vor der Übergabe im Code:
- **Zeichen:** unsichtbare und Steuerzeichen entfernt, Leerräume zusammengezogen.
- **Länge:** Namen höchstens 80, Mahlzeiten 40, Mengen 30, Uhrzeiten 10 Zeichen.
- **Ganz ausgeblendet** („[name hidden]“) wird ein Name, der mehr als ein Name zu sein scheint:
  - Links, Adressen, Domains, Code-Zeichen;
  - mehr als 14 Wörter;
  - Wörter, die eine Maschine ansprechen oder eine Handlung verlangen, etwa „ignoriere“, „Anweisung“, „System“, „Assistent“, „merke“, „sende“, „Passwort“ (deutsch und englisch).
- **Zahlen bleiben:** Energie und Nährstoffe stehen weiter neben dem Namen. Nur die Wörter verschwinden.

Seltene Fehlalarme bei harmlosen Namen nehmen wir in Kauf, etwa bei einem Produkt mit „System“ im Namen.

### 2. Suchfragen werden ein zweites Mal geprüft

Vor dem Absenden prüft ein kleines Modell jede Frage an den Rechercheur (`data.QUESTION_CHECK`). Es sieht nur die Fragen, sonst nichts.
- Nicht allgemein sind:
  - Namen, Wohn- oder Arbeitsorte, Daten von Ereignissen;
  - eigene Werte oder Umstände („mein Puls von 52“);
  - Werte zusammen mit Alter, Geschlecht oder anderen Merkmalen, die zusammen eine Person beschreiben.
- Allgemein sind Themen und Spannen („Ruhepuls bei über 60-Jährigen“).
- Weist die Prüfung eine Frage ab oder schlägt sie fehl, geht keine Frage hinaus. Im Zweifel wird also nicht gesucht.
- Höchstens drei Abweisungen je Antwort, gegen Endlosschleifen.
- Die Prüfung im Code (keine Links, keine E-Mail-Adressen, keine langen Zahlen) bleibt davor bestehen.

### 3. Gemeinsames Forschungswissen erst nach Bestätigung

Eine geprüfte Aussage (ADR-0087) wird erst genutzt, wenn eines von beiden zutrifft:
- **Ihre Veröffentlichung taucht in einer zweiten, getrennten Recherche wieder auf**, also in einer späteren Antwort, nicht in derselben. Dann zählt jede Aussage zu dieser Veröffentlichung einen Fund mehr.
- **oder die Verwaltung gibt sie frei:** Verwaltung → Wissen → „Wartet auf Bestätigung“ → „Freigeben“.

Gespeichert wird nur die Zahl der Funde, nie, wer gefragt hat. Der gemeinsame Speicher bleibt ohne Personenbezug.

**Grenze:** Ob zwei Funde von verschiedenen Personen stammen, prüft kindly nicht. Dafür müsste es festhalten, wer gefragt hat. Eine Person, die zweimal nach demselben Thema fragt, bestätigt also selbst. Die Aussage hat aber schon die Prüfung an der offiziellen Studie bestanden. Vor einer Vermarktung soll die fachliche Freigabe die einzige Bestätigung werden.

## Folgen

- **Kosten:** ein zusätzlicher kleiner Aufruf je Recherche, die Fragenprüfung.
- **Anlaufzeit:** In der Beta mit wenigen Nutzern füllt sich der Speicher langsamer, bis Fragen wiederkehren oder freigegeben wird.
- **Tests (nachgebaute Anbieter):**
  - Präparierte Namen werden ausgeblendet, Zahlen bleiben.
  - Eine Frage über die Person geht nicht hinaus, eine allgemeine schon.
  - Die Fragenprüfung sieht nur die Fragen.
  - Eine Aussage ist erst nach dem zweiten Fund oder der Freigabe nutzbar.
