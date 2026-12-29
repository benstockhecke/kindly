# ADR-0145: Medizinische Funktionen zentral und einzeln schalten, Gruppen von Personen

- Status: Angenommen
- Datum: 2026-12-09
- Ergänzt ADR-0106 (Betreiberschalter), ADR-0144 (medizinische Bausteine), ADR-0014 (Rollen)

## Kontext

Ben (2026-12-09): „Ich will die Möglichkeit haben, bei allen relevanten Bestandteilen der Software die Dinge, die das Ganze zu einem Medizinprodukt werden lassen, zu deaktivieren und ‚nur‘ noch ein Wellnessprodukt zu haben. Also einen zentralen Schalter, aber auch individuell jeden einzelnen Teil für sich. Wenn ich zentral auf aus stelle, sollen sich, egal wie der Stand ist, alle entsprechenden Teile deaktivieren. Wenn ich dann einzelne wieder aktiviere, gilt für den allgemeinen Schalter der Status auf aktiviert, allerdings sollen dann nicht automatisch alle aktiviert werden. Auch will ich die Möglichkeit haben, die Funktionalität eines Medizinproduktes nur bestimmten Nutzern zur Verfügung zu stellen. Hier sollte man Nutzer in Gruppen einteilen können. Generell kommt die Gruppenfunktionalität sicher später auch noch einmal praktisch.“

Bisher gab es dafür nur Server-Schalter in der Umgebung (ADR-0106), für alle gleich und nur auf dem Server zu ändern.

## Entscheidung

1. **Eine Liste der medizinischen Teile** (`core/medical.py`):
   - Assistent: persönliche Empfehlungen;
   - Assistent: klinische Daten;
   - gemeinsame Veränderungen (Frühwarnzeichen);
   - auffällige Werte für Fachkonten;
   - Kopfschmerz: was vorher anders war;
   - Tage mit und ohne Medikament;
   - Energie: heute vielleicht weniger;
   - Trainingsplan anpassen;
   - Fragebögen: Schweregrad;
   - Begleitung mit der Suchtberatung;
   - Glukose;
   - jeder Baustein mit `medical` „candidate“ oder „certified“ (ADR-0144).

   Neue medizinische Funktionen kommen in diese Liste. Ein Baustein mit `medical` kommt von selbst hinein.
2. **Zwei Ebenen:**
   - **Server = Obergrenze:** der bisherige Schalter in der Umgebung, etwa `KINDLY_GLUCOSE`. Was er nicht erlaubt, lässt sich in der Verwaltung nicht einschalten. Teile ohne Server-Schalter sind erlaubt. Für Kandidaten gilt `KINDLY_UNCERTIFIED_MEDICAL`.
   - **Verwaltung = Entscheidung:** Seite „Medizinische Funktionen“. Jeder Teil ist an oder aus, für alle oder nur für Gruppen.
   - Ohne Entscheidung der Verwaltung folgt ein Teil dem Server, wie vor dieser ADR. Für die Produktion ändert sich also nichts, bis Ben dort schaltet.
3. **Not-Aus statt Hauptschalter** (Ben: „Der allgemeine Schalter ist eher wie ein Notaus.“):
   - „Not-Aus: alle aus (nur Wellness)“ schaltet jeden Teil aus, egal wie er stand.
   - Es gibt kein „alle einschalten“: Teile werden einzeln wieder eingeschaltet.
   - Wer einen Teil einschaltet, setzt den zentralen Zustand auf „an (1 von n)“, die anderen bleiben aus. Der zentrale Zustand wird also ausgerechnet: an, solange mindestens ein Teil an ist.
3a. **Verwaltet nach Gruppe** (Ben: „Ansonsten verwalte ich die medizinischen Funktionen nach Zugehörigkeit zu einer Gruppe eines Nutzers.“):
   - Auf der Seite jeder Gruppe stehen alle medizinischen Funktionen zum Ankreuzen.
   - Angekreuzt bekommen die Mitglieder sie, solange sie eingeschaltet ist.
   - Eine Funktion, die mindestens einer Gruppe gegeben ist, gilt nur noch für die Mitglieder ihrer Gruppen. Ist sie keiner Gruppe mehr gegeben, bekommt sie niemand.
   - Eine Funktion ohne Entscheidung gilt weiter für alle, die der Server erlaubt. Auf der Seite „Medizinische Funktionen“ lässt sich „für alle“ ausdrücklich wählen.
4. **Was „aus“ heißt** (der Wellness-Betrieb):
   - Der Assistent beschreibt und informiert nur, wie vor ADR-0144.
   - Fragebögen zeigen den Punktwert ohne Einstufung.
   - Hinweise und Vergleiche fehlen.
   - Medizinische Bausteine und ihre Themen sind für alle aus; die Daten bleiben.
