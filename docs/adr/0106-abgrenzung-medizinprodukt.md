# ADR-0106: Abgrenzung zum Medizinprodukt: Betreiberschalter und Texte

- Status: Angenommen
- Datum: 2026-12-08
- Ergänzt: [ADR-0083](0083-assistent.md), [ADR-0054](0054-schmerzen-fruehwarnzeichen.md), [ADR-0035](0035-fachkonten-pruefung-rollenansichten-startseite.md)

## Kontext

Die Rechtsprüfung im Gesamttest vom 2026-12-07 (AP 4, Befunde R-04 bis R-11) schätzt vier Funktionen als sehr wahrscheinlich medizinische Zweckbestimmung nach MDR ein:

- den Assistenten mit Zugriff auf klinische Daten;
- die Frühwarnzeichen bei gedrückter Stimmung;
- die Abweichungsliste für Fachkonten;
- mit Einschränkung die AHI-Bewertung.

Dazu kommen Paketnamen mit Krankheitsbezeichnungen und Texte, die Behandlung versprechen.

Der Auftrag legt fest: Bis zur anwaltlichen Prüfung werden diese Funktionen abgeschaltet, nicht gelöscht, über Betreiberschalter mit Voreinstellung „aus“. Die Texte werden nach der Tabelle in `recht.md` 4.3 geändert.

**Spannung zu einer früheren Entscheidung:** Ben hatte MDR und AI Act für den Assistenten bewusst zurückgestellt („bauen, vor der Vermarktung erinnern“). Der Auftrag aus dem Test ist neuer und von Ben ausdrücklich zur Umsetzung freigegeben. Die Schalter erhalten alles: Auf dev kann Ben die Funktionen jederzeit einschalten.

## Entscheidung

1. **Drei Betreiberschalter**, Voreinstellung aus (`config/settings.py`):
   - `KINDLY_ASSISTANT_CLINICAL_AREAS`: Labor, Medikamente, Atemtherapie, Stimmung, Tagebuchnotizen, Zyklus und Prostata.
     - Ohne den Schalter bietet die Einstellungsseite diese Bereiche nicht an.
     - Der Code gibt sie dem Assistenten nicht, auch wenn sie früher gewählt wurden. Die Wahl der Person bleibt gespeichert.
   - `KINDLY_MIND_EARLY_HINTS`: Hinweise bei gleichzeitig veränderten Einträgen.
     - Ohne den Schalter gibt es keinen Hinweis, und das Modul wird nicht angeboten.
     - Die eigene Einstellung der Person ist neu standardmäßig aus.
   - `KINDLY_PRO_ALERTS`: das Startseiten-Widget „Außerhalb des üblichen Bereichs“, die Anzahl solcher Werte bei „Begleitete Personen“ und die Pfeile ↑/↓ in der Übersicht für Fachkonten.
     - Der Block „Übliche Bereiche“ in der Personenansicht bleibt. Er beschreibt eine Person, er sortiert nicht.
2. **Assistent:**
   - Der Systemtext bewertet keine Symptome mehr und nennt keine Warnzeichen. Er sagt, dass kindly das nicht beurteilen kann und eine Ärztin es kann (116 117, im Notfall 112).
   - Allgemeine Information über Medikamente und Erkrankungen gibt es nur ohne Bezug auf die eigenen Werte oder Dosen.
   - Werte werden beschrieben, nicht bewertet.
   - Die tägliche Eigenmeldung bezieht sich nur auf Alltagswerte (Bewegung, Schlaf, Training, Ernährung, Körper, Gewohnheiten, Wetter).
   - Die Oberfläche sagt: „Ein Gesprächspartner für Fragen zu deinen Aufzeichnungen und zu gesundem Alltag. Er stellt keine Diagnosen und gibt keine Behandlungsempfehlungen.“
3. **Texte** nach `recht.md` 4.3:
   - Paketnamen: „Stimmung und Antrieb“, „Anspannung und starke Gefühle“, „Blutdruck im Blick“, „Abnehmen“, „Zunehmen“, „Schmerztagebuch“, „Besser schlafen“, „CPAP-Daten“, „Medikamente und Termine“.
   - EPDS als Schwellenwert statt „wahrscheinlich depressiv“, GAD-7 als „Fragebogen zu Ängstlichkeit“.
   - Schlaf als „bewährte Gewohnheiten“ statt „Behandlung von Schlaflosigkeit“.
   - Kein „Infekt“ in Wochenrückblick und Normalbereich.
   - Die Überschrift der Frühwarn-Hinweise ist beschreibend: „Deine Einträge haben sich gemeinsam verändert“.
4. **Zweckbestimmung** als `docs/zweckbestimmung.md`. Module haben ein Feld `purpose` für eine eigene Zeile, wo die Beschreibung nicht reicht.
5. **Test** `tests/test_legal_wording.py`:
   - Paket- und Modultexte (deutsch) werden gegen `tests/legal_terms.txt` geprüft; eine Verneinung („keine Diagnose“) ist erlaubt, Ausnahmen brauchen eine Begründung.
   - Der Systemtext des Assistenten wird geprüft.
   - Die drei Schalter stehen anfangs aus.
6. **ADR-Vorlage** mit einem Abschnitt „Regulatorik“.

## Folgen

- In der Produktion fehlen nach dem Release:
  - die klinischen Bereiche im Assistenten,
  - die Frühwarn-Hinweise,
  - die Abweichungsliste für Fachkonten.
  Ben setzt die Schalter erst nach der Prüfung (Abschnitt 5 des Auftrags).
- Auch auf dev und Staging sind sie aus, bis jemand sie in der Umgebung setzt.
- Die Klasse nach MDCG für R-06 ist laut Gegenprüfung IIa, nicht IIb. Das ändert an der Entscheidung nichts.
