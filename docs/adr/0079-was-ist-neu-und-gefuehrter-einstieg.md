# ADR-0079: „Was ist neu“ auf der Startseite und ein geführter Einstieg

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben:
- „ein Startseitenwidget, in dem die Tester Informationen zu den Versionsupdates sehen können“;
- „das Hinweisfenster oben passt in seiner Breite nicht zu den anderen Widgetgrenzen“;
- „einen kurzen geführten Prozess nach der Registrierung, in dem der neue Nutzer nach den gewünschten Integrationen gefragt wird, sowie nach den jeweiligen Paketen“.

## Entscheidung

### Widget „Was ist neu“

- **Inhalt:** Die Release-Notizen stehen in `home/news.py`, in einfachen Worten und übersetzbar, neueste zuerst. Gezeigt werden nur Einträge bis zur laufenden Version (`KINDLY_VERSION`). Notizen für ein kommendes Release bleiben in der Produktion unsichtbar, bis es ausgerollt ist.
- **Darstellung:** Das Widget zeigt die neueste Version. Ältere stehen eingeklappt unter „Frühere Updates“. Unten steht der Knopf „Sag es uns“ (ADR-0074).
- **Platzierung:**
  - Während der Beta (`KINDLY_BETA`) steht es oben auf neuen Startseiten und in der einfachen Ansicht.
  - Auf bestehenden Startseiten wird es **einmal** oben eingefügt (`HomeLayout.news_added`). Wer es entfernt, bekommt es nicht wieder.
- **Ablauf beim Release:** Mit jedem Release trägt Claude die für Nutzer sichtbaren Änderungen ein.

### Hinweiskasten „Was du wo findest“

Er war auf 46rem begrenzt. Jetzt ist er so breit wie die Widgets darunter.

### Geführter Einstieg (`/welcome/`, `accounts/welcome.py`)

Ein neues persönliches Konto kommt beim ersten Aufruf der Startseite einmal hierher (`User.welcomed`). Konten, die es schon gab, markiert die Migration als begrüßt. Fachpersonen und Verwaltungskonten sind ausgenommen.

1. **Datenquellen:** Alle verbindbaren Quellen mit ihrer Kurzbeschreibung, dazu „Ich trage meine Werte selbst ein“, zum Ankreuzen. Verbunden wird hier noch nicht.
2. **Pakete:** nach Lebensbereichen gruppiert.
   - „Einstieg“ ist immer dabei.
   - Vorab angehakt ist, was zu den Quellen passt: ResMed → Schlafapnoe, fddb → Bewusst essen, Garmin oder Hevy → Training und Fitness.
   - Für „Anspannung und starke Gefühle“ gilt wie auf der Paketseite der Hinweis zu Drang mit Bestätigung (ADR-0042).
3. **Fertig:** Die gewählten Pakete sind an. Links zu den gewählten Quellen öffnen deren Seite zum Verbinden in einem neuen Tab.

Jeder Schritt hat „Später“. Dann ist der Einstieg erledigt, und alles geht wie vorher über „Bausteine und Pakete“ und „Datenquellen“.

## Alternativen

- **Release-Notizen aus Git-Commits erzeugen:** Commits sind technisch und englisch, für Tester unverständlich. Verworfen.
- **Einstieg als Overlay auf der Startseite:** Auf dem Handy eng. Eine eigene Seite mit drei Schritten ist ruhiger.

## Konsequenzen

- **Notizen pflegen:** Ohne Eintrag in `home/news.py` erfahren Tester nichts von einem Release.
- **Neue Datenquellen:** Eine neue Quelle erscheint automatisch im Einstieg. Ein passendes Paket wird in `SOURCE_PACKAGES` eingetragen.
