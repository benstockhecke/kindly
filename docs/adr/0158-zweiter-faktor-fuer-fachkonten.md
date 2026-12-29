# ADR-0158: Zweiter Faktor für Fachkonten

- Status: Angenommen
- Datum: 2026-12-11
- Auftrag: [docs/auftrag-fachrollen-ui-2026-12-10.md](../auftrag-fachrollen-ui-2026-12-10.md), FUI-13, Entscheidung E9

## Kontext

Fachkonten lesen Gesundheitsdaten anderer Menschen und meldeten sich bisher mit dem Passwort allein an. `RequireMFAMiddleware` verlangte den zweiten Faktor nur:

- für Verwaltungskonten;
- oder für alle, wenn die Sicherheitseinstellungen es vorgeben.

Die Daten sind besonders geschützt (DSGVO Art. 9), und die Sicherung muss dem Stand der Technik entsprechen (Art. 32).

## Entscheidung

**Freigegebene Fachkonten brauchen einen zweiten Faktor.**
- **Übergangsfrist:** 14 Tage. Sie beginnt an einem Stichtag (`KINDLY_PRO_MFA_FROM`, Voreinstellung 2026-12-11) oder bei der Anlage des Kontos, je nachdem, was später ist.
- **Während der Frist:** Ein Hinweis oben auf jeder Seite nennt das Datum und verlinkt die Einrichtung.
- **Danach:** Das Konto erreicht nur noch die Einrichtungsseiten, wie ein Verwaltungskonto ohne zweiten Faktor.
- **Konten in Prüfung:** Sie kommen weiter auf die Warteseite.

**Angehörigenkonten:** Das Profil empfiehlt den zweiten Faktor, verlangt ihn aber nicht.

Der zweite Faktor gehört zur Anmeldung, nicht zum Profil (ADR-0154).

## Alternativen

- **Pflicht ab sofort:** Das sperrt alle freigegebenen Fachkonten am Tag des Releases aus, ohne Vorwarnung.
- **Ein Feld „fällig am“ am Konto:** Das braucht eine Migration der Kontendatenbank. Stichtag und Anlagedatum reichen für die Frist. Der Betreiber kann den Stichtag für die Produktion über die Umgebung setzen.
- **Pflicht auch für Angehörige:** Angehörige lesen meist eine Person, oft für ältere Menschen ohne Smartphone-Routine. Dort ist die Hürde größer als der Gewinn.

## Begründung

Wer die Daten vieler Menschen liest, ist ein lohnendes Ziel. Ein zweiter Faktor ist heute Stand der Technik. Die Frist gibt allen Zeit, ihn ohne Druck einzurichten.

## Konsequenzen

- **Produktion:** `KINDLY_PRO_MFA_FROM` sollte dort auf den Tag des Releases gesetzt werden. Sonst beginnt die Frist am 2026-12-11, und Fachkonten mit älterem Konto sind ab 2026-12-25 gesperrt, bis sie den zweiten Faktor einrichten.
- **Neue Fachkonten:** Sie haben 14 Tage ab der Anlage. Dauert die Prüfung lange, ist die Frist nach der Freigabe kürzer.
- **Tests:** `tests/test_pro_roles.py` prüft drei Fälle: Banner in der Frist, nur die Einrichtungsseiten danach, Warteseite in der Prüfung.

## Regulatorik

- Zweckbestimmung, MDR: keine Änderung.
- Neue Empfänger: keine.
- `docs/recht/dsfa.md`: Die Maßnahme „zweiter Faktor für Fachkonten“ kommt als Schutz der Vertraulichkeit hinzu.
