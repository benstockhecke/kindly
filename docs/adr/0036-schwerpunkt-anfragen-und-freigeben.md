# ADR-0036: Fachleute fragen ihren Schwerpunkt an, die Person gibt ihn frei

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Bisher hatte jede Fachrolle eine feste Liste von Werten, die sie zuerst sieht (ADR-0035). Ben hat festgelegt:
- Fachleute sollen diese Liste selbst zusammenstellen können.
- Die Person, die freigibt, muss zustimmen.
- Zu jedem angefragten Wert soll die Fachperson einen Grund angeben können, damit die Person beurteilen kann, ob das passt.

## Entscheidung

- **Anfrage (`share_request`), eine offene je Freigabe:**
  - Die Fachperson wählt bis zu 12 Werte in einer Reihenfolge und schreibt zu jedem einen Grund (höchstens 200 Zeichen).
  - Liegt ein Wert außerhalb der freigegebenen Bereiche, ist der Grund Pflicht. Sonst ist er freiwillig.
  - Erneutes Senden ersetzt die Anfrage; die Fachperson kann sie auch zurückziehen.
- **Entscheidung der Person:**
  - Sie sieht jeden Wert mit dem Grund und dem Bereich und kann Werte einzeln abhaken.
  - Werte aus neuen Bereichen sind markiert, mit dem ausdrücklichen Hinweis, dass die Freigabe den **ganzen Bereich** öffnet. Die Datenbank gibt nur bereichsweise frei, nicht wertweise.
  - „Freigeben“ schreibt den vereinbarten Schwerpunkt (`share.focus`) und ergänzt die nötigen Bereiche. „Ablehnen“ löscht die Anfrage, sonst ändert sich nichts.
  - Unter „Ändern“ kann die Person den Schwerpunkt jederzeit zurücknehmen. Dann gilt wieder der übliche der Rolle.
- **Anzeige:**
  - Der vereinbarte Schwerpunkt ersetzt den der Rolle, in der Personenansicht und auf der Startseite der Fachperson, mit den Gründen.
  - Die Spalten der Übersicht beginnen mit den Werten der Rolle und werden um die vereinbarten ergänzt.
- **Absicherung in der Datenbank:**
  - Row-Level Security: Anfragen schreibt, ändert und löscht nur die lesende Person einer aktiven Freigabe. Die freigebende Person liest und löscht sie (entscheidet). Sonst sieht sie niemand.
  - `share.focus` ändert nur die freigebende Person: Der Trigger `share_guard` umfasst jetzt auch diese Spalte.
- **Nur Fachkonten** fragen an. Private Konten und Gäste mit Link nutzen den Schwerpunkt der gewählten Beziehung.
- **Datenexport:** Er enthält den vereinbarten Schwerpunkt und die eigenen offenen Anfragen.

Nebenbei, aus derselben Rückmeldung:
- **Klare Namen für Energiewerte:** „Energieverbrauch gesamt (Ruhe + Bewegung, Garmin)“, „… durch Bewegung“, „… in Ruhe (Grundumsatz)“ und „… im Training“. Garmin liefert Verbrauch, nicht Aufnahme; sobald Ernährungsdaten kommen, steht dem eine „Energieaufnahme“ gegenüber.
- **Laufender Tag:** Garmins Tageszusammenfassung des heutigen Tages wächst noch. Sie geht erst in die Analysen ein, wenn der Tag vorbei ist. Sonst fällt der letzte Punkt jedes Verlaufs ab und zieht den Trend nach unten.

## Alternativen

- **Fachleute stellen ohne Zustimmung zusammen** (nur die Reihenfolge, sichtbar bleibt das Freigegebene): Das ist einfacher, widerspricht aber Bens Vorgabe, dass die Person zustimmt.
- **Freigabe je Wert statt je Bereich:** Das wäre feiner, verlangt aber neue Regeln in der Datenbank für jede Tabelle und jeden abgeleiteten Wert. Das ist zurückgestellt; der Hinweis „ganzer Bereich“ macht die Folge ehrlich sichtbar.
- **Neue Freigaben ohne bestehende Freigabe anfragen** (Fachperson sucht eine Person per E-Mail): Daran ließe sich ablesen, wer ein Konto hat. Verworfen; die Anfrage gibt es nur innerhalb einer bestehenden Freigabe.

## Folgen

- Mehr Kontrolle und Nachvollziehbarkeit für die Person: Sie sieht, wofür ein Wert gebraucht wird.
- Es gibt noch keine Benachrichtigung per E-Mail; die Anfrage erscheint unter „Freigaben“.
- Offene Anfragen verfallen nicht. Sie enden mit der Freigabe.
