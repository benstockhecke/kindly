# ADR-0009: Datenspende für Produktverbesserung und Algorithmen

- Status: Angenommen (2026-12-01), Entscheidungen an Claude delegiert. **Einschalten erst nach juristischer Prüfung und Datenschutz-Folgenabschätzung** (Abschnitt 6).
- Datum: 2026-12-01

## Kontext

Ben möchte Daten für künftige Produktverbesserungen und für die Entwicklung von Algorithmen behalten, auch über die Löschung eines Kontos hinaus. Das soll rechtskonform sein.

Rechtliche Ausgangslage (Einschätzung, keine Rechtsberatung):
- **Pseudonymisierte Daten** sind weiterhin personenbezogen (DSGVO, Erwägungsgrund 26). Anonym sind Daten erst, wenn niemand sie mit vernünftigem Aufwand einer Person zuordnen kann.
- **Unsere Rohdaten sind auch ohne Zuordnung nicht anonym.** Sie enthalten Konto-IDs bei den Quellen, Freitext, Foto-Links und genaue Zeitmuster, später auch GPS-Spuren. Bei wenigen Nutzern ist ohnehin fast jeder Datensatz zuzuordnen.
- **Gesundheitsdaten** (Art. 9) dürfen für einen neuen Zweck praktisch nur mit **ausdrücklicher Einwilligung** verarbeitet werden (Art. 9 Abs. 2 lit. a). Das gilt auch für das Anonymisieren selbst, denn es ist eine Verarbeitung.
- **Andere Rechtsgrundlagen tragen hier nicht:**
  - berechtigtes Interesse: gilt nicht für Art.-9-Daten;
  - Forschungsprivileg nach Art. 9 Abs. 2 lit. j mit § 27 BDSG: eng, und Produktentwicklung ist nicht sicher „wissenschaftliche Forschung“.
- **Eine Einwilligung** muss:
  - freiwillig sein: nicht an die Nutzung von kindly gekoppelt (Art. 7 Abs. 4);
  - für einen bestimmten Zweck gelten und informiert erteilt werden;
  - nachweisbar sein (Art. 7 Abs. 1);
  - jederzeit widerrufbar sein (Art. 7 Abs. 3).
- **Löschung:** Wer sein Konto löscht, verlangt die Löschung (Art. 17). Gespendete Daten dürfen nur bleiben, wenn die Einwilligung ausdrücklich auch für die Zeit nach der Kontolöschung erteilt wurde **und** weiter widerrufen werden kann.

## Entscheidung

Eine **freiwillige Datenspende** mit eigener Einwilligung, eigenem Datenbestand und eigenem Widerrufsweg.

### 1. Einwilligung

- **Opt-in als eigener Schritt beim Einrichten des Kontos**, nichts ist vorausgewählt:
  - zwei gleichwertige Knöpfe „Ja, alle Bereiche spenden“ und „Nein, danke“ (gleiche Größe, Farbe und Position, kein Drängen);
  - darunter „Bereiche einzeln wählen“;
  - wer den Schritt überspringt, spendet nicht.
- „Ja“ ist eine aktive, ausdrückliche Einwilligung für alle Bereiche, auch für die Zeit nach der Kontolöschung und für bereits importierte Daten. Der Text unmittelbar über den Knöpfen sagt das in einfachen Worten.
- Später jederzeit in den Einstellungen änderbar. kindly funktioniert ohne Spende vollständig, nichts wird davon abhängig gemacht.
- **Zweck konkret benannt:** „Verbesserung von kindly und Entwicklung von Auswertungsverfahren (Algorithmen)“. Eine Weitergabe an Dritte ist ausgeschlossen, oder sie bekommt eine eigene Einwilligung.
- **Getrennt wählbar:**
  - je Bereich (Sport, Ernährung, Gewohnheiten, Psyche …, ADR-0007);
  - ob die Spende **die Kontolöschung überdauert**.
- **Nachweis:** Gespeichert werden Version des Einwilligungstexts, Zeitpunkt, gewählte Bereiche und Spenden-ID, aber keine E-Mail-Adresse. Ein Widerruf wird ebenso protokolliert.
- **Fließtext** (Tagebücher) und **Freitextfelder** sind von der Spende ausgeschlossen.

### 2. Spendenbestand

- **Eigene Datenbank** `kindly_research` mit eigener Rolle.
  - Weder `kindly_web` noch `kindly_worker` dürfen dort lesen.
  - Ein eigener Übertragungsprozess schreibt hinein.
  - Später greift nur die Analyse darauf zu, nicht die Anwendung.
