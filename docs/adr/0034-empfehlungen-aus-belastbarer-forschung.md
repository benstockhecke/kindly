# ADR-0034: Empfehlungen aus belastbarer Forschung

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Ben möchte, dass kindly Empfehlungen zur Verbesserung gibt, aber keine Therapieempfehlungen. Die Empfehlungen sollen sich immer auf qualifizierte wissenschaftliche Ergebnisse stützen, und kindly soll davon ausgehen, dass Nutzerinnen und Nutzer mehr darüber erfahren wollen.

## Entscheidung

- **Kuratierte Liste** in `analysis/advice.py`. Jede Empfehlung hat:
  - einen kurzen Vorschlag in einladender Sprache („Wenn es dir möglich ist …“),
  - „Mehr erfahren“: was gefunden wurde, wie sicher es ist und was es nicht zeigt (Beobachtung statt Ursache),
  - die Art des Belegs: Leitlinie, Konsenserklärung, Metaanalyse oder große Kohortenstudie,
  - die Bedingung, wann kindly sie zeigt,
  - die vollständigen Quellen mit DOI, jede über doi.org/Crossref geprüft.
- **Nur passende Empfehlungen:** Gezeigt werden sie unter „Was dir guttun könnte“ auf der Seite „Analysen“, und nur die, deren Bedingung die eigenen Daten der letzten 7 Tage erfüllen. Die Seite „Was helfen kann“ listet alle.
- **Die fünf Empfehlungen zum Start:**

  | Empfehlung | Bedingung | Quelle |
  |---|---|---|
  | Sieben Stunden Schlaf oder mehr | 7-Tage-Mittel unter 7 h | AASM/SRS-Konsens (Watson et al. 2015) |
  | Regelmäßige Schlafzeiten | SRI des letzten Monats unter 74, dem unteren Viertel der UK Biobank (Median 81) | Windred et al. 2024; Phillips et al. 2017 |
  | Mehr Schritte | 7-Tage-Mittel unter 7.000 | Metaanalyse Paluch et al. 2022 |
  | 150 Minuten Bewegung pro Woche | moderate plus doppelte intensive Minuten unter 150 | WHO-Leitlinie 2020 (Bull et al. 2020) |
  | Zeit zum Erholen | HRV unter bzw. Ruhepuls über dem Normalbereich | Pietilä et al. 2018 (Alkohol und nächtliche HRV) |

- **Grenzen:**
  - keine Diagnosen, keine Medikamente, keine Behandlung von Krankheiten,
  - keine Empfehlungen zur CPAP-Therapie (das ist Therapie),
  - bei Beschwerden der Hinweis auf Ärztin oder Arzt,
  - Empfehlungen für Erwachsene, ohne Leistungs- oder Gewichtsziele,
  - keine Benachrichtigungen.

## Alternativen

- **Frei formulierte Tipps ohne Quelle:** Sie wären nicht überprüfbar und widersprächen Bens Vorgabe.
- **Generierte Empfehlungen (KI):** Quellen und Grenzen wären nicht sicher einzuhalten, und kindly müsste Daten nach außen geben.
- **Feste Zielwerte („10.000 Schritte“):** Die Forschung zeigt Abflachung und Altersunterschiede, kein festes Ziel. Ziele erzeugen Druck (Konzept Selbstfürsorge).

## Begründung

Eine Empfehlung mit offener Quelle, Bedingung und den Grenzen ihrer Aussage respektiert die Person (Kompetenz, Autonomie) und bleibt ein Wellness-Hinweis statt Medizin (MDR). Die Schwellen stammen aus den Studien selbst, nicht aus Bauchgefühl.

## Konsequenzen

- Neue Empfehlungen brauchen eine geprüfte Quelle der genannten Art, eine Bedingung aus eigenen Daten und einen Text „Mehr erfahren“. Der Test prüft, dass jede Empfehlung eine DOI-Quelle hat.
- Die Liste soll regelmäßig gegen neue Leitlinien geprüft werden.
