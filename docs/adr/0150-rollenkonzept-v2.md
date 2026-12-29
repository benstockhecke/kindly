# ADR-0150: Rollenkonzept v2 – Eigentümer, Rechte nach Bereichen, Rollen gehören dem Release

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0014 (Rollen und Berechtigungen), ADR-0141 (Verwaltung), ADR-0145 (Gruppen)

## Kontext

Ben (2026-12-10): „Schaue dir einmal das aktuelle Rollenkonzept an, prüfe die Sinnhaftigkeit und entwickle daraus eine verbesserte Version.“ Und dann: „Überarbeite das aktuelle Konzept einmal so, wie du es empfehlen würdest.“

Die Grundidee von ADR-0014 trägt weiter:
- drei Kontoarten, die nie ineinander übergehen (ADR-0142);
- fein geschnittene Rechte;
- Rollen vergibt nur, wer alle Rechte hat.

Die Prüfung fand diese Schwächen:

1. **Vordefinierte Rollen veralteten.** Sie wurden nur beim ersten Anlegen befüllt. Spätere Rechte kamen nur dazu, wenn eine Migration daran dachte. Auf kindly-dev fehlten:
   - „Volle Verwaltung“ 8 Rechte (Rückmeldungen, Zeitplan, Wissen, Nutzung);
   - „Support“ das Prüfen von Fachkonten.

   Geänderte Beschreibungen kamen nie an.
2. **Verdeckte Macht über Gruppen.** Wer Personen zu Gruppen hinzufügen durfte, schaltete ihnen damit medizinische Funktionen frei. Das Schalten selbst war „Alle Rechte“ vorbehalten.
3. **Unübersichtlich.** Im Rollen-Editor standen 35 Rechte ungegliedert untereinander.
4. **Rollen passten nicht zu den Aufgaben:**
   - „Prüfung“ konnte mehr, als ihre Beschreibung sagte.
   - „Sicherheit“ sah das Audit-Log nicht.
   - „Support“ entschied über Fachkonten.
   - Für den Betrieb gab es keine Rolle.
5. **Missverständliche Namen.** „Volle Verwaltung“ war nicht alles; „Alle Rechte“ war ein Haken daneben.

## Entscheidung

### A. Vordefinierte Rollen gehören dem Release

- Jede vordefinierte Rolle hat einen festen Schlüssel (`AdminRole.key`). Nach jedem `migrate` gleicht `accounts.roles.ensure_predefined_roles` Name, Beschreibung und Rechte mit dem Code ab.
- **In der Verwaltung lassen sie sich nur ansehen und kopieren,** nicht ändern und nicht löschen. Wer andere Rechte braucht, legt mit „Kopieren“ eine eigene Rolle an. Eigene Rollen fasst kein Update an.
- Hat eine eigene Rolle schon den Namen einer neuen vordefinierten, behält sie ihn. Die vordefinierte heißt dann „‹Name› (kindly)“.

### B. Eigentümer statt „Alle Rechte“

- Die Stufe über allen Rollen heißt jetzt **Eigentümer** (technisch weiter `is_superuser`).
- **Nur Eigentümer können:**
  - Rollen vergeben und ändern;
  - weitere Eigentümer ernennen;
  - Verwaltungskonten verwalten und einladen;
  - Konten löschen;
  - die medizinischen Funktionen schalten;
  - die Mitglieder der Gruppen ändern, die medizinische Funktionen bekommen (D);
  - die Freigabepflicht für Bausteine schalten.
- Niemand kann sich die Eigentümerschaft selbst nehmen. Damit bleibt immer mindestens ein Eigentümer.
- Die Rollenseite nennt alle Eigentümer.

### C. Rechte nach Bereichen

Der Editor zeigt die Rechte in zwölf Bereichen:

