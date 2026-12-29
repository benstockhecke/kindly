# ADR-0143: Bausteine und Themen verwalten

- Status: Angenommen
- Datum: 2026-12-09
- Ergänzt ADR-0058 (Module und Pakete), ADR-0098 (Schichten der Apps), ADR-0106 (Betreiber-Schalter), ADR-0014 (Rollen), ADR-0142 (Kontoarten)

## Kontext

Ben (2026-12-09): „Ich möchte Themen und Bausteine separat in der Verwaltung verwalten können, also auch aktivieren, deaktivieren, installieren und löschen. Dafür macht vermutlich eine Art Funktion/Themendefinition Sinn. Das soll in Zukunft die Erweiterung der Funktionen und Themen einfach ermöglichen, ohne jedes Mal die Codebase anfassen zu müssen.“

Auf den Vorschlag hin hat Ben ergänzt:
- „Ein Verwaltungskonto sollte nur via Verwaltung eingerichtet werden können.“
- „Verwaltungskonten sollen alle gängigen Berechtigungen haben, wie: Funktionen installieren oder Nutzer verwalten.“
- „Alle Bausteine sollen verwaltet werden können. Neue Module sollen installiert werden können, hier soll ein Freigabeprozess optional nutzbar sein.“
- „Definitionen anlegen benötigen wir gar nicht in der Verwaltung, das ist etwas, was ich im Zuge dieses Projektes sehe. Wir müssen definieren, was einen Baustein ausmacht, welche Funktionen er hat, welche Schnittstellen.“
- Sonst passte der Vorschlag: Rückziehen statt Löschen, solange jemand etwas nutzt; Texte in du, Sie und Englisch.

Bisher waren 39 Bausteine und 27 Themen Code. Abschalten ließen sich nur einzelne über Server-Einstellungen (`KINDLY_GLUCOSE`, `KINDLY_RECOVERY`).

## Entscheidung

1. **Der Baustein-Vertrag** ([docs/bausteine.md](../bausteine.md)) legt fest:
   - was einen Baustein und ein Thema ausmacht (das Manifest);
   - welche Funktionen jeder Baustein von kindly bekommt;
   - über welche Schnittstellen er sich einfügt;
   - den Lebenszyklus.

   Ein Vertragstest (`tests/test_blocks.py`) prüft jeden Baustein und jedes Thema dagegen.
2. **Zwei Formen:**
   - **Code-Bausteine** für alles mit eigener Logik.
   - **Definitionsdateien** (`src/definitions/*.json`) für Erfassungs-Bausteine (eigene Fragen im Tagebuch, Werte im Katalog, Teilen, Export, Löschen wie jeder Tagebucheintrag) und für Themen aus vorhandenen Bausteinen.
   
   Beide entstehen in diesem Projekt und kommen mit einem Release; die Verwaltung legt keine Definitionen an. Der Lader (`core/definitions.py`) prüft jede Datei und hält den Start an, wenn eine Regel verletzt ist. Jeder Text kommt in du, Sie und Englisch.
3. **Lebenszyklus in der Verwaltung** („Bausteine“):
   - Die Zustände sind nicht installiert, aktiv, zurückgezogen und inaktiv, für jeden Baustein und jedes Thema.
   - Die Zustände liegen in der Daten-Datenbank (`block_state`), ohne Bezug zu einer Person. So kennt sie auch der Worker, der die Konten-Datenbank nie erreicht, etwa bevor er eine Erinnerung verschickt.
   - Die Regeln (was gebraucht wird, wer es braucht, „wird noch genutzt“) stehen im Vertrag.
   - **Löschen** geht erst, wenn niemand den Baustein mehr nutzt. Die Verwaltung erfährt dabei nur ja oder nein, nie eine Zahl oder einen Namen. Die Daten früherer Nutzer bleiben deren Daten.
   - **Übernahme:** Alles, was bis 2026-12-09 ausgeliefert war, ist installiert und aktiv. Neues kommt als „nicht installiert“.
4. **Server-Schalter bleiben** zusätzlich: Sie stehen für Bens rechtliche Prüfung (Glukose, Begleitung bei Abhängigkeit, lizenzierte Fragebögen, frühe Hinweise) und sind keine Entscheidung der Verwaltung.
5. **Freigabe optional:**
   - Ein Konto mit allen Rechten schaltet sie ein. Dann wartet jede Änderung, bis ein **zweites** Konto mit dem Recht „Freigeben“ zustimmt.
   - Wer beantragt, kann nur zurücknehmen.
   - Das Ausschalten der Freigabe braucht ebenfalls ein zweites Konto, damit niemand sie allein aus- und wieder einschaltet.
   - Jede Änderung braucht eine frische Anmeldung und steht im Änderungsprotokoll.
6. **Rechte und Rollen:**
   - Es gibt vier neue Rechte: sehen, schalten (aktivieren, deaktivieren, zurückziehen), installieren und löschen, freigeben.
   - Die neue vordefinierte Rolle „Bausteine“ bekommt sehen, schalten und installieren.
   - „Volle Verwaltung“ bekommt alle vier, auch in bestehenden Installationen.
   - „Prüfung“ bekommt das Sehen.
7. **Verwaltungskonten nur über die Verwaltung:**
   - `invite_user --staff/--superuser/--grant` wirkt nur noch, solange kein Konto mit allen Rechten sich anmelden kann. Das ist das erste Konto oder der Notfall.
   - Djangos `createsuperuser` ist abgeschaltet.

## Alternativen

- **Definitionen in der Verwaltung anlegen:** von Ben verworfen. Sie gehören in das Projekt, mit Review und Tests.
- **Hochgeladener Code (Plugins):** verworfen. Wer Code hochlädt, kann alle Gesundheitsdaten lesen, und der Code liefe ohne Tests und Review.
- **Zustände in der Konten-Datenbank:** einfacher wegen der Antragsteller, aber der Worker sähe sie nicht. Erinnerungen abgeschalteter Bausteine gingen dann weiter raus. Die Anträge (mit Konto) liegen deshalb in der Konten-Datenbank, die Zustände (ohne Person) in der Daten-Datenbank.
- **Server-Schalter durch die Verwaltung ersetzen:** verworfen, weil sie eine rechtliche Prüfung abbilden.

## Folgen

- Ein neuer Erfassungs-Baustein oder ein neues Thema ist eine Datei, ohne Code. Ein neuer Code-Baustein ändert den Kern nicht, nur seine eigene App.
- Neue Bausteine sind nach einem Release erst nach dem Installieren im Angebot. Das gilt auch für kindly-dev und Staging. Tests installieren sie wie die Verwaltung.
- Ein Zustandswechsel wirkt in anderen Prozessen nach höchstens 5 Sekunden (Zwischenspeicher je Prozess).
- Beispiel-Definitionen liegen nur in `tests/definitions/`. Echte Inhalte für neue Themen sind eine fachliche Entscheidung, die Ben trifft.
