# Der Baustein-Vertrag

Was einen Baustein und ein Thema in kindly ausmacht, welche Funktionen sie haben und über welche Schnittstellen sie sich in kindly einfügen. Entscheidung und Begründung: [ADR-0143](adr/0143-bausteine-verwalten.md). Grundlagen: Module und Pakete ([ADR-0058](adr/0058-module-und-pakete-icons.md)), Schichten der Apps ([ADR-0098](adr/0098-schichten-der-apps.md)).

## Begriffe

- **Baustein** (im Code `Module`): eine Funktion, die eine Person ein- und ausschaltet, zum Beispiel Medikamente, Kopfschmerz-Tagebuch, Glukose. Ein Baustein bringt Seiten, Daten, Erinnerungen und Kacheln mit.
- **Thema** (im Code `Package`): ein Bündel von Bausteinen für eine Lebenslage, zum Beispiel „Kopfschmerzen“ oder „Schlafen“. Ein Thema hat eine Themenseite und kommt in „Meine Themen“. Es bringt selbst keine Funktion mit, nur die Zusammenstellung, Texte und ein Symbol.
- **Kern:** Heute, eigene Werte, Kalender, Dokumente, Adressbuch, Teilen, Erinnerungen. Der Kern ist immer da und kein Baustein.

Bausteine und Themen entstehen **in diesem Projekt**, als Code oder als Definitionsdatei. Sie kommen mit einem Release. **Installiert, aktiviert, zurückgezogen und gelöscht werden sie in der Verwaltung** („Bausteine“).

## Zwei Formen

| | Code-Baustein | Definitions-Baustein |
|---|---|---|
| Was es ist | eine Django-App oder ein Teil einer App mit eigenen Seiten, Modellen und eigener Logik | eine JSON-Datei in `src/definitions/` |
| Wofür | alles mit eigener Fachlogik: Berechnungen, Auswertungen, Anbindungen, eigene Seiten | ein Erfassungs-Baustein (eigene Fragen im Tagebuch) oder ein Thema aus vorhandenen Bausteinen |
| Ändert den Kern? | nein, nur über die Schnittstellen unten | nein, und auch keinen Code |
| Prüfung | eigene Tests, Vertragstest | Prüfung beim Laden und Vertragstest |

## Das Manifest

Jeder Baustein beschreibt sich mit diesen Angaben. Bei Code steht das in `<app>/blocks.py` (`Module(...)`), bei Definitionen in der Datei.

| Angabe | Pflicht | Bedeutung |
|---|---|---|
| `key` | ja | stabiler Schlüssel, Kleinbuchstaben, Ziffern und `_`; ändert sich nie |
| `name`, `description` | ja | Name und ein Satz für die Person, übersetzbar |
| `purpose` | bei Gesundheitsbezug | wofür er ist, in einem Satz, ohne Diagnose oder Heilversprechen ([Zweckbestimmung](zweckbestimmung.md), geprüft von `tests/test_legal_wording.py`) |
| `area` | ja | Bereich auf der Seite „Module“ (`AREAS`, z. B. `body`, `psyche`) |
| `icon` | ja | ein Lucide-Symbol aus `static/icons/sprite.svg` |
| `requires` | nein | Bausteine, ohne die er nicht arbeitet; werden mit eingeschaltet |
| `namespaces`, `url_names` | wenn er Seiten hat | seine Seiten; ist er aus, sind sie gesperrt |
| `data` | nein | Datenbereiche der Quellen, die er zeigt (`ANY`: alles) |
| `advanced` | nein | nur in der ausführlichen Ansicht |
| `order` | nein | Platz in der Liste |
| `version` | ja (Standard 1) | erhöhen, wenn sich merklich ändert, was er tut; die Verwaltung bietet dann „Aktualisieren“ an |
| `source` | automatisch | `code` oder `definition` |
| `medical` | ja (Standard `no`) | `no`, `candidate` (medizinischer Zweck, nicht zertifiziert: nur auf dev und Staging) oder `certified` mit `certificate` (Klasse, Benannte Stelle, Version), [ADR-0144](adr/0144-themen-bausteine-medizinische-module.md) |
| `presets` | nein | was ein Thema an ihm einstellen darf, z. B. `questions` |

