# ADR-0057: Praxisteams und Vertretung durch Angehörige

- Status: Angenommen (Ben 2026-12-04: „Setze alle Ideen um“)
- Datum: 2026-12-04
- Geändert durch: [ADR-0153](0153-teilen-nur-mit-fachleuten-angehoerigenkonto.md)

## Kontext

Fachleute arbeiten oft im Team: Vertretung im Urlaub, mehrere Therapeutinnen einer Praxis. Ältere oder kranke Menschen lassen sich von Angehörigen helfen, oft mit Vollmacht. Beides verändert das Rollenmodell: Bisher sah eine Freigabe genau eine Person, und niemand handelte für jemand anderen.

## Entscheidung

### Praxisteams

1. **Modelle `Practice` und `PracticeMember`** (Konten-Datenbank, Geschäftsdaten):
   - Ein Fachkonto legt die Praxis an und lädt Kolleginnen und Kollegen mit freigegebenem Fachkonto ein; diese treten mit „Annehmen“ bei.
   - Wer die Praxis verwaltet, kann Mitglieder entfernen.
2. **Teilen mit dem Team:**
   - Hat die Person eine Freigabe an ein Praxismitglied, zeigt ihre Freigabe-Karte: „Auch mit dem Team der Praxis teilen: Namen?“.
   - Ein Klick (nach erneuter Anmeldung) legt **je Kollegin eine eigene Freigabe** mit denselben Einstellungen an, und die E-Mail-Benachrichtigung geht raus.
   - Die Person sieht so immer jeden Namen und kann jede Freigabe einzeln beenden.
   - **Später Hinzugekommene werden nur angeboten, nie automatisch einbezogen.**
3. **Keine Änderung an den Datenbank-Regeln:** Jede Freigabe ist eine normale Kontofreigabe.

### Vertretung

4. **Erlaubnis „Darf mich vertreten (Vollmacht)“** in einer Kontofreigabe (`proxy` in `share.items`, vom Wächter-Trigger geschützt):
   - nur für persönliche Konten, nicht für Fachkonten;
   - mit deutlichem Hinweistext: Die vertretende Person sieht alles, auch Tagebuch und Notizen.
5. **Wechseln:**
   - Unter „Mit mir geteilt“ steht der Knopf „Für … handeln“.
   - Die Middleware `accounts.proxy.ProxyMiddleware` (seit ADR-0098 `sharing.proxy`) läuft **vor** dem RLS-Kontext. Sie prüft bei **jeder** Anfrage die Freigabe und setzt dann das Pseudonym im Speicher auf das der Person. RLS und alle Seiten arbeiten danach wie für die Person.
   - Ein Banner zeigt „Du handelst für …“ mit „Zurück zu meinem kindly“.
6. **Grenzen:**
   - Erreichbar ist nur der persönliche Bereich (Werte, Psyche, Kalender, Mappe, Plan, Medikamente usw.).
   - Konto, Sicherheit, Export, Löschen, Teilen und Datenquellen bleiben gesperrt; die Middleware leitet zur Startseite um.
   - Das Nutzerkonto lässt sich während der Vertretung **nicht speichern** (`User.save` wirft einen Fehler). So kann das fremde Pseudonym nie in ein Konto geschrieben werden.
   - Endet die Freigabe oder wird die Erlaubnis entzogen, endet die Vertretung mit der nächsten Anfrage.
7. **Protokoll:** Beginn und Ende stehen im Sicherheitsprotokoll beider Konten; bei der Person mit der vertretenden Person als Handelnde.

## Alternativen

- **Freigabe an die Praxis als Ganzes** (eine Freigabe, Mitgliedschaft in der Datenbank-Regel): weniger Klicks, aber neue Mitglieder sähen Daten ohne Zustimmung, und alle Regeln müssten neu geschrieben werden. Abgelehnt.
- **Vertretung über eigene Schreibregeln je Tabelle** (wie Kalender-Vorschläge): Das wäre bei rund 30 Tabellen fehleranfällig. Der Wechsel des Kontexts nutzt die bestehenden Regeln.
- **Vertretung durch Fachkonten** (z. B. Pflegedienst): Das ist für später möglich, braucht aber eine klare rechtliche Grundlage.

## Konsequenzen

- Die Sicherheit der Vertretung hängt am Code der Middleware (die Datenbank sieht nur „die Person“). Deshalb prüft sie bei jeder Anfrage, Tests decken die Sperren ab, und das Speichern des Kontos ist gesperrt.
- Rechtlich ist zu klären, ob für die Vertretung eine schriftliche Vollmacht nachgewiesen werden muss; vorerst erteilt sie die Person selbst in kindly.