5. **Gruppen von Personen** (`accounts.PersonGroup`):
   - Die Verwaltung legt Gruppen an und nimmt Nutzer per E-Mail-Adresse auf: Personenkonten und Fachkonten (die auffälligen Werte sind eine Funktion für Fachkonten).
   - Verwaltungskonten sind nie Mitglied: Sie haben Rollen. Das lehnt auch die Datenbank ab.
   - Die Mitgliedschaft wird unter dem Pseudonym abgeschrieben (`core.GroupMembership`, Row-Level Security). Der Worker erreicht die Konten-Datenbank nie und muss trotzdem wissen, ob der Assistent für diese Person empfehlen darf. `accounts/groups.py` hält beide Seiten gleich.
   - Die Gruppen sind allgemein angelegt, für spätere Zwecke. Ihre Namen sind frei wählbar.
   - **Nur für die Verwaltung** (Ben: „Die Nutzer sollen beim Export die Gruppen nicht mit exportieren können. Optimalerweise sieht der Nutzer nie, in welcher Gruppe er ist.“): Die Person sieht ihre Gruppen nirgends, auch nicht im Datenexport. Ein Test sichert das. Hinweis für später: Die Zugehörigkeit ist ein personenbezogenes Datum; vor einer Öffnung für andere ist zu prüfen, wie sich das mit dem Auskunftsrecht (Art. 15 DSGVO) verträgt.
6. **Rechte:**
   - Schalten nur mit allen Rechten und frischer Anmeldung, mit Eintrag im Änderungsprotokoll.
   - Sehen: neues Recht, für „Volle Verwaltung“ und „Prüfung“.
   - Gruppen sehen, anlegen, Mitglieder ändern, löschen: vier Rechte, alle für „Volle Verwaltung“, Sehen auch für „Prüfung“.

## Alternativen

- **Server-Schalter ganz ersetzen:** Die Verwaltung wäre allein zuständig. Dann gingen die Obergrenzen verloren, die für die Produktion eine rechtliche Prüfung abbilden (ADR-0106, ADR-0144). Mit Obergrenze bleibt die Produktion sicher eingestellt, und Ben schaltet dort, was er auf dem Server freigibt.
- **Gruppen nur in der Konten-Datenbank:** einfacher, aber der Worker (Assistent, Trainingsanpassung) könnte sie nicht lesen.
- **„Alle einschalten“ neben dem Not-Aus:** zuerst gebaut, nach Bens „eher wie ein Notaus“ entfernt. Ein Not-Aus schaltet nur aus.

## Folgen

- kindly lässt sich mit einem Klick auf „nur Wellness“ stellen und Teil für Teil wieder öffnen, auch nur für eine Gruppe, etwa für Ben selbst.
- Tests der einzelnen Funktionen setzen weiter die Server-Schalter. Die Verwaltung entscheidet nur, wo ein Eintrag besteht (`tests/test_medical.py`).

## Nachtrag 2026-12-16: Server-Schalter in der Verwaltung, Prod erlaubt alles

kindly wird nicht kommerziell betrieben, sondern privat im eigenen Haushalt genutzt. Ben: „stelle alles ein, und schaffe eine Funktion das auch direkt in der Verwaltung machen zu können“.

- Das Release (`compose.release.yaml`) erlaubt alle medizinischen Server-Schalter von Haus aus. Verbieten geht weiter in `/opt/kindly/.env` (`…=false`).
- Die Verwaltung („Medizinische Funktionen“ → „Server-Schalter“) kann jeden Server-Schalter selbst erlauben, verbieten oder zurück auf die Server-Umgebung stellen. Gespeichert als Zeile `server:<SCHALTER>` in `medical_part`; erlauben braucht das Wort ERLAUBEN, alles steht im Änderungsverlauf.
- Grenze: Schalter, die schon beim Start gelesen werden (installierte Apps für Glukose-Quellen, `KINDLY_LICENSED_QUESTIONNAIRES`), folgen nur der Server-Umgebung. Auf Prod sind sie jetzt ohnehin erlaubt.
- Die Voreinstellung im Code (`settings.py`, aus) bleibt für Entwicklung und Tests unverändert.

## Nachtrag 2026-12-22: Zwei weitere Teile

- **Atemtherapie: Einordnung des AHI** (`cpap_rating`): der Vergleich mit dem eigenen üblichen Bereich, der Platz in
  der Aussage des Tages und der Satz „Unter 5 gilt als gut behandelt“. Aus: nur der Wert und sein Verlauf. Geprüft
  wird an einer Stelle (`health.assess.rated`); auch früher gespeicherte Ergebnisse zeigen ihn dann nicht mehr.
- **Blutdruck: Schwelle der Leitlinien** (`pressure_threshold`): der Satz mit 135/85 mmHg unter der Messwoche. Aus:
  nur der Mittelwert.
- Beide haben keinen Server-Schalter. In einer frischen öffentlichen Installation starten sie aus
  (`KINDLY_MEDICAL_START_OFF`), hier bleiben sie an.
