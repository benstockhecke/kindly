# ADR-0069: Bausteine statt Module, jeder für ein Thema

- Status: Angenommen
- Datum: 2026-12-05

## Kontext

Ben sieht die Module als Bausteine, die ein Paket zusammenstellt. Einige davon bündelten aber zwei Themen, zum Beispiel „Schlaf und CPAP“, „Mitbringbogen und Notfallpass“ oder „Schwangerschaft und nach der Geburt“. Wer nur eines davon brauchte, bekam das andere mit. Bens Vorgabe: Jeder Baustein steht für sich.

## Entscheidung

- **Name:** In der Oberfläche heißen Module jetzt **Bausteine**, etwa „Bausteine und Pakete“ oder „Einzelne Bausteine“. Im Code bleibt es bei `module`.
- **Aufgeteilt:**

  | Bisher | Jetzt |
  |---|---|
  | Schlaf und CPAP | Schlaf · CPAP |
  | Mitbringbogen und Notfallpass | Mitbringbogen · Notfallpass |
  | Schwangerschaft und nach der Geburt | Schwangerschaft · Nach der Geburt |
  | Zyklus (mit Kinderwunsch) | Zyklus · Kinderwunsch (braucht Zyklus) |
  | Stress und Achtsamkeit | Stress · Achtsamkeit |

- **Nur umbenannt**, weil es jeweils ein Thema ist: Skills und Anspannung → Skills (DBT), Aktivitäten und Antrieb → Aktivitäten, Plan und Aufgaben → Aufgaben, Schmerzen und Beschwerden → Schmerz.
- **Pakete** bekommen die passenden Hälften:
  - Einstieg: Tagebuch, Mitbringbogen, Notfallpass.
  - Schlaf und CPAP: Schlaf, CPAP, Mitbringbogen.
  - Stress und Balance: zusätzlich Achtsamkeit.
  - Zyklus und Schwangerschaft: alle vier Frauen-Bausteine außer den Wechseljahren.
- **Freigabebereiche:**
  - „Atemtherapie (CPAP)“ ruht nur, wenn CPAP aus ist.
  - „Schlaf“ ruht erst, wenn Schlaf, CPAP und Besser schlafen alle aus sind.
  - Achtsamkeit gehört zu „Wohlbefinden“.
- **Wirkung der neuen Bausteine:**
  - Der CPAP-Teil des Mitbringbogens erscheint nur mit CPAP.
  - Die Nächte öffnen sich mit Schlaf oder CPAP.
  - Die Übungen auf „Mein Stress“ erscheinen nur mit Achtsamkeit.
- **Bestehende Konten** behalten beide Hälften (Migration `accounts/0018_split_modules`).
- **Einzelne Bausteine:** Die Bereiche sind eingeklappt wie die Pakete. Alle sind zugeklappt, die Kopfzeile nennt die Bausteine und wie viele an sind.

## Konsequenzen

- Ein Test prüft, dass kein Bausteinname „und“ enthält. Ein neuer Baustein, der zwei Themen verbindet, fällt so auf.
- Paketnamen dürfen weiterhin zwei Dinge nennen, etwa „Schlaf und CPAP“, weil Pakete Lebenslagen sind.

## Nachtrag 2026-12-05: Code-Feld bei der Anmeldung

Das 1Password-Plugin erkannte das Feld für den TOTP-Code im zweiten Anmeldeschritt nicht. allauth nennt es nur `code` mit der Beschriftung „Code“.

Eigene Formulare (`accounts/mfa_forms.py`, Einstellung `MFA_FORMS`) geben ihm jetzt eindeutige Merkmale:
- die ID `id_totp_code`;
- die Beschriftung „Einmalcode (TOTP)“;
- den Platzhalter „6-stelliger Code aus deiner Authenticator-App“;
- `autocomplete="one-time-code"` und `autofocus`;
- keine automatische Korrektur.

Der Feldname `code` bleibt, weil allauth ihn liest. Es gibt keine Zifferntastatur und keine Längenbegrenzung, denn im selben Feld wird auch ein Wiederherstellungscode eingegeben. Dasselbe gilt für die erneute Bestätigung vor sensiblen Aktionen.