| Bereich | Rechte |
|---|---|
| Konten | ansehen, einladen |
| Hilfe bei Konten | sperren, Sitzungen abmelden, Kennwort-Link, zweiten Faktor entfernen |
| Fachkonten | prüfen und freigeben |
| Sicherheit | Einstellungen ansehen, ändern |
| Protokolle | Sicherheitsprotokoll, Audit-Log, Betriebsprotokoll |
| Angebot | Bausteine ansehen, schalten, installieren, Änderungen freigeben |
| Gruppen von Personen | ansehen, anlegen, Mitglieder, löschen |
| Medizinische Funktionen | ansehen |
| Betrieb | Ankündigungen (ansehen, anlegen, ändern, löschen), Wartungsmodus, Zeitplan (ansehen, ändern) |
| Inhalte | Katalog (ansehen, ändern), Recherchewissen (ansehen, freigeben) |
| Rückmeldungen aus der Beta | lesen, einordnen |
| Nutzung | Summen ansehen |

**Heikle Rechte** sind mit „heikel“ und dem Grund markiert:
- Kennwort-Link und zweiten Faktor entfernen: öffnen den Weg zurück in ein Konto.
- Sicherheitseinstellungen ändern.
- Audit-Log: zeigt, wen die Verwaltung angesehen hat.
- Gruppenmitglieder.
- Wartungsmodus.
- Rückmeldungen: Seitenbilder können Gesundheitswerte zeigen.

Neue Rechte gibt es nicht: Was ein eigenes Recht bräuchte, aber Macht über alle bedeutet, bleibt beim Eigentümer (B).

### D. Gruppen mit medizinischen Funktionen sind geschützt

- **Was als geschützt gilt:** eine Gruppe, der in `medical_part` eine medizinische Funktion gegeben ist, ob gerade eingeschaltet oder nicht.
- **Was nur Eigentümer dürfen:** ihre Mitglieder hinzufügen oder entfernen und sie löschen.
- **Prüfung bei jedem Speichern:** Die Datenbank wird direkt gefragt, nicht der 5-Sekunden-Zwischenspeicher.
- **Andere Gruppen,** etwa reine Testgruppen für Bausteine (ADR-0146), bleiben beim Recht „Mitglieder“.
- **In der Liste** sind geschützte Gruppen mit „geschützt“ markiert.

### E. Neuer Satz vordefinierter Rollen

| Rolle | Rechte |
|---|---|
| Support | Konten ansehen und einladen, Hilfe bei Konten, Sicherheitsprotokoll |
| Fachkonten-Prüfung (neu) | Fachkonten prüfen, Konten ansehen |
| Sicherheit | Sicherheitseinstellungen, alle drei Protokolle, sperren, Sitzungen abmelden, Konten ansehen |
| Betrieb (neu) | Ankündigungen, Wartungsmodus, Zeitplan, Betriebsprotokoll |
| Angebot (bisher „Bausteine“) | Bausteine ansehen, schalten, installieren; Gruppen (ohne geschützte) |
| Inhalte (neu) | Katalog, Recherchewissen |
| Rückmeldungen (neu) | lesen und einordnen |
| Prüfung | jedes „ansehen“ außer Rückmeldungen und Recherchewissen; ändert nichts |
| Verwaltung (bisher „Volle Verwaltung“) | jedes Recht; was Eigentümern vorbehalten ist, bleibt bei ihnen |

„Änderungen anderer freigeben“ (Bausteine) steckt bewusst nicht in „Angebot“: Wer Bausteine ändert, soll nicht auch freigeben. Es steckt in „Verwaltung“ oder in einer eigenen Rolle.

### F. Übergang: Kein Konto bekommt durch das Update andere Rechte

Die Migration `accounts/0033_role_keys` behandelt jede bisherige vordefinierte Rolle so:
- **Mit Mitgliedern:** Sie wird zur eigenen Rolle „‹Name› (bisher)“, mit genau ihren Rechten und Mitgliedern. Die vordefinierte Rolle entsteht danach neu, zunächst ohne Mitglieder.
- **Ohne Mitglieder:** Sie bekommt nur ihren Schlüssel und wird beim Abgleich umbenannt und angepasst.

Die Migration läuft nach den letzten Migrationen, die vordefinierten Rollen Rechte gaben (`modules/0004`, `notices/0002`, `accounts/0031`). Eine „(bisher)“-Rolle hat also genau das, was das vorige Release gegeben hätte.