Ein **Thema** hat `key`, `name`, `description`, `for_whom`, `icon`, `group` (Lebensbereich, `GROUPS`), `modules` (seine Bausteine), `presets` (Einstellungen seiner Bausteine), `medical` und `version`. Eine Themenseite kommt aus `modules/themes.py` (`Theme`) oder wird bei Definitionen erzeugt.

**Themen und Bausteine wie Plugins** (ADR-0144):
- Ein Thema hat keine eigene Logik. Es stellt Bausteine zusammen, präsentiert und stellt sie ein.
- Ob ein Baustein **einzigartig** (nur ein Thema nutzt ihn) oder **geteilt** ist, wird ausgerechnet und in der Übersicht mit den Symbolen seiner Themen gezeigt.
- Jedes Thema hat ein **eigenes Symbol**, das kein Baustein trägt.
- **Voreinstellungen:** Bringen mehrere gewählte Themen denselben Baustein, gilt die Vereinigung ihrer Einstellungen. Ohne Thema, oder wenn ein gewähltes Thema nichts einstellt, arbeitet der Baustein vollständig.

## Die Schnittstellen

Ein Baustein fügt sich nur über diese Stellen ein. Der Kern importiert nie einen Baustein (ADR-0098); der Baustein trägt sich in `AppConfig.ready()` ein.

| Schnittstelle | Wo | Was der Baustein liefert |
|---|---|---|
| **Anmelden** | `core.modules.add_modules` | sein Manifest |
| **Seiten** | `urls.py`, Namespace der App | Seiten; die Middleware sperrt sie, solange er aus ist (`modules.middleware`), Verwaltungs- und Fachkonten erreichen sie nie (ADR-0141) |
| **Navigation** | `modules/nav.py` | Reiter in den fünf Orten; ein Reiter erscheint nur, wenn der Baustein an ist |
| **Themenseite** | `modules/themes.py` (`Theme`) | Eintrag für heute, Werte im Verlauf, Werkzeuge |
| **Startseite** | `home/widgets.py`, `core.contributions.today_lines` | Kacheln und „Heute fällig“ |
| **Gesundheitsordner** | `core.contributions.folder_tiles` | Kachel im Ordner |
| **Daten** | eigene Modelle in der Daten-Datenbank (`core.routers.DATA_APPS`), immer mit `subject_id` unter Row-Level Security und Rechten in `core/grants_data.sql` | seine Daten unter dem Pseudonym, nie neben der E-Mail-Adresse |
| **Messgrößen** | `health.catalog.CATALOG` | Werte mit Einheit und Bereich, damit Auswertungen, Ziele und Teilen sie kennen |
| **Eigene Einträge** | `health.manual.ManualSource.add_data_types`, Mapper | Datentypen und wie ein Eintrag zu Werten wird |
| **Mein Verlauf** | `core.contributions.journal_texts`, `journal_rows` | seine Zeilen in „Meine Einträge“ |
| **Teilen** | `core.modules.SHARE_AREAS`, `DataType.domains` | in welchem Bereich seine Daten geteilt werden; ist alles in einem Bereich aus, pausiert das Teilen dort |
| **Export** | `core.contributions.export`, `export_account` | sein Abschnitt im Datenexport (DSGVO Art. 15 und 20) |
| **Löschen** | Pseudonym | nichts zu tun: Mit dem Pseudonym fällt alles in der Daten-Datenbank (ADR-0008) |
| **Verschlüsseln** | `core.contributions.sealers` | wenn er freien Text speichert: der Schritt, der alten Klartext verschlüsselt |
| **Erinnerungen** | `reminders.kinds.register`, `REMINDER_MODULE` | Arten von Erinnerungen; sie ruhen, wenn er aus ist |
| **Wechsel der Bausteine** | `core.modules.modules_changed` | was er tut, wenn eine Person ihn ein- oder ausschaltet |
| **Hintergrundarbeit** | `core.jobs` | Aufträge für den Worker |
| **Nutzungszahlen** | `core.usage.facts` | nur Summen, nie eine Person (ADR-0122) |
| **Medizinische Funktionen** | `core.medical` (`PARTS`, `allowed(part, subject_id)`) | eine Funktion mit medizinischem Zweck fragt `allowed` mit der Person; sie erscheint dann in der Verwaltung, schaltbar und für Gruppen (ADR-0145). Bausteine mit `medical` kommen von selbst hinein |
| **Rechtliche Schalter** | `MODULE_SWITCHES`, `PACKAGE_SWITCHES`, `MODULE_CONDITIONS` | eine Server-Einstellung, die Bens rechtliche Prüfung voraussetzt (zum Beispiel `KINDLY_GLUCOSE`), oder eine Bedingung je Person; beides gilt zusätzlich zur Verwaltung |
| **Texte** | `locale/de`, `locale/de_Formal`, Englisch im Code | jeder Text in du, Sie und Englisch |

