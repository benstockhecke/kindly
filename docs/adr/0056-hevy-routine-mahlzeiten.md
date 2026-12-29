# ADR-0056: Trainingsplan als Hevy-Routine, Mahlzeiten-Ansicht

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Trainer und Physiotherapeuten wollen einen Trainingsplan vorschlagen, den die Person in ihrer Trainings-App (Hevy) direkt nutzen kann. Ernährungsberaterinnen wollen die Mahlzeiten sehen, nicht nur Tagessummen. Bisher hat kindly Quellen nur gelesen.

## Entscheidung

1. **Aufgabenart „Trainingsplan“** im Plan (ADR-0051): Name, bis zu sechs Übungen mit Sätzen, Wiederholungen und Gewicht, Tage und Erinnerung. Fachleute schlagen ihn vor wie andere Aufgaben.
2. **„Als Routine in Hevy anlegen“** – der erste schreibende Zugriff auf eine Quelle, nur auf ausdrücklichen Klick der Person:
   - Die Webanwendung legt einen Auftrag an (`SourceAction`, RLS nur eigene Zeilen). Den Schlüssel liest sie nicht; das kann nur der Worker (ADR-0006).
   - Der Worker findet wartende Aufträge über die Regel `worker_pending`, arbeitet im Kontext der Person und schickt `POST /v1/routines` an Hevy.
   - Die Übungen werden **nach Namen** den eigenen Übungsvorlagen der Person in Hevy zugeordnet (aus den synchronisierten Rohdaten). Zuerst gilt der genaue Name, sonst die einzige Vorlage, die ihn enthält. Was nicht passt, wird **genannt, nicht geraten**.
   - Das Ergebnis (angelegt, nicht gefunden, abgelehnt) steht bei der Aufgabe.
3. **Mahlzeiten** (`/values/meals/`):
   - die Einträge des fddb-Tagebuchs je Tag, nach Mahlzeit gruppiert, mit kcal, Fett, Kohlenhydraten und Eiweiß je Mahlzeit und Tag;
   - gelesen aus den Rohdaten, weil das gemeinsame Modell nur Tagessummen hält;
   - auf der Fachseite die letzten sieben Tage, wenn „Ernährung“ ganz geteilt ist. Bei eingeschränkten Bereichen sind Rohdaten nie lesbar (ADR-0037).

## Alternativen

- **Übungsauswahl aus der Hevy-Vorlagenliste im Formular:** genauer, aber die Fachperson sieht die Vorlagen der Person nicht. Freitext mit Zuordnung ist der einfache Weg.
- **Routine bei Annahme automatisch anlegen:** Das ist bequem, aber ein Schreibzugriff ohne ausdrücklichen Klick. Deshalb nicht.

## Konsequenzen

- Hevy-Schlüssel müssen Schreibrechte haben. Ein persönlicher API-Schlüssel (Pro) hat sie. Bei OAuth wäre der Scope `modify-routine` nötig.
- Die Form der Antwort von Hevy (`{"routine": [{"id"}]}`) ist nach der Dokumentation angenommen, aber nur synthetisch getestet. Den ersten echten Lauf muss Ben anstoßen.