- **Eigene Spenden-ID** (zufällige UUID), nicht verknüpft mit Konto oder Pseudonym (ADR-0008). Die Zuordnung Pseudonym → Spenden-ID liegt nur in `kindly_data` und wird bei der Kontolöschung mitgelöscht.
- **Datensparsam übertragen** (Art. 5 Abs. 1 lit. c, Art. 25). Aus dem gemeinsamen Modell (ADR-0007), nicht aus den Rohdaten:
  - Entfernt werden Konto-IDs bei Quellen, Titel, Notizen, Beschreibungen, Links und Medien, Gerätenummern und GPS-Spuren (oder mindestens deren Start- und Zielbereich).
  - **Zeiten** bekommen je Spender eine zufällige, feste Verschiebung. Abstände, Wochentag und Tageszeit bleiben erhalten, das Kalenderdatum nicht.
  - Das Alter bleibt in groben Gruppen, wenn es später erfasst wird.
- Der Bestand bleibt **personenbezogen** (pseudonym) und wird so geschützt: Verschlüsselung, Zugriffsprotokoll, getrennte Sicherung.

### 3. Widerruf, auch ohne Konto

- **Bei Erteilung der Einwilligung** bekommt der Nutzer einen **Widerrufscode** (zufällig, 128 Bit) zum Aufschreiben oder Herunterladen. Gespeichert wird nur ein Hash, bei der Spenden-ID.
- **Mit Konto** widerruft der Nutzer in den Einstellungen.
- **Nach der Kontolöschung** widerruft er mit dem Code auf einer öffentlichen Seite. Ein Widerruf löscht alle Daten dieser Spenden-ID im Spendenbestand.
- **Ohne Code** kann niemand mehr feststellen, welche Daten zu wem gehören. Das sagt der Einwilligungstext offen.

### 4. Speicherdauer

- **5 Jahre** ab dem jeweiligen Datum eines Eintrags. Danach wird gelöscht oder nur noch als anonymes Ergebnis behalten (Abschnitt 5).
  Begründung: Speicherbegrenzung (Art. 5 Abs. 1 lit. e). 5 Jahre reichen für Langzeitverläufe und lassen sich leichter rechtfertigen als 10. Verlängern lässt sich später nur mit neuer Einwilligung.
- Wer keine Daten mehr beiträgt (Widerruf oder Kontolöschung ohne „überdauert“), dessen Spende wird sofort gelöscht.

### 5. Anonyme Ergebnisse

- **Zusammengefasste Werte** über genug Spender, mit Mindestgruppengröße (z. B. ≥ 10) und ohne Ausreißer-Einzelwerte, sind anonym. Sie dürfen dauerhaft bleiben, auch nach einem Widerruf.
- **Trainierte Algorithmen** sind keine Kopie der Daten. Ob sie personenbezogene Daten enthalten, hängt vom Verfahren ab. Bei Modellen, die Einzelfälle „auswendig“ lernen können, ist das zu prüfen. Der Einwilligungstext sagt, dass bereits trainierte Modelle nach einem Widerruf nicht zurückgerechnet werden.

### 6. Voraussetzungen vor dem Einschalten

1. **Juristische Prüfung** von Einwilligungstext, Datenschutzerklärung und Speicherdauer.
2. **Datenschutz-Folgenabschätzung** (Art. 35). Bei Gesundheitsdaten und neuen Verfahren ist sie sehr wahrscheinlich Pflicht.
3. **Nutzungsbedingungen jeder Quelle** prüfen: Darf ihre Daten nach dem Ende der Verbindung und für eigene Zwecke behalten werden? Jeder Adapter bekommt dazu ein Merkmal „Spende erlaubt“, standardmäßig aus. Nur freigegebene Quellen fließen in die Spende.
4. Eintrag ins **Verzeichnis der Verarbeitungstätigkeiten** (Art. 30).

## Alternativen

| Alternative | Warum nicht |
|---|---|
| **Pseudonymisierte Rohdaten nach der Kontolöschung behalten, ohne Einwilligung** | Rechtswidrig: Die Daten sind nicht anonym, und für Art.-9-Daten fehlt die Rechtsgrundlage. Hohes Bußgeld- und Vertrauensrisiko. |
| **Nur anonymisieren und dann behalten, ohne Einwilligung** | Schon das Anonymisieren ist eine Verarbeitung von Gesundheitsdaten und braucht eine Rechtsgrundlage. Echte Anonymität ist bei wenigen Nutzern kaum zu erreichen. |
| **Einwilligung als Bedingung für die Nutzung** | Nicht freiwillig (Art. 7 Abs. 4), die Einwilligung wäre damit unwirksam. |
| **Forschungsprivileg (§ 27 BDSG)** | Unsicher für Produktentwicklung, verlangt eine Interessenabwägung und Schutzmaßnahmen. Als alleinige Grundlage zu riskant. Kann juristisch geprüft werden, wenn echte Forschung, etwa mit einer Hochschule, dazukommt. |
| **Synthetische Daten statt Spende** | Gute Ergänzung für die Entwicklung. Sie aus echten Daten zu erzeugen braucht aber dieselbe Rechtsgrundlage und ersetzt die Spende deshalb nicht. |

