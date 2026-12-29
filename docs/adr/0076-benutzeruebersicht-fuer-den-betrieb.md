# ADR-0076: Benutzerübersicht für den Betrieb

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben: „Ich will in der Verwaltung eine Übersicht über die Benutzer und für den Betrieb und die Verwaltung notwendigen Daten der Benutzer haben. Weiterhin über Einladelinks in der Betaphase sowie über Einladelinks erstellte Nutzer.“

Die Liste „Nutzer“ zeigte bisher nur Adresse, Typ, Status, zweiten Faktor und letzte Anmeldung. Wie ein Konto entstanden war, sah man nirgends.

## Entscheidung

### „Nutzer“

- **Kennzahlen:** alle Konten, persönliche Konten, Konten von Fachpersonen, in den letzten 7 Tagen angemeldet, eingeladen ohne Passwort, E-Mail nicht bestätigt, über einen Einladungslink gekommen. Jede Kennzahl ist ein Filter.
- **Filter:** Suche nach Adresse oder Name, Art, Status, „Gekommen über“ (persönliche Einladung oder ein bestimmter Link), Sortierung (Adresse, neueste, letzte Anmeldung).
- **Spalten:**
  - Adresse und Name;
  - Art, bei Fachpersonen mit „zu prüfen“;
  - Status: aktiv, E-Mail nicht bestätigt, eingeladen ohne Passwort, gesperrt, wird gelöscht;
  - zweiter Faktor;
  - gekommen über: Link mit Namen, oder persönlich mit dem einladenden Verwaltungskonto aus der Änderungshistorie;
  - seit, letzte Anmeldung;
  - Zahl der Rückmeldungen, verlinkt.
- **Kontoseite:** Zusätzlich Name, Beruf und Prüfstand bei Fachpersonen, wie das Konto entstand, Ansicht (einfach oder ausführlich) und die Rückmeldungen.

### Einladungslinks

- **Detailseite je Link:** Daten des Links, Kopierfeld solange aktiv, und die Liste der Konten, die damit entstanden sind, mit Zeitpunkt, Status, zweitem Faktor und letzter Anmeldung.
- **Übersicht:** Name und „verwendet“ führen dorthin.
- **Rechte:** Die Kontolisten brauchen `accounts.view_user`, das Kopieren `accounts.invite_user`.

### Was bewusst nicht angezeigt wird

Bausteine und Pakete, Datenquellen, Anzahl von Einträgen oder Werten: Daraus ließe sich auf Krankheiten schließen (etwa „Wechseljahre“ oder „Schmerz“). Die Verwaltung sieht weiterhin keine Gesundheitsdaten (ADR-0008, ADR-0012). Die einzige Ausnahme bleibt das Seitenabbild einer Rückmeldung mit Einwilligung (ADR-0074).

## Alternativen

- **CSV-Export der Liste:** Für die Beta nicht nötig. Er würde personenbezogene Daten aus kindly heraustragen. Später möglich.
- **Letzte Aktivität statt letzter Anmeldung:** Das bräuchte eine Spur jedes Seitenaufrufs. Die letzte Anmeldung genügt für den Betrieb.

## Konsequenzen

- **Grenze:** Gezeigt werden höchstens 500 Konten, darüber helfen die Filter.
- **Herkunft „persönlich“** kommt aus der Änderungshistorie. Sie wird nach `KINDLY_ADMIN_HISTORY_DAYS` (730 Tage) gelöscht, danach steht dort „–“.
