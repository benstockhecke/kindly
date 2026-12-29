# ADR-0136: Stufe C auch auf eigene Entscheidung der Person

- Status: Angenommen, hinter demselben Schalter wie ADR-0135 (aus); in der Produktion nur mit CE-Kennzeichnung
- Datum: 2026-12-09
- Auftrag: Ben am 2026-12-09: „Ich will bei C, dass auch der Nutzer entscheiden darf, dass kindly das selber anpassen darf“

## Kontext

ADR-0135 ließ kindly nur Pläne anpassen, bei denen eine Fachperson das erlaubt und einen Rahmen gesetzt hat. Wer selbst trainiert, ohne Fachperson, hatte keinen Weg dazu.

## Entscheidung

- **Eigene Pläne:** Beim Anlegen eines Trainingsplans kann die Person „kindly darf Wiederholungen und Gewicht anpassen“ ankreuzen und den Rahmen selbst setzen (Voreinstellung 80–120 %, möglich 50–150 %). Bei einem schon laufenden eigenen Plan geht das über „kindly die Menge anpassen lassen“.
- **Beenden jederzeit, auf jedem Plan:** „Anpassen beenden“ setzt `adapt.off`. Der Plan gilt dann wieder wie geschrieben; die bisherigen Wochen bleiben für den Verlauf und die Fachperson sichtbar. Wieder starten beginnt die laufende Woche bei 100 %.
- **Plan einer Fachperson:** Die Person kann das Anpassen beenden und im Rahmen der Fachperson wieder starten. Hat die Fachperson es nicht erlaubt, kann die Person es dort nicht einschalten. Sonst würde kindly einen Plan verändern, den die Fachperson bewusst fest geschrieben hat.
- Regel, Sicherheitspause bei Gedanken an Selbstverletzung und „Menge der letzten Woche behalten“ sind dieselben wie in ADR-0135.

## Was wir dafür aufgeben

- Ohne Fachperson schaut niemand fachlich auf den Rahmen. Die Grenzen 50–150 % und der Schritt von höchstens 5 % mehr pro Woche bleiben deshalb fest.
- Regulatorisch ändert sich nichts: Es bleibt ein Medizinprodukt (ADR-0135), für Laien eher strenger zu bewerten.
