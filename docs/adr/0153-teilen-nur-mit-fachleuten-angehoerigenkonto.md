# ADR-0153: Teilen ohne Vergleich – Konten für Fachleute und pflegende Angehörige, kurze Links für das Umfeld

- Status: Angenommen
- Datum: 2026-12-10
- Ändert ADR-0014 (Abschnitt 2), ADR-0033 (Gast-Links), ADR-0057 (für jemanden handeln), ADR-0149 (Nachrichten)
- Ergänzt durch ADR-0154 (zwei Rollen hinter einer Anmeldung)

## Kontext

**Bisher:** Eine Person konnte ihre Daten mit einem anderen Personenkonto teilen, als „Partner“, „Familie“ oder „Freund“. Die andere Person sah sie dann unbefristet unter „Mit mir geteilt“, neben ihren eigenen.

**Ben (2026-12-10):**
- „Ich will nicht, dass Nutzer untereinander Daten sehen. Ich befürchte, dass es dadurch zu Vergleichen kommt.“
- „Bestehende Freigaben zwischen Nutzern auflösen, das war so nie gedacht.“
- „Gast-Links können auch an Freunde gehen, aber diese gelten nur kurz. Die Gast-Links an Fachpersonen sollen die Möglichkeit haben, über einen längeren Zeitraum zu funktionieren.“

**Pflegende Angehörige:** Ben: „Das Angehörigenkonto soll eine Sonderstellung haben … für pflegende Angehörige.“ Eine Person kann daneben ihr eigenes Personenkonto haben; das sind zwei Rollen einer Person.

## Entscheidung

### Wer was bekommt

| Empfänger | Mit Konto | Per Gast-Link |
|---|---|---|
| Fachleute (Ärztin, Therapie, Ernährung, Training, Pflegedienst) | ja, wie bisher; nur ein Fachkonto nimmt die Freigabe an | ja, bis 90 Tage wie bisher |
| Pflegende Angehörige | ja, **nur mit einem Angehörigenkonto**; auf Wunsch mit „für mich handeln“ | nein |
| Menschen aus dem Umfeld (Partner, Familie, Freund) | **nein** | ja, **1 Tag oder 7 Tage**, ohne freies Datum, nicht verlängerbar |

**Umsetzung:**
- **Personenkonten nehmen keine Freigabe mehr an** (`sharing.context.claim_shares`). Auch eine Freigabe an eine Ärztin wird nur von einem Fachkonto angenommen. Einladungen aus „Teilen“ legen deshalb nur noch Fachkonten an.
- **Formular:** Wer „Partner“, „Familie“ oder „Freund“ wählt, sieht nur den Link und nur die Dauern „1 Tag“ und „7 Tage“. Das Formular lehnt anderes ab.
- **Nachträgliches Ändern:** Beim Bearbeiten bleibt eine Freigabe in ihrer Gruppe. Ein langer Link an eine Ärztin kann nicht nachträglich zum Link an einen Freund werden.
- **Für jemanden handeln (ADR-0057):** Das geht nur noch mit einem Angehörigenkonto. Bestehende Vertretungen über Personenkonten enden mit ihren Freigaben.

### Bestehende Freigaben und die Regel in der Datenbank

Ben: Freigaben zwischen Personen „sollen grundsätzlich nicht möglich sein“. Deshalb gibt es keinen täglichen Aufräumdienst, sondern eine Regel in der Datenbank.

**Einmalig** (Migration `sharing/0027_no_sharing_between_people`):
- **Endet:** jede Freigabe mit Konto für Partner, Familie oder Freund, angenommen oder noch wartend;
- **Endet:** jede Freigabe, die ein Personenkonto angenommen hat, gleich mit welcher Beziehung;
- **Gekürzt:** Links an Menschen aus dem Umfeld enden spätestens sieben Tage nach ihrem Anlegen. Links an Fachleute behalten ihre Zeit.

Es gehen keine Mails hinaus. Die beendeten Freigaben bleiben als Nachweis der Einwilligung stehen.

**Danach verbietet die Datenbank** (Check-Constraints auf `share`):
- `share_private_short_link`: Eine Freigabe für Partner, Familie oder Freund ist ein Link, der höchstens sieben Tage nach dem Anlegen endet.
- `share_relative_account`: Eine Freigabe für pflegende Angehörige geht an ein Konto.