## Funktionen, die jeder Baustein hat

Diese Funktionen kommen von kindly, nicht vom Baustein:
- Ein- und Ausschalten durch die Person, einzeln oder über ein Thema.
- Die Lebenszyklus-Stufen in der Verwaltung (unten).
- Sperren seiner Seiten, Kacheln und Erinnerungen, solange er aus ist; die Daten bleiben.
- Export und Löschen mit dem Konto.
- Teilen in seinem Bereich, Pausieren, wenn er aus ist.
- Detailseite in der Verwaltung mit diesem Manifest: was er braucht, wer ihn braucht, in welchen Themen er steckt, seine Seiten, Daten und Schalter, und der Änderungsverlauf.

## Lebenszyklus in der Verwaltung

| Zustand | Bedeutung |
|---|---|
| nicht installiert | kommt mit dem Release, ist aber nicht im Angebot |
| aktiv | im Angebot und in Betrieb |
| zurückgezogen | arbeitet weiter für alle, die ihn haben, aber niemand Neues bekommt ihn |
| inaktiv | für alle aus; Seiten, Kacheln und Erinnerungen sind weg, die Daten bleiben |

Regeln:
- **Installieren und Aktivieren** bringen mit, was gebraucht wird (Abhängigkeiten, bei einem Thema seine Bausteine), in einem Schritt. Die Detailseite zeigt vorher, was dazukommt.
- **Mit Bausteinen löschen** (Themen): nimmt die Bausteine mit, die kein anderes installiertes Thema und kein anderer Baustein braucht; was jemand noch nutzt, bleibt.
- **Medizinische Bausteine ohne Zertifikat** lassen sich nur dort installieren und aktivieren, wo `KINDLY_UNCERTIFIED_MEDICAL` an ist (dev, Staging); in der Produktion sind sie aus.
- **Zurückziehen:** nur, solange kein aktiver Baustein ihn braucht.
- **Deaktivieren:** nur, solange kein Baustein in Betrieb ihn braucht.
- **Löschen:** nur zurückgezogen oder inaktiv, wenn niemand ihn mehr an hat und nichts Installiertes ihn braucht oder enthält. Die Verwaltung erfährt dabei nur „wird noch genutzt“, nie wie viele oder wer. Die Daten der Personen, die ihn früher genutzt haben, bleiben ihre; sie gehen mit dem Konto oder wenn die Person sie selbst löscht.
- **Aktualisieren:** wenn das Release eine höhere `version` bringt.
- Ein Thema ist nur im Angebot, solange alle seine Bausteine aktiv sind.
- Alles, was mit dem Release bis 2026-12-09 kam, ist installiert und aktiv. Neue Bausteine späterer Releases kommen als „nicht installiert“.

