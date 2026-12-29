# ADR-0040: Manuelle Eingaben, Körperwerte im Profil, offizieller Name für Freigaben

- Status: Angenommen
- Datum: 2026-12-04
- Baut auf: [ADR-0039](0039-energie-gewicht-eigene-messungen.md) (eigene Messungen), [ADR-0032](0032-selbstfuersorge-profil-navigation-logos.md) (Profil), [ADR-0033](0033-kontoarten-und-freigabewege.md) (Freigaben), [ADR-0024](0024-startseite-mit-widgets.md) (Schnelleingabe)
- Ändert: ADR-0039 (Caliper jetzt mit Formel), ADR-0032 (die Gegenseite sieht den vollständigen Namen)

## Kontext

Ben fand die Seite „Eigene Messungen“ zu umfangreich und zu schwer zu erschließen. Er wünscht:
- einen eigenen Menüpunkt „Manuelle Eingaben“, auf dem sich alle Werte eintragen lassen, nach Bereichen aufklappbar;
- in der Schnelleingabe der Startseite ebenfalls alle Werte, dazu Körperfett aus Maßband- oder Caliper-Messungen, automatisch berechnet;
- selten wechselnde Werte wie die Körpergröße im Profil;
- einen offiziellen Namen, spätestens beim Teilen, damit die andere Seite weiß, wessen Daten sie sieht.

## Entscheidung

1. **Menüpunkt „Manuelle Eingaben“** in der Hauptnavigation (`/health/own/`).
   - Je Bereich ein aufklappbarer Abschnitt (Körper, Bewegung, Training, Vitalwerte, Stress, Schlaf, Atemtherapie, Ernährung) mit allen eintragbaren Werten des Bereichs als einzelne Felder, einem Datum und optional einer Uhrzeit. Man füllt aus, was man gemessen hat.
   - Körper: Waage, Maßband, darunter eingeklappt der Caliper. Fehlen Angaben im Profil, sagt der Abschnitt, welche.
   - Laborwerte behalten ihre eigene Seite, verlinkt. Die letzten Eingaben stehen eingeklappt darunter, mit Löschen.
   - Speicherung wie bisher: Rohdatensatz der Quelle „kindly“ mit einer Datenart je Bereich, jetzt mit mehreren Werten je Eintrag. Gemeinsamer Baustein: `health/own.py`.
2. **Schnelleingabe**: In den Einstellungen des Widgets wählt man „Gewicht und Körperfett“, „Körperfett mit dem Maßband“, „Körperfett mit dem Caliper“, „Laborwert“ oder jeden einzelnen Wert. Nach dem Speichern zeigt kindly die berechneten Werte an.
3. **Profil, Abschnitt „Für Berechnungen aus Körpermaßen“** (nur persönliche Konten):
   - **Körpergröße**: wird als eigene Messung bei den Gesundheitsdaten gespeichert (Datenbank der Gesundheitsdaten, nicht beim Konto), nur wenn sie sich ändert. So bleibt ihr Verlauf erhalten.
   - **Geburtsjahr**: für das Alter in der Caliper-Formel. Nur das Jahr, kein Datum: es reicht für die Formel und verrät weniger.
   - **Formeln für Männer oder Frauen**: die Wahl der Formel, kein Geschlecht.
   - Jede Körpermessung speichert Größe, Formelwahl und Alter zum Zeitpunkt der Eingabe mit. Spätere Änderungen am Profil ändern alte Ergebnisse nicht.
4. **Körperfett automatisch**:
   - **Maßband**: Navy-Formel, sobald Taille und Hals (bei Frauen auch Hüfte), Größe und Formelwahl vorliegen; dazu das Taille-zu-Größe-Verhältnis.
   - **Caliper**: Jackson-Pollock mit drei Hautfalten (Männer: Brust, Bauch, Oberschenkel; Frauen: Trizeps, oberhalb des Beckenkamms, Oberschenkel) und Siri-Gleichung. Eingeblendet werden nur die drei Stellen der gewählten Formel.
   - Beides als eigene Werte mit „Schätzung“ im Namen, getrennt vom Körperfett der Waage.
5. **Offizieller Name**:
   - Neues Feld „Dein vollständiger Name“ im Profil.
   - Beim Anlegen einer Freigabe ist es Pflicht, vorausgefüllt und dort änderbar; kindly übernimmt es ins Profil.
   - Die Gegenseite (Konto oder Gastlink) und die Einladungsmail zeigen den vollständigen Namen, nie den Spitznamen. Ohne vollständigen Namen (ältere Freigaben) erscheint wie bisher die E-Mail-Adresse.
   - Fachkonten zeigen weiterhin den Namen, den sie für andere angegeben haben.

## Begründung

- Ein Muster für alle Bereiche ist leichter zu erschließen als zwei verschiedene Formulare (Körperformular und Einzelwert mit Auswahlliste).
- Größe, Geburtsjahr und Formelwahl ändern sich selten; sie bei jeder Messung abzufragen machte das Formular lang.
- Den Caliper hatte ADR-0039 bewusst ohne Formel gelassen, weil wechselnde Messstellen stark streuen. Ben wünscht die Berechnung ausdrücklich. Die Seite sagt weiterhin, wie sehr die Messstelle zählt, und das Ergebnis steht als eigener Wert neben Waage und Navy-Formel, sodass man die Verfahren vergleichen kann.
- Ein Spitzname hilft einer Ärztin nicht, Daten einer Person zuzuordnen. Bisher sah die Gegenseite den Spitznamen; das widersprach auch dem Satz im Profil, der Name bleibe bei einem.

## Alternativen

- **Eine Auswahlliste je Bereich statt aller Felder**: kürzer, aber für mehrere Werte am selben Tag umständlich.
- **Geburtsdatum statt Geburtsjahr**: würde Ärztinnen und Ärzten die Zuordnung erleichtern, ist aber deutlich identifizierender. Kann später als freiwillige Angabe für Freigaben dazukommen.
- **Körpergröße beim Konto speichern**: einfacher, aber dann lägen Körperdaten in der Kontendatenbank, die Verwaltungskonten einsehen können (ADR-0008, ADR-0012).

## Konsequenzen

- Mapper-Versionen steigen (Körpermessung 3, Einzelwerte 2). Alte Einträge werden neu übersetzt und bleiben gültig.
- Wer schon geteilt hat, sollte den vollständigen Namen im Profil nachtragen; bis dahin sieht die Gegenseite die E-Mail-Adresse.
- Die Datenschutzerklärung muss den vollständigen Namen als Angabe an Freigabe-Empfänger nennen (vor weiteren Nutzern, siehe ADR-0033).