Dass ein Personenkonto nie eine Freigabe annimmt, prüft `claim_shares`. Die Konten liegen in der anderen Datenbank, deshalb geht das nicht als Constraint.

### Das Angehörigenkonto

**Kontoart:** Es ist eine vierte Kontoart (`account_type = "relative"`), neben Personen-, Fach- und Verwaltungskonto. Sie steht wie die anderen beim Anlegen fest (ADR-0142).

**Wie es entsteht:**
- **Nur auf Einladung:** Die gepflegte Person teilt unter „Teilen“ mit „Pflegende Angehörige“ und gibt eine E-Mail-Adresse an. Gibt es dafür noch kein Konto, legt die Einladung ein Angehörigenkonto an. Eine eigene Registrierung gibt es nicht.
- **Keine Prüfung durch die Verwaltung:** Für Angehörige gibt es kein Register, gegen das sie prüfen könnte. Die Einladung durch die gepflegte Person ist die Prüfung.
- **Eine Adresse, zwei Rollen:** Wer schon ein Konto hat, bekommt die Rolle als zweites Profil hinter derselben Anmeldung und wechselt im Menü (ADR-0154).

**Was es kann:**
- **Keine eigenen Gesundheitsdaten:** keine Bausteine, keine Datenquellen, kein Assistent, keine Einwilligung zur Verarbeitung eigener Gesundheitsdaten. Das ist dieselbe Grenze wie bei Fachkonten (`User.accompanies`).
- **Startseite:** „Menschen, die ich pflege“, mit derselben Übersicht wie bei Fachkonten. Die Sicht für pflegende Angehörige zeigt zuerst Blutdruck, Puls, Gewicht, Trinkmenge, Schlaf, Stimmung und Schritte. Vorgeschlagen werden die Bereiche Medikamente, Vitalwerte, Körper, Schlaf und Befinden.
- **Keine Nachrichten:** Angehörige schreiben über kindly keine Nachrichten mit der gepflegten Person (Ben: „Angehörige müssen mit den Nutzern keine Nachrichten schreiben können.“). Nachrichten (ADR-0149) bleiben Fachleuten vorbehalten (`MESSAGE_ROLES`).
- **Für die Person handeln:** Nur ein Angehörigenkonto darf das, und nur mit der Erlaubnis in der Freigabe. Beim Wechsel gilt es im Speicher als Personenkonto der Person. Gespeichert wird das Konto dabei nie (ADR-0057).

**Wer die Freigabe annimmt** (`claim_shares`):

| Kontoart | nimmt an |
|---|---|
| Fachkonto | fachliche Beziehungen |
| Angehörigenkonto | „Pflegende Angehörige“ |
| Personenkonto | nichts |

Eine Mail über eine Freigabe geht nur an ein bestehendes Konto der passenden Art. Bei pflegenden Angehörigen mit einem Personen- oder Fachkonto unter derselben Adresse legt die Einladung das Angehörigenprofil an (ADR-0154).

## Alternativen

- **Auslaufen lassen:** Freigaben zwischen Personen bis zu ihrem Ende weiterlaufen lassen. Ben wollte das ausdrücklich nicht.
- **Kürzere Links für Fachleute:** Gast-Links auch für Fachleute auf zwei Wochen begrenzen. Ben will, dass Fachleute einen Link auch länger nutzen können, etwa ohne kindly-Konto über eine Behandlung hinweg.

## Konsequenzen

- **„Mit mir geteilt“** bleibt für Personenkonten leer und verschwindet aus ihrem Menü, weil die Seite nur erscheint, wenn es etwas gibt.
- **Tests:** `tests/test_sharing_people.py`. Bestehende Tests, die mit einem Personenkonto als Empfänger arbeiteten, nutzen jetzt ein Fachkonto.
- **Verwaltung:** In der Kontenliste ist „Angehörigenkonto“ eine eigene Art, mit eigenem Filter.
- **Tests:** `tests/test_sharing_people.py` (auch Angehörigenkonto und Handeln); `tests/test_practice_proxy.py` handelt jetzt mit einem Angehörigenkonto.

## Regulatorik

- **DSGVO:** Weniger Empfänger, kürzere Fristen (Art. 5 Abs. 1 lit. c, Art. 25). Im Verarbeitungsverzeichnis (Tätigkeit 4) stehen als Empfänger jetzt: Fachleute, pflegende Angehörige mit eigenem Konto, das Umfeld nur per Link für höchstens 7 Tage.
- **MDR:** nicht berührt.