**Für alle oder für Gruppen (Test, ADR-0146):** Unabhängig vom Zustand lässt sich ein Baustein oder Thema nur Gruppen von Personen geben (`block_audience`). Nur deren Mitglieder sehen ihn und können ihn einschalten. Für alle anderen ist er aus, als wäre er nicht installiert, ebenso für Besucher. Das geht schon vor der Installation; ein neues Thema ist so nie für alle sichtbar, bevor es freigegeben ist. Ein Thema nimmt dabei seine eigenen Bausteine mit. „Für alle freigeben“ hebt die Beschränkung auf. Recht: „aktivieren, deaktivieren, zurückziehen“.

Jede Änderung verlangt eine frische Anmeldung und steht im Änderungsprotokoll. **Freigabe (optional):** Ein Eigentümer kann einschalten, dass jede Änderung von einem zweiten Konto mit dem Recht „Freigeben“ bestätigt werden muss. Wer fragt, kann nicht selbst freigeben. Auch das Ausschalten der Freigabe braucht ein zweites Konto.

Rechte: „Bausteine sehen“, „aktivieren, deaktivieren, zurückziehen“, „installieren und löschen“, „Änderungen anderer freigeben“. Vordefinierte Rolle „Angebot“ (die ersten drei, dazu Gruppen ohne medizinische Funktionen); „Verwaltung“ hat alle vier, „Prüfung“ nur das Sehen (ADR-0150).

## Definitionsdatei

`src/definitions/<key>.json`, der Dateiname ist der Schlüssel. Jeder Text kommt in drei Formen: `{"de": …, "de-formal": …, "en": …}`. Eine Datei, die gegen eine Regel verstößt, hält den Start an und nennt Datei und Regel (`core/definitions.py`).

**Erfassungs-Baustein** (`"type": "diary"`): eigene Fragen im Tagebuch.
- `format` (1), `type`, `key`, `version`, `icon`, `area`, `order`, `requires`
- `data_area`: `body` oder `mind`, der Bereich, in dem die Einträge geteilt werden
- `name`, `description`, `purpose`
- `questions`: je Frage `key`, `version`, `kind` (`scale` 0–100, `level` 0–5, `yesno`), `when` (`moment` oder `day`), `text`, `label`, bei Skalen `low` und `high`, optional `"optional": true` (dann darf ein Thema sie weglassen)
- `medical`, `certificate` wie im Manifest

Jede Antwort wird zum Wert `kindly:def.<baustein>.<frage>` im Katalog. Auswertungen, Ziele, Teilen, Export und Löschen funktionieren damit wie bei jedem anderen Tagebucheintrag. Freier Text bleibt die eigene Notiz des Tagebuchs.

**Thema** (`"type": "theme"`): `format`, `type`, `key`, `version`, `icon`, `group`, `modules`, `name`, `description`, `for_whom`, optional `presets` (`{"<baustein>": {"questions": ["<frage>", …]}}`) und `medical`. Die Themenseite zeigt den Eintrag im Tagebuch und die Werte seiner Erfassungs-Bausteine.

Beispiele liegen in `tests/definitions/` (nur für die Tests).

## Einen Baustein bauen: Prüfliste

1. Manifest vollständig, `purpose` geprüft auf Zweckbestimmung; medizinischer Zweck? Dann `medical="candidate"` bis zum Zertifikat.
2. Daten nur in der Daten-Datenbank, mit `subject_id`, RLS und Rechten.
3. Export-Abschnitt, falls eigene Tabellen; Verschlüsseln, falls freier Text.
4. Teilen: Bereich festgelegt.
5. Texte in du, Sie und Englisch.
6. Tests: eigene Funktionen; der Vertragstest (`tests/test_blocks.py`) muss grün sein.
7. Release: dev → Staging → Produktion; dort in der Verwaltung installieren und aktivieren.