Danach entscheidest du je Konto, ob es eine der neuen Rollen bekommt. Die „(bisher)“-Rolle kannst du dann löschen.

Das beantwortet die offene Frage, ob „Volle Verwaltung“ in der Produktion beim Update stillschweigend neue Rechte bekommt, etwa Rückmeldungen mit Seitenbildern: Nein.

### G. Pflege

- **Auf der Kontoseite** steht, wann und von wem die Rollen zuletzt geändert wurden (aus dem Sicherheitsprotokoll).
- **Die Rollenseite** nennt Verwaltungskonten, die seit 90 Tagen nicht angemeldet waren oder nie, auch Eigentümer. Ungenutzte Rechte sind ein Risiko.

## Alternativen

- **Vordefinierte Rollen weiter editierbar lassen und nur fehlende Rechte nachtragen:**
  - Eine bewusst entfernte Berechtigung käme mit dem nächsten Update zurück.
  - Ein Recht, das der Code einer Rolle wegnimmt, bliebe für immer.

  Verworfen: Nur „gehört dem Release“ oder „gehört dir“ ist eindeutig.
- **Beim Update die Rechte der Mitglieder einfach erweitern:** Das ist bequemer, aber ein Konto der Rolle „Volle Verwaltung“ sähe dann ungefragt Seitenbilder mit Gesundheitswerten. Verworfen zugunsten von F.
- **Ein eigenes Recht „Gruppen mit medizinischen Funktionen ändern“:** Wer es vergeben bekommt, schaltet faktisch medizinische Funktionen. Das gehört zum Eigentümer wie das Schalten selbst.
- **Vier-Augen-Prinzip für Eigentümer-Aktionen** (wie die Freigabe bei Bausteinen): **zurückgestellt**. Mit einem einzigen Eigentümer lässt es sich nicht einschalten und nicht sinnvoll testen. Es lohnt sich, sobald es einen zweiten Eigentümer gibt; der Weg ist derselbe wie bei `BlockRequest`.

## Begründung

- Ein Update ändert jetzt nie still die Rechte eines Kontos. Der Code bestimmt die vordefinierten Rollen, die Verwaltung bestimmt alles Eigene.
- Macht über viele, nämlich Rechte vergeben, medizinische Funktionen und Verwaltungskonten, liegt an einer sichtbaren Stelle: beim Eigentümer.
- Die neuen Rollen schneiden nach Aufgaben, die in der Beta wirklich anfallen: Support, Fachkonten, Sicherheit, Betrieb, Angebot, Inhalte, Rückmeldungen, Prüfung.

## Konsequenzen

- **Personen und Fachkonten** sind nicht betroffen.
- **Nach dem Update auf Staging und später der Produktion:**
  1. In der Verwaltung unter „Rollen“ die „(bisher)“-Rollen ansehen.
  2. Ihren Mitgliedern die passenden neuen Rollen geben.
  3. Die alten Rollen löschen.

  Dein eigenes Konto ist Eigentümer und daher nicht betroffen.
- **Ein neues Recht** gehört künftig in `AREAS` und in die passende vordefinierte Rolle in `PREDEFINED_ROLES`. Eine Migration für die Rollen ist nicht mehr nötig.
- **Tests:**
  - Jede vordefinierte Rolle hat genau ihre Rechte.
  - Der Abgleich stellt veränderte Rollen wieder her.
  - Eigene Rollen bleiben unberührt.
  - Die Migration erhält die Rechte.
  - Geschützte Gruppen ändert nur ein Eigentümer.
  - Die neuen Rollen öffnen genau ihre Seiten.

## Regulatorik

- **Zweckbestimmung und MDR:** unverändert. Es geht um Rechte der Verwaltung, nicht um Gesundheitsfunktionen.
- **Empfänger:** keine neuen.
- **DSGVO:** Weniger Konten sehen Seitenbilder mit Gesundheitswerten, nur noch „Rückmeldungen“ und „Verwaltung“. Das stützt Art. 25 und 32 (Datenschutz durch Technikgestaltung, Zugriffskontrolle). An `dsfa.md` und am Verarbeitungsverzeichnis ändert sich nichts.
