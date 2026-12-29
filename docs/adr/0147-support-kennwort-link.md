# ADR-0147: Support-Rollen senden einen Link für ein neues Kennwort

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0014 (Rollen), ADR-0141 (Verwaltung)

## Kontext

Ben (2026-12-10): „Außerdem will ich eine Option haben, dass bestimmte Verwaltungshilfen auch Nutzer verwalten können, also auch MFA oder Kennwort zurücksetzen können.“

Rollen mit einzelnen Rechten gibt es seit ADR-0014. Die vordefinierte Rolle „Support“ konnte bereits:
- einladen;
- sperren und entsperren;
- Sitzungen abmelden;
- einen verlorenen zweiten Faktor entfernen.

Ein Kennwort zurückzusetzen ging bisher nur über „Kennwort vergessen“ durch die Person selbst.

## Entscheidung

- **Neues Recht „Einen Link für ein neues Kennwort senden“** (`accounts.send_password_reset`). Es steckt in den Rollen „Support“ und „Volle Verwaltung“; bestehende Installationen bekommen es per Migration. Jede andere Rolle kann es in der Verwaltung unter „Rollen“ dazubekommen.
- **Die Verwaltung setzt nie ein Kennwort und sieht keines.** Die Aktion schickt den üblichen Link zum Zurücksetzen (von allauth) an die Adresse des Kontos. Die Person wählt ihr Kennwort selbst.

  Verworfen: ein Einmal-Kennwort, das der Support setzt und weitergibt. Es läge dann eine Zeit lang bei einer zweiten Person und liefe über Telefon oder Mail.
- **Wie beim Entfernen des zweiten Faktors:**
  - nur nach geprüfter Identität (Häkchen „Identität geprüft“);
  - nicht am eigenen Konto;
  - an Verwaltungskonten nur mit allen Rechten (ADR-0141);
  - alle Sitzungen des Kontos enden;
  - es gibt einen Eintrag im Sicherheitsprotokoll der Person („Link für ein neues Kennwort von der Verwaltung gesendet“) und im Audit-Log (ADR-0148).
- **Gesperrte oder gerade gelöschte Konten** bekommen keinen Link.

## Konsequenzen

- Support kann jetzt beide Wege zurück ins Konto eröffnen: Kennwort und zweiter Faktor.
- Eine Person mit falscher oder verlorener Mailadresse erreicht der Link nicht. Das bleibt Absicht: Die Adresse ändert nur die Person selbst.
