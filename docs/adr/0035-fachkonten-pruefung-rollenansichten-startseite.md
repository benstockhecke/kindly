# ADR-0035: Prüfung der Fachkonten, Ansichten je Fachrolle, Startseite für Fachleute

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Fachkonten (ADR-0033) sehen Gesundheitsdaten anderer Menschen. Ben hat festgelegt:
- Fachkonten müssen durch die Verwaltung freigegeben werden, wenn sie sich selbst registrieren oder wenn der Verdacht besteht, dass jemand sein Fachkonto über ein eigenes Nutzerkonto anlegt.
- Jede Fachrolle (Ergotherapie, Ärztin/Arzt, Training …) soll eine eigene Ansicht mit den Punkten bekommen, die sie interessieren.
- Fachleute sollen auf der Startseite Widgets haben, darunter eine Liste der betreuten Personen und eine Übersicht aller Personen.

## Entscheidung

### Prüfung durch die Verwaltung

- **Zustand am Konto:** `User.review` ist „freigegeben“, „wartet auf Prüfung“ oder „abgelehnt“, dazu der Grund (`review_note`).
- **Selbst registriert:** Das Konto wartet immer auf Prüfung.
- **Per Einladung angelegt:** Das Konto ist freigegeben, außer bei Verdacht:
  - **Ähnliche Adresse:** Sie ist nach Entfernen von „+Zusatz“ und Punkten dasselbe Postfach wie eine eigene Adresse der einladenden Person (`anna+arzt@` und `anna@`).
  - **Gleiches Gerät:** Die erste Anmeldung, oder schon das Setzen des Passworts über den Einladungslink, kommt aus demselben Netz und Browser wie die Einladung. Verglichen wird ein mit dem Serverschlüssel gebildeter Hash aus gekürzter IP und Browserkennung; er wird nach dem einen Vergleich gelöscht.
- **Vor der Freigabe** sieht ein Fachkonto niemandes Daten. Es kommt nur auf eine Warteseite und in sein Profil. Die Middleware und die Ansichten prüfen das beide.
- **Verwaltungsseite „Fachkonten“:** Recht `accounts.review_professional`, in der Rolle „Support“ enthalten.
  - **Sichtbar sind nur die eigenen Angaben** des Kontos (Name, Beruf, Praxis, E-Mail bestätigt?) und der Grund der Prüfung. Nie, um wessen Daten es geht und wer eingeladen hat; die Verwaltung sieht keine Gesundheitsdaten (ADR-0012).
  - **Freigeben oder Ablehnen** wird im Sicherheitsprotokoll und im Änderungsverlauf festgehalten. Bei Freigabe geht eine E-Mail an die Fachperson.
- **Neuer Beruf:** Ergotherapie.

### Ansicht je Fachrolle

`sharing/profiles.py` legt je Beruf fest, welche Werte zuerst interessieren, in Reihenfolge:

| Rolle | Zuerst |
|---|---|
| Ärztin/Arzt | AHI, CPAP-Nutzung, Leckage, Ruhepuls, HRV, SpO2, Atemfrequenz, Schlafdauer, Gewicht, Schritte, alle Laborwerte |
| Psychotherapie | Schlafdauer, Wachzeit, Schlafwert, Stress, Body Battery, HRV, Schritte, Aktivminuten |
| Physiotherapie | Schritte, Aktivminuten, Trainingsdauer und -last, Ruhepuls, Gewicht, Schlaf |
| Ergotherapie | Schritte, Aktivminuten, Schlaf, Wachzeit, aktive Kalorien, Stress, Body Battery |
| Ernährungsberatung | Gewicht, Körperfett, Kalorien, Trinkmenge, Schritte, Schlaf |
| Training | Trainingslast und -dauer, VO2max, HRV, Ruhepuls, Schlaf, Body Battery, Schritte |
| Pflege | Schlaf, Schritte, Ruhepuls, SpO2, Gewicht, CPAP-Nutzung, Trinkmenge |

