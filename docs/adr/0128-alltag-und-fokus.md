# ADR-0128: Alltag und Fokus (Zielgruppe Z6, ADHS bei Erwachsenen)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z6

## Kontext

Erwachsene mit ADHS brauchen vor allem zweierlei:
- einen Ort, an dem der Tag mit Terminen, Aufgaben und Einnahmen zusammensteht;
- für das Gespräch mit der Psychiatrie den Verlauf von Schlaf, Stimmung und Einnahmezeiten.

Der Name des Themas soll keine Diagnose sein.

## Entscheidung

- **Thema `adhd`**, sichtbar als „Alltag und Fokus“, mit dem neuen Baustein „Heute auf einen Blick“ (App `focus`).
- **Seite „Heute auf einen Blick“:**
  - eigene Termine und die der verbundenen Kalender (Google, Outlook, iCal);
  - Aufgaben-Zahlen aus Todoist und ClickUp (offen, überfällig, erledigt; nie der Text, ADR-0090);
  - die Medikamente des Tages mit geplanten Zeiten und tatsächlicher Einnahmezeit;
  - zwei Knöpfe zu Kalender und Tagebuch.
  - Sie steht als Tageseintrag in „Heute“.
- **Verlauf über zwei Wochen:** Je Tag stehen die Einnahmezeiten neben Schlaf, Ruhepuls und Stimmung, ohne Bewertung und mit dem Satz „Ob und wie ein Medikament wirkt, besprichst du mit deiner Ärztin.“
- **`KINDLY_MED_EFFECT_VIEWS`** (aus) schaltet den Vergleich „Tage mit und ohne Einnahme“ frei.
  - Er zeigt Mittelwerte für Schlaf, Ruhepuls und Stimmung, je mindestens 5 Tage, mit dem Hinweis, dass das keine Bewertung des Medikaments ist.
  - Er liegt hinter dem Schalter, weil er nahe an der Bewertung einer Therapie liegt.
- **Bogen „Psychiatrie“:** Einnahmezeiten je Tag, Schlaf, Ruhepuls, Stimmung, Energie, erledigte Aufgaben, Medikamente und Fragebögen.
- **Fragebogen: keiner.**
  - Die übliche Selbsteinschätzungsskala für Erwachsene (ASRS v1.1, WHO) ist urheberrechtlich geschützt. Die Bedingungen für eine Nutzung in einer App sind nicht geklärt.
  - Laut Auftrag gilt „im Zweifel weglassen“. Die Lizenzfrage liegt bei Ben (Abschnitt 4.4).

## Alternativen

- **Eine eigene Aufgabenliste in kindly:** verworfen. Die Aufgaben liegen in Todoist oder ClickUp; kindly liest nur Zahlen und doppelt nichts.
- **Den Vergleich mit/ohne ohne Schalter zeigen:** verworfen, siehe oben.

## Konsequenzen

- Der neue Schalter steht in `docs/zweckbestimmung.md` und in `compose.release.yaml` (Voreinstellung aus).
- Der Einstieg schlägt für dieses Thema zuerst Kalender und Aufgaben-Apps als Datenquellen vor.

## Regulatorik

- **Zweckbestimmung:** passt: sammeln, nebeneinander anzeigen, teilen.
- **Medizinprodukt:**
  - Ohne Schalter: grün.
  - Mit Schalter: gelb. Ein Vergleich mit und ohne Medikament kann als Wirksamkeitsbewertung gelesen werden; der Schalter bleibt aus bis zur anwaltlichen Prüfung (Abschnitt 4.2).
- **Neue Empfänger:** keine.
- **DSFA:** keine Änderung.
