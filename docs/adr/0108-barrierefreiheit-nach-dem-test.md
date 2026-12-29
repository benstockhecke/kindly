# ADR-0108: Barrierefreiheit nach dem Test vom 2026-12-07

- Status: Angenommen
- Datum: 2026-12-08
- Ergänzt: [ADR-0071](0071-startseite-ordnet-ein.md)

## Kontext

Der Gesamttest (AP 7, Befunde B02 bis B21) fand Verstöße gegen WCAG 2.2 AA, die der bisherige CI-Lauf nicht sah: Er prüfte 19 von 111 Seiten, nicht bei 1280 px und nicht im Dunkelmodus. B01 (Sitzungsende) ist in ADR-0104 gelöst.

## Entscheidung

- **Startseite ohne Ziehen (B02; 2.1.1, 2.5.7):** Im Anordnen-Modus hat jedes Widget Knöpfe: nach oben, unten, links, rechts, breiter, schmaler, höher, niedriger. Sie nutzen dieselbe Regel wie das Ziehen und speichern sofort. Eine Live-Region sagt, wo das Widget jetzt steht, und der Fokus bleibt auf dem Knopf.
- **Fokus nicht unter der Leiste (B03; 2.4.11):** `scroll-padding-bottom` auf schmalen Bildschirmen, so hoch wie die Tab-Leiste.
- **Text in Widgets (B04; 1.4.4, 1.4.12):**
  - Verkleinert wird höchstens auf 85 %, das sind etwa 13 px.
  - Hat die Person im Browser eine größere Schrift eingestellt, wird gar nicht verkleinert.
  - Was dann nicht passt, lässt sich im Widget scrollen, auch per Tastatur.
  - Das schränkt Bens Wunsch „verkleinern statt scrollen“ ein, aber nur dort, wo sonst Inhalt verloren ginge.
- **Reflow bei 320 px (B05; 1.4.10):** Auswahlfelder brechen um; Köpfe und Karten dürfen schrumpfen.
- **Kontraste (B06, B12, B13):**
  - Farben der Tagebuch-Regler als Theme-Variablen mit mindestens 4,5:1, hell und dunkel.
  - Diagrammfarben 2–4 im Hellmodus mit mindestens 3:1, geprüft mit dem dataviz-Validator, auch für Farbsehschwächen.
  - In der Monatsansicht keine Deckkraft mehr; Daten im Zyklus-Kalender in der stärkeren Akzentfarbe.
- **Profilmenü (B07; 2.5.3):** Der sichtbare Name gehört zum zugänglichen Namen. Der Zusatz „Profil und Einstellungen“ steht unsichtbar dahinter.
- **Atemübung (B08; 2.2.2):** Knopf „Anhalten“/„Weiter“. Bei „Bewegung reduzieren“ bleibt der Kreis stehen, nur die Worte wechseln.
- **Adressbuch (B09; 4.1.3):** Eine Live-Region sagt, wie viele Fachleute gefunden wurden; der Hinweis bei zu vielen Suchen ist eine Statusmeldung.
- **Scrollbare Bereiche (B10; 2.1.1):** Alle Tabellen mit Scrollleiste und der Kalender-Körper sind fokussierbar, als Region benannt und haben einen sichtbaren Fokus. Ein Test prüft alle Templates.
- **Menüs (B11):** Profilmenü, „Mehr“ und Themenwechsler schließen mit Escape, wenn der Fokus sie verlässt, und bei einem Klick daneben.
- **Kleine Ziele (B14; 2.5.8):** Links in Formularen sind mindestens 24 px hoch.
- **Sprunglink (B15; 2.4.1):** „Zum Inhalt springen“ als erstes Element jeder Seite.
- **Fehlerseiten (B17, FA-03):** Eigene Seiten für 403, 404, 405 und 500 mit Titel, Sprache und einem Weg zurück. Die 405-Antwort von Django ist sonst leer.
- **CI (B21):**
  - Ein Crawler folgt allen Links des Testkontos, mit Ausschlüssen für Abmelden, Löschen und Herunterladen und höchstens zwei Seiten je Muster mit Nummer. Geprüft werden bis 160 Seiten bei 1024 px.
  - Die Hauptseiten zusätzlich bei 1440 px, auf dem Telefon hell und dunkel sowie in der einfachen Ansicht.
  - Neu ist eine Reflow-Prüfung bei 320 px.
  - Das Testkonto hat alle Bausteine eingeschaltet.

## Nicht umgesetzt

- **Werte im Diagramm per Tippen und Tastatur (B16):** Die Diagramme haben eine vorlesbare Zusammenfassung; ein Fokus je Datenpunkt ist ein eigener Umbau von `chartkit.js`.
- **Firefox und WebKit in der CI:** Die Laufzeit verdoppelt sich. Nächtlich wäre sinnvoll, sobald die CI einen Zeitplan hat.
- **Tastatur-, Fokus- und Bewegungsprüfungen im Browser** (Fokusverdeckung, `getAnimations`, Escape): Die Regeln stehen im Code und in Template-Tests; Browserprüfungen folgen mit der nächsten Erweiterung des CI-Laufs.
