# ADR-0184: Vertrautes Gerät

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Jede Sitzung endet nach 30 Minuten ohne Aktivität und spätestens 12 Stunden nach der Anmeldung (ASVS 7.3, `docs/asvs-l2.md`); „diesem Browser vertrauen“ ist für den zweiten Faktor bewusst aus (`MFA_TRUST_ENABLED = False`). Wer kindly als App (PWA) auf dem Handy nutzt, muss sich dort fast bei jedem Öffnen neu anmelden, samt zweitem Faktor. Ben (2026-12-14): Gibt es eine Möglichkeit, das auf einem Gerät freizügiger einzustellen? Entscheidung: Weg A, „vertrautes Gerät“, wie empfohlen.

## Entscheidung

- **Die Person markiert ein Gerät selbst als vertraut** (Einstellungen → Sicherheit → „Dieses Gerät“, `/settings/this-device/`). Diese eine Sitzung dauert dann `trusted_device_days` (Voreinstellung **30 Tage**) ab dem Markieren, ohne Inaktivitäts- und Höchstgrenze; das Sitzungscookie lebt genauso lange, die Sitzung bekommt eine neue Kennung.
- **Nur direkt nach einer Anmeldung mit zweitem Faktor:** Die Sitzung muss mit dem zweiten Faktor begonnen haben, und das Markieren verlangt eine frische Bestätigung (Passwort oder Faktor, wie jede heikle Aktion).
- **Nur für Personen mit eigenem zweiten Faktor:** Verwaltungs-, Fach- und begleitende Konten bleiben bei den strengen Grenzen, weil sie Daten anderer sehen. Entfällt der zweite Faktor oder wird das Konto ein solches, gelten sofort wieder die normalen Grenzen.
- **Heikle Aktionen fragen weiter nach:** Passwort, E-Mail, zweiter Faktor, Datenexport, Konto löschen, Sitzungen beenden verlangen wie bisher eine Bestätigung innerhalb von 5 Minuten.
- **Beenden:** auf derselben Seite („Diesem Gerät nicht mehr vertrauen“, meldet dort ab), unter „Angemeldete Geräte“ (die Sitzung beenden) oder durch ein neues Passwort: Ein geändertes oder zurückgesetztes Passwort beendet alle anderen vertrauten Sitzungen.
- **Betreiberschalter:** In der Verwaltung (Sicherheitseinstellungen) 0 bis 90 Tage; 0 schaltet es aus, eine bestehende Vertrauensstellung gilt dann beim nächsten Aufruf nicht mehr.
- **Protokoll:** „Gerät als vertraut markiert“ und „Gerät nicht mehr vertraut“ stehen im eigenen Sicherheitsprotokoll.

## Alternativen

- **Passkey zum schnellen Entsperren** (Weg B): Die Sitzung liefe weiter ab, die Anmeldung wäre nur ein Fingerabdruck. Sicherer, aber die Anmeldungen bleiben häufig; setzt eingeschaltete Passkeys voraus. Als Ergänzung möglich (App verlangt beim Öffnen die Gerätesperre).
- **Grenzen für alle anheben** (Weg C): Gälte auch für fremde Rechner und Fachkonten; hilft über Nacht trotzdem nicht.
- **„Diesem Browser vertrauen“ von allauth** (überspringt nur den zweiten Faktor): Das Passwort bliebe bei jeder Anmeldung nötig; am Handy kaum besser.

## Begründung

Auf einem persönlichen, gesperrten Handy schützt die Gerätesperre vor Fremden; ständige Neuanmeldungen schützen dort kaum mehr, führen aber dazu, dass die App weniger genutzt wird. Die Person entscheidet je Gerät, der Betreiber kann es abschalten, heikle Aktionen bleiben geschützt.

## Konsequenzen

- **Bewusste Abweichung von ASVS 7.3.1/7.3.2 und NIST SP 800-63B (AAL2: höchstens 24 Stunden, 30 Minuten Inaktivität)** für Sitzungen, die die Person ausdrücklich so markiert. In `docs/asvs-l2.md` vermerkt.
- Wer das entsperrte Gerät in der Hand hat, kommt ohne Anmeldung an die Daten. Die Seite sagt das vor dem Markieren.
- Ein verlorenes Gerät beendet die Person unter „Angemeldete Geräte“ von einem anderen Gerät aus oder mit einem neuen Passwort.

## Regulatorik

- Datenschutz (Art. 32 DSGVO): Die Abwägung ist hier festgehalten; Voreinstellung bleibt die strenge Sitzung, das Vertrauen ist eine bewusste Wahl der Person je Gerät. In der Datenschutzerklärung ist nichts zu ändern (keine neue Verarbeitung; das Sitzungscookie lebt länger).
