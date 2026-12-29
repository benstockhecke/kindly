# ADR-0037: Ganze Bereiche als Standard, einzelne Werte optional

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Freigaben galten bisher für ganze Bereiche (ADR-0014). Ben hat festgelegt: Das bleibt der Standard, soll aber optional feiner einstellbar sein, bis auf einzelne Werte.

## Entscheidung

- **Zwei neue Felder an der Freigabe:** `limited_domains` (beschränkte Bereiche) und `only_values` (ausgewählte Werte).
  - Ein Bereich ist ganz freigegeben, solange er nicht in `limited_domains` steht.
  - Ein beschränkter Bereich zeigt nur die ausgewählten Werte.
- **Die Datenbank prüft das selbst.** Alle Leseregeln für geteilte Daten (angemeldete Personen und Gäste mit Link) wenden dieselbe Regel an:
  - **Werte und Episoden** sind sichtbar, wenn einer ihrer Bereiche freigegeben ist und dieser Bereich entweder ganz freigegeben ist oder der Wert ausgewählt wurde.
  - **Rohdaten** sind nur sichtbar, wenn keiner der Bereiche ihres Datentyps beschränkt ist. Ein Rohdatensatz, etwa Garmins Tageszusammenfassung, enthält alle Werte des Typs und würde sonst Nicht-Ausgewähltes zeigen.
  - **Gruppierung der Nächte und Trainings:** nur, wenn ihr Bereich ganz freigegeben ist oder eine Episode dieses Bereichs ausgewählt wurde.
  - Python spiegelt die Regel in `Share.shows`.
  - Nur die freigebende Person ändert die neuen Felder; der Trigger `share_guard` umfasst sie.
- **Oberfläche:**
  - Beim Anlegen und Ändern gibt es ein eingeklapptes „Feiner einstellen (optional)“: je Bereich „nur die angehakten Werte“.
  - Bei Schwerpunkt-Anfragen (ADR-0036) wird ein neuer Bereich standardmäßig ganz freigegeben; mit „nur diesen Wert“ nur der einzelne Wert.
  - Ist ein Bereich schon beschränkt, wird ein angefragter Wert zu den ausgewählten hinzugefügt.
  - Die Karte der Freigabe zeigt „(nur ausgewählte Werte)“.

## Alternativen

- **Nur Werte, keine Bereiche:** Das ist für die meisten zu kleinteilig und verlangt bei jedem neuen Wert einer Quelle eine neue Freigabe. Verworfen, Bens Vorgabe ist Bereich als Standard.
- **Beschränkung je Freigabe statt je Bereich:** Das ist einfacher, zwingt aber alle Bereiche einer Freigabe auf Einzelwerte. Verworfen.

## Folgen

- Feinere Kontrolle für die Person, ohne den einfachen Weg zu verkomplizieren.
- In einem beschränkten Bereich entfallen die Rohdaten (Punkt „Quellen und Geräte“).
- Abgeleitete Werte der Analyse werden geteilt nicht gezeigt, also gibt es keinen Umweg über sie.