- **Darstellung:** Die Personenansicht beginnt mit diesem Schwerpunkt: 7-Tage-Mittel, letzter Wert, Linie der letzten 30 Tage, Normalbereich und ein Hinweis, wenn seit über einer Woche nichts kam.
- **Welches Profil:** Bei Fachkonten bestimmt der eigene Beruf das Profil, sonst die Beziehungsart der Freigabe.
- **Freigabe bleibt maßgeblich:** Was sichtbar ist, entscheidet weiterhin allein die Freigabe. Das Profil ordnet nur.

### Startseite für Fachleute

Dasselbe Widget-Raster wie für Personen (verschieben, Größe ändern, hinzufügen, einstellen), aber eigene Widget-Arten:
- **Übersicht aller Personen:** eine Zeile je Person, Spalten aus dem Profil der eigenen Rolle, 7-Tage-Mittel mit ↑/↓ gegenüber dem persönlichen Normalbereich, „Daten bis“.
- **Begleitete Personen:** Liste mit Hinweiszahl und letztem Datentag.
- **Außerhalb des Normalbereichs:** Personen mit Werten auf der Seite der Belastung.
- **Eine Person:** frei wählbar.
- **Neue und endende Freigaben.**

Jede Person wird in ihrem eigenen Lesekontext gelesen, Row-Level Security entscheidet also je Freigabe. Genutzt wird nur, was deren Punkte erlauben.

## Alternativen

- **Alle Fachkonten prüfen, auch eingeladene:** sicherer, aber jede Einladung der eigenen Ärztin würde auf die Verwaltung warten. Die gezielten Verdachtsfälle treffen die Umgehung, um die es geht.
- **Gerätevergleich über das Sitzungsverzeichnis:** würde Sitzungen zweier Konten verknüpfen und speichern. Ein einmaliger Hash ist sparsamer.
- **Feste Ansicht je Rolle ohne Widgets:** einfacher, aber gegen Bens Wunsch nach einer Startseite wie bei Personen.

## Konsequenzen

- Die Verdachtsprüfung ist eine Hürde, kein Beweis. Wer ein zweites Postfach und ein anderes Gerät nutzt, kommt durch. Der verlässliche Weg bleibt eine echte Berufsprüfung (offen, ADR-0033).
- Rollen, die beim ersten Start schon angelegt waren, bekommen das neue Recht nicht automatisch. Die Verwaltung ergänzt es bei Bedarf unter „Rollen“.

## Nachtrag 2026-12-10: weitere Berufe

Ben hat drei Berufe dazugenommen und einer bestehenden eine eigene Sicht gegeben. Alle bleiben gewöhnliche Fachkonten mit demselben Prüfweg und denselben Rechten; sichtbar ist weiter nur, was die Person freigibt. Der Beruf bestimmt nur, welche Werte zuerst stehen.

| Schlüssel | Beruf | Was zuerst steht |
|---|---|---|
| `midwife` | Hebamme | Blutdruck, Gewicht, Puls, Schlaf, Stimmung, Blutung, Schritte |
| `diabetes` | Diabetesberatung | Glukose (Mittel, Minimum, Maximum), Gewicht, Kalorien, Bewegung, Schlaf; dazu alle Laborwerte |
| `peer` | Genesungsbegleitung, Selbsthilfe | Stimmung, Energie, Anspannung, Schlaf, erledigte Aktivitäten, Suchtdruck, Schritte |
| `addiction` | Suchtberatung (bisher ohne eigene Sicht) | Konsum, Suchtdruck, Getränke, Stimmung, Anspannung, Schlaf, Schritte |

- **Genesungsbegleitung:** Sie ist kein Heilberuf. Bei der Prüfung zählen Ausbildung (z. B. EX-IN) oder Träger statt eines Kammerregisters. Ihre Sicht zeigt zuerst keinen Drang zur Selbstverletzung; den sieht sie nur, wenn die Person die Bereiche teilt.
- **Tests:** `tests/test_professions.py`.