## Konsequenzen

- **Kein Effekt auf heutige Daten:** Daten von Nutzern ohne Einwilligung werden wie bisher vollständig gelöscht. Auch nach Einführung der Spende gilt sie nur für Daten ab der Einwilligung, oder rückwirkend, wenn der Text das ausdrücklich so sagt.
- **Neue Bestandteile:**
  - dritte Datenbank, Übertragungsprozess, Einstellungsseite, öffentliche Widerrufsseite;
  - Einwilligungsprotokoll, Merkmal „Spende erlaubt“ je Adapter.
- **Abhängigkeit:** Die Spende baut auf dem gemeinsamen Modell (ADR-0007) auf, nicht auf den Rohdaten. Sie kommt also frühestens mit Baustein 2.
- **Kontolöschung** (ADR-0008): Hat der Nutzer „überdauert“ gewählt, bleibt der Spendenbestand. Gelöscht wird nur die Zuordnung Pseudonym → Spenden-ID, und zwar mit dem Pseudonym.

## Opt-out (Bens Wunsch, 2026-12-01) – nicht umgesetzt

Ben wollte die Spende als Opt-out, mit allen Bereichen aktiv, und das Risiko bewusst tragen. Claude setzt das nicht um:
- **Opt-out ist keine Einwilligung.** Stillschweigen, Untätigkeit oder vorangekreuzte Kästchen gelten ausdrücklich nicht als Einwilligung (DSGVO Erwägungsgrund 32; EuGH C-673/17 „Planet49“). Für Gesundheitsdaten muss sie zudem *ausdrücklich* sein (Art. 9 Abs. 2 lit. a).
- **Damit fehlt jede Rechtsgrundlage.** Die Spende wäre dann rechtswidrige Verarbeitung von Gesundheitsdaten Dritter, und nach einer Kontolöschung würde sie das Löschverlangen (Art. 17) unterlaufen.
- **Das Risiko trägt nicht nur Ben:**
  - Betroffen sind die Nutzer, deren sensible Daten gegen ihren Löschwunsch bleiben.
  - Bußgeld (Art. 83 Abs. 5) und Schadensersatz (Art. 82) treffen den Betreiber.
  - Eine Aufsichtsbehörde kann die Löschung des ganzen Bestands anordnen. Dann ist er auch für die Produktentwicklung verloren, die er ermöglichen sollte.

**Stattdessen umgesetzt (Abschnitt 1):** Die Spende wird ein **eigener, gut sichtbarer Schritt beim Einrichten des Kontos**, mit zwei gleichwertigen Knöpfen: „Ja, alle Bereiche spenden“ und „Nein, danke“. Darunter steht „Bereiche einzeln wählen“. Ein Klick auf „Ja“ ist eine aktive, ausdrückliche Einwilligung für alle Bereiche. Das kommt dem Ziel „alle Bereiche, möglichst viele Spender“ am nächsten. Später kann sie jederzeit in den Einstellungen geändert werden.

## Entscheidungen zu den offenen Fragen (Claude, 2026-12-01, von Ben delegiert)

1. **Speicherdauer:** 5 Jahre je Eintrag statt 10 (Abschnitt 4).
2. **Rückwirkend:** Ja. Die Einwilligung umfasst auch bereits importierte Daten, der Einwilligungstext sagt das ausdrücklich. Das bringt sofort einen nutzbaren Bestand. Wer nur ab heute spenden möchte, wählt das unter „Bereiche einzeln wählen“.
3. **Zugriff:** Nur der Betreiber von kindly, für den genannten Zweck. Dienstleister (z. B. Hosting) nur mit Auftragsverarbeitungsvertrag (Art. 28) und ohne eigene Zwecke. Keine Weitergabe an Dritte für deren Zwecke. Soll das später sein (z. B. eine Hochschule), braucht es eine eigene Einwilligung und einen neuen ADR.
4. **Bündelung im „Ja“:** Alle Bereiche, „überdauert die Kontolöschung“ und „rückwirkend“ stecken in einem Klick. Das ist zulässig, weil es ein einziger Zweck ist und jede Einzelwahl gleich daneben möglich ist. Die juristische Prüfung soll das ausdrücklich bestätigen.
