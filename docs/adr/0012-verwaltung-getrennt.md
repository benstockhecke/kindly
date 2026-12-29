# ADR-0012: Verwaltung getrennt von der Nutzeroberfläche

- Status: Angenommen (2026-12-01, Ben: „rein zur Administration und von der Oberfläche der Nutzer unterschieden“; Umsetzung von Claude entschieden)
- Datum: 2026-12-01
- Geändert durch: [ADR-0141](0141-grenzen-der-verwaltung.md), [ADR-0142](0142-kontoarten-unveraenderlich.md)

## Kontext

Bisher war ein Admin-Konto zugleich ein normales Nutzerkonto:
- Es konnte Quellen verbinden, Dateien hochladen und eigene Gesundheitsdaten haben.
- Es sah die Nutzeroberfläche mit einem zusätzlichen Link „Verwaltung“.
- Die Verwaltung selbst war Djangos Standard-Admin im Standard-Aussehen.

Damit verschwimmen zwei Rollen. Ein Konto mit Verwaltungsrechten trägt auch Gesundheitsdaten, und man sieht nicht auf einen Blick, in welchem Modus man arbeitet.

## Entscheidung

1. **Admin-Konten sind reine Verwaltungskonten** (`is_staff` oder `is_superuser`):
   - **Erreichbar:** die Verwaltung (`/admin/`) und die Seiten zur Absicherung des eigenen Kontos, also Passwort, MFA, Sitzungen, E-Mail, Sprache.
   - **Gesperrt:** alles andere, also der ganze Nutzerbereich mit jedem künftigen Modul. Aufrufe führen zur Verwaltung (`AdminAccountsAdministrateOnlyMiddleware`). Seit ADR-0141 ist das eine Freigabeliste statt einer Sperrliste.
   - Nach der Anmeldung landen Admin-Konten direkt in der Verwaltung.
   - Wer kindly auch selbst nutzt, hat **ein zweites, normales Konto**.
2. **Gleicher Stil, umgekehrtes Farbschema** (Ben, 2026-12-01, ersetzt das zuerst umgesetzte Schiefergrau/Bernstein):
   - **Gestaltung:** Die Verwaltung nutzt die Gestaltung der Nutzerseiten, also Schrift, kindly-Grün, warme Töne und abgerundete Felder und Kästen.
   - **Farbschema:** Sie zeigt aber **immer das umgekehrte Farbschema**. Bei hellem System sind die Nutzerseiten hell und die Verwaltung dunkel, bei dunklem System umgekehrt. Die Farbwahl von Django ist abgeschaltet, damit das immer gilt.
   - **Marke:** „kindly · VERWALTUNG“.
   - **Gilt überall:** im Django-Admin (`static/css/admin.css`) und auf den Kontoseiten eines Admin-Kontos (`html.admin-mode` in `kindly.css`).
   - **Kein „Website anzeigen“.**
   - **Eine Gruppe „Nutzer und Sicherheit“:** Nutzer, E-Mail-Adressen, Zweite Faktoren, Sitzungen und Sicherheitseinstellungen. Die Modelle von allauth erscheinen dafür als Proxy-Modelle mit deutschen Namen.
   - **„Gruppen“ entfallen,** weil kindly keine Gruppenrechte nutzt. Sitzungen und zweite Faktoren lassen sich nicht von Hand anlegen.
   - **Bezeichnungen:** Djangos „Mitarbeiter-Status“ und „Administrator-Status“ heißen „Verwaltungskonto“ und „alle Rechte“.
   - **Geprüft** mit Screenshots in beiden Farbschemata (Playwright, nur als Werkzeug).
2a. **Eigene Verwaltungsseiten statt Django-Admin** (Ben, 2026-12-01: „sieht noch nach Django aus“). Djangos Admin lässt sich farblich anpassen, behält aber Aufbau und Bedienelemente (Kastenraster, Seitenleiste, „Neueste Aktionen“, Symbol-Links). kindly hat deshalb unter `/administration/` eigene Seiten im Stil der Nutzerseiten (`accounts/administration.py`):
   - **Übersicht:** Kennzahlen zu Konten und Einladungen, Konten ohne zweiten Faktor, Stand der Sicherheitseinstellungen.
   - **Nutzer:** Liste mit Suche und Einladen. Je Konto gibt es: Einladung erneut senden, sperren und entsperren, Sitzungen abmelden, zweiten Faktor entfernen (mit Bestätigung der Identitätsprüfung, ASVS 6.4.4), löschen. „Verwaltungskonto ja/nein“ gibt es seit ADR-0142 nicht mehr: Die Kontoart ändert sich nie.
   - **Sicherheitseinstellungen.**
   - **Regeln für jede Aktion** (geändert durch ADR-0141, E4):
     - das passende Django-Recht;
     - ein Eintrag im Änderungsprotokoll (`LogEntry`, dasselbe wie im Django-Admin);
     - eine frische Anmeldung für alles an Konten, Rechten, Sicherheit, Zeitplan und Fachkonto-Freigaben. Katalog, Wissen und Rückmeldungen brauchen keine frische Anmeldung.
   - **Was nicht geht:** Am eigenen Konto ist nur „andere Sitzungen abmelden“ möglich. Löschen sowie alles an Konten mit allen Rechten bleiben Konten mit allen Rechten vorbehalten.
   - **Djangos Admin** bleibt unter `/admin/` als **„Technische Verwaltung“** für Konten mit allen Rechten, für ungewöhnliche Fälle. Er ist nur über einen kleinen Link auf der Übersicht erreichbar.
3. **Keine Nebenwege:**
   - Djangos eigene Seite „Passwort ändern“ im Admin leitet auf die Seite von kindly um. Sie würde sonst die Abläufe von allauth umgehen, etwa den Hinweis auf beendete Sitzungen.
   - Die Verweise oben rechts im Admin zeigen auf die Kontoseiten von kindly.
4. **Nutzer sehen die Verwaltung nie.** Sie haben keinen Link dorthin und bekommen beim Aufruf 403 (ADR-0011/ASVS, `secure_admin_login`).

## Alternativen

| Alternative | Warum nicht |
|---|---|
| Nur den Django-Admin umgestalten | Zuerst so umgesetzt. Farben und Schrift gingen, Aufbau und Bedienung blieben aber erkennbar Django. Jetzt ist er nur noch die technische Rückfallebene (2a). |
| Verwaltung unter eigenem Hostnamen oder Port, nur aus dem Verwaltungsnetz | Sinnvoll für die Produktion. Heute gibt es nur eine IP und keinen DNS-Namen. Lässt sich später zusätzlich über Caddy einrichten, ohne diese Entscheidung zu ändern. |
| Eine Person = ein Konto mit beiden Rollen | Bequemer, aber genau die Vermischung, die vermieden werden soll. Ein übernommenes Admin-Konto hätte dann zusätzlich eigene Gesundheitsdaten und Quellenschlüssel. |

## Konsequenzen

- **Ben braucht zwei Konten:** ein Admin-Konto  und ein Nutzerkonto für die eigenen Daten.
- **Rechtewechsel:** Wird ein bestehendes Nutzerkonto zum Admin gemacht, kommt es an seine Daten nicht mehr heran, bis die Rechte wieder entzogen sind. Die Daten bleiben unberührt.
- **Für die Produktion:** Die Verwaltung zusätzlich nur aus dem Verwaltungsnetz bzw. VPN erreichbar machen (Caddy-Regel auf `/admin/`).
