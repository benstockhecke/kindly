# ADR-0032: kindly als Produkt der Selbstfürsorge – Profil, Navigation, Logos, Wortwahl

- Status: Angenommen
- Datum: 2026-12-03
- Geändert durch: [ADR-0040](0040-manuelle-eingaben-profil-offizieller-name.md)

## Kontext

Ben möchte, dass kindly ein Wohlfühlprodukt der Selbstfürsorge ist, und hat drei Dinge angeregt:
- offizielle Logos der Quellen,
- eine aufgeräumte Kopfleiste, in der Konto-Unterseiten unter „Einstellungen“ zusammengefasst sind,
- ein Profilbild wie bei intervals.icu.

Die Bewertung nach Marketing, Psychologie und weiteren Gesichtspunkten steht in [docs/konzept/selbstfuersorge.md](../konzept/selbstfuersorge.md).

## Entscheidung

1. **Kopfleiste:** links die vier Inhaltsbereiche (Meine Werte, Analysen, Datenquellen, Freigaben), rechts ein Profilmenü.
   - Das Profilmenü zeigt Bild oder Initialen und den Namen und führt zu „Profil und Einstellungen“, „Sicherheit“, „Deine Daten“ und „Abmelden“.
   - Es braucht kein JavaScript (`<details>`).
2. **Einstellungen auf einer Seite mit Seitenleiste:** Profil; Sicherheit (E-Mail, Passwort, Zwei-Faktor-Anmeldung, Sitzungen, Sicherheitsprotokoll); Deine Daten (herunterladen, Konto löschen).
   - Die Seiten von allauth erhalten dieselbe Seitenleiste über `allauth/layouts/manage.html`.
3. **Profil:**
   - **Name:** „Wie soll kindly dich nennen?“ (`first_name`, freiwillig).
   - **Profilbild:** freiwillig, JPEG, PNG oder WebP bis 2 MB.
     - Ohne Bildbibliothek geprüft, nur anhand der ersten Bytes; SVG wird nie angenommen.
     - Gespeichert ohne Metadaten: EXIF und XMP mit Aufnahmeort und -zeit werden herausgeschnitten.
     - Ausgeliefert nur an die Person selbst, mit `sandbox`-CSP. Im Export enthalten.
   - Wer Daten freigegeben bekommt, sieht weder Name noch Bild.
4. **Begrüßung** auf der Startseite nach Tageszeit, mit Namen, statt „Übersicht“. Dazu der Satz: „Hier ist, was deine Daten gerade über dich erzählen. Nimm dir, was dir guttut.“
5. **Logos der Quellen** auf den Kacheln und der Modulseite. Garmin und ResMed stammen von Wikimedia Commons (gemeinfreie Schriftlogos). Das Hevy-Symbol ist nicht frei lizenziert.
   - **Auf Bens Entscheidung** liegen vorerst alle im Repository; die Herkunft steht in `src/static/sources/logos/QUELLEN.md`.
   - **Vor einer Kommerzialisierung** sind die Rechte zu klären oder die Logos zu entfernen (offener Punkt in `docs/stand.md`).
6. **Wortwahl:**
   - „bemerkenswert“ statt „auffällig“, das im Deutschen nach medizinischem Befund klingt.
   - Der Hinweis bei mehreren gleichzeitig ungünstigen Werten nennt keine Infekte mehr. Er nennt alltägliche Gründe, lädt zu mehr Ruhe ein und verweist bei Krankheitsgefühl an Ärztin oder Arzt.
   - „Uhr oder Armband“ statt „Wearable“.

## Alternativen

- **Profilbild per Bildbibliothek verkleinern** (Pillow): wäre eine neue Abhängigkeit. Die Browser skalieren selbst, und Metadaten lassen sich ohne Bibliothek entfernen.
- **Statt Foto eine Auswahl gezeichneter Symbole:** weniger persönlich. Initialen gibt es ohnehin, solange kein Bild gewählt ist.
- **Logos nur lokal, nicht im Repository:** von Ben vorerst verworfen.

## Begründung

- **Selbstbestimmungstheorie:** Autonomie, Kompetenz und Eingebundenheit; Eingebundenheit war bei kindly am schwächsten.
- **Gesundheitsangst und Nocebo:** keine Alarmwörter bei Körperwerten.
- **Weniger kognitive Last:** vier statt zehn Einträge in der Kopfleiste.
- **Personalisierung schafft Verbundenheit**, ohne Dark Patterns.
- **Rechtliches:** Die Wellness-Positionierung grenzt kindly von einem Medizinprodukt ab (MDR) und verbietet Heilversprechen (HWG).

Einzelheiten und Quellen stehen im Konzeptpapier.

## Konsequenzen

- Neue Texte folgen der Tonalität aus dem Konzeptpapier: beschreiben statt bewerten, keine Alarmwörter bei Körperwerten, Rot nur für technische Störungen.
- Für später vorgeschlagen: freundlicher Einstieg, ein selbst aufgerufener Wochenrückblick, einladende leere Zustände, eine öffentliche Startseite (dort gilt das HWG).
