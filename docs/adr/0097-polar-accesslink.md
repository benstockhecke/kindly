# ADR-0097: Polar über AccessLink mit OAuth

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Ben möchte Polar anbinden. Coros und Suunto geben ihre APIs nur Partnerfirmen auf Antrag. Polar bietet mit AccessLink v3 jedem Polar-Flow-Nutzer einen eigenen API-Client an, kostenlos. Die Anmeldung läuft über OAuth 2: Die Person stimmt auf der Seite von Polar zu, und Polar schickt sie mit einem einmaligen Code zurück.

Bisher kannte kindly nur Schlüssel, die die Person selbst eingibt. Außerdem gilt: Der Webprozess hat kein Internet. Nur der Worker spricht mit den Quellen.

## Entscheidung

- **Eigener Client von kindly bei Polar:** Ben legt ihn unter admin.polaraccesslink.com an.
  - Die Client-ID ist nicht geheim. Sie steht in `.env` bzw. `deploy/staging.env` (`KINDLY_POLAR_CLIENT_ID`).
  - Das Client-Secret bekommt nur der Worker, als Datei im Secrets-Volume: `deploy/put-secret.sh staging|production polar_client_secret`.
  - Ohne Client-ID ist das Modul aus.
- **OAuth als allgemeiner Weg für Quellen** (`Adapter.oauth`, `authorize_url`):
  1. Die Person wählt auf der Verbinden-Seite, wie weit der erste Import zurückreicht, und wird zu Polar geschickt. Ein zufälliger `state` liegt in ihrer Sitzung.
  2. Polar schickt sie zurück zu `/sources/polar/connected/`. kindly prüft den `state` (einmal gültig) und speichert den Code verschlüsselt, wie sonst einen Schlüssel.
  3. Der Worker tauscht den Code gegen ein Zugriffstoken und registriert die Person bei kindlys Client. Das Token ersetzt danach den Code in der verschlüsselten Ablage (`AccountInfo.credentials`, `sync.store_credentials`).
  - Der Code gilt nur einmal und zehn Minuten. Wird er ein zweites Mal geschickt, widerruft Polar alle Tokens. Deshalb scheitert die Prüfung nach einem erfolgreichen Tausch nie mehr: Klappt die Registrierung nicht, wird sie vor dem nächsten Abruf wiederholt (Polar antwortet dann 409 „schon registriert“).
  - Polars Tokens laufen nicht ab, solange niemand sie widerruft.
  - Für die Weiterleitung zu Polar steht `https://flow.polar.com` in `form-action` der CSP, aber nur wenn das Modul an ist. Browser prüfen auch Weiterleitungen nach einem Formular gegen diese Regel.
- **Daten** (die nicht-transaktionalen Endpunkte; die transaktionalen sind bei Polar veraltet):

  | Datenart | Abruf | Begriffe in kindly |
  |---|---|---|
  | Schlaf | Liste der letzten 28 Tage | Schlafdauer (Leicht-, Tief- und REM-Schlaf), Phasen, Wachzeit, Schlafzyklen; Polars Schlafwert, Sleep Charge, Kontinuität |
  | Nightly Recharge | Liste der letzten 28 Tage | HRV (RMSSD), Puls und Atemfrequenz im Schlaf; Polars Recharge-Status und ANS-Ladung |
  | Tagesaktivität | Zeitfenster bis 28 Tage, bis 365 Tage zurück | Schritte, Strecke, Energieverbrauch gesamt und durch Bewegung, aktive Zeit |
  | Trainings | Liste der letzten 30 Tage, nur nach dem Verbinden hochgeladene | Dauer, Strecke, Puls, Energie, Minuten je Pulszone, Polars Trainingslast |
  | Cardio Load | Zeitfenster bis 28 Tage | Cardio Load, Belastung (strain), Belastbarkeit (tolerance), Verhältnis |
  | Körpereinstellungen | aktueller Stand, ein Datensatz je Änderung | Gewicht, VO2max (wie in Polar Flow eingestellt) |

  - Was Polar nur 28 bzw. 30 Tage bereithält, behält kindly dauerhaft (`listed_back`).
  - Puls und Atemfrequenz im Schlaf stammen bei Polar aus den ersten vier Stunden nach dem Einschlafen. kindly führt sie trotzdem unter denselben Begriffen wie bei Garmin.
- **Polars eigene Werte sind eigene Begriffe** (`kindly:polar.*`): Schlafwert, Nightly Recharge, ANS-Ladung und Cardio Load sind Polars Algorithmen und nicht mit Garmins Werten vergleichbar.
  - Allgemeine Begriffe wie Energieverbrauch, Pulszonen und Atemfrequenz heißen nicht mehr „(Garmin)“, weil jetzt zwei Quellen sie liefern.
  - Polars Trainingslast fließt nicht in die Trainingslast über Wochen (ADR-0055). Die rechnet mit Garmins Wert oder den Minuten, und eine andere Skala würde die Werte verfälschen.
- **Nicht abgerufen:** GPS-Route und Messreihen der Trainings, Dauerpuls, SleepWise, Hauttemperatur, EKG und SpO2. Sie sind sehr fein, selten vorhanden oder bräuchten eine klare medizinische Einordnung. Sie können später folgen.

## Konsequenzen

- Getestet ist nur gegen einen nachgebauten Server. Die Feldnamen stammen aus Polars Referenz und sind noch nicht an echten Daten geprüft.
- Beim Trennen löscht kindly das Token sofort. Bei Polar bleibt kindly aber als verbundener Dienst eingetragen, bis die Person es in Polar Flow entfernt: Der Webprozess kann Polar nicht erreichen.
- Für Staging und Produktion braucht es je eine Rückleitungsadresse beim Client: `https://<Adresse des Systems>/sources/polar/connected/`.
- Vor einer Vermarktung: Polars Bedingungen für AccessLink und die Nutzung des Polar-Logos prüfen (Logo-Rechte, ADR-0032).
- Der OAuth-Weg ist allgemein gebaut und kann für weitere Quellen genutzt werden.
