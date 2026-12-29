# ADR-0033: Nutzer- und Fachkonten, Einladung und Gastlink, wählbare Freigabepunkte

- Status: Angenommen
- Datum: 2026-12-03
- Geändert durch: [ADR-0043](0043-adressbuch-fachverzeichnis.md), [ADR-0153](0153-teilen-nur-mit-fachleuten-angehoerigenkonto.md)

## Kontext

Freigaben gingen bisher nur an eine E-Mail-Adresse mit bestehendem kindly-Konto und betrafen nur Bereiche wie Schlaf oder Training. Die empfangende Seite sah eine technische Liste von Datensätzen. Ben wünscht:
- eine **Einladung**, ein Konto anzulegen, mit dauerhaftem Zugang bis zum Widerruf;
- einen **Freigabelink** mit flexibler Laufzeit, für eine Art Gastzugang ohne Konto;
- **Voreinstellungen je Rolle** (Ärztin/Arzt, Therapie …), bei denen die Person jeden Punkt einzeln an- und abschalten kann;
- eine **eigene Ansicht für Funktionsträger**, quasi ein Betreuerkonto. Die Person legt die Beziehungsart fest;
- **Nutzerkonten und Fachkonten**: Fachleute registrieren sich selbst und geben dabei ihre Fachrolle an.

## Entscheidung

### Kontoarten

`User.account_type` ist entweder `person` (eigene Daten) oder `professional`. Dazu kommen Verwaltungskonten wie bisher (ADR-0012).

**Nachtrag 2026-12-09 (ADR-0142):** Verwaltungskonten sind die dritte Kontoart `admin`. Die Kontoart wird beim Anlegen gewählt und ändert sich nie; die Datenbank lehnt jede Änderung ab.

- **Fachkonten haben keine eigenen Gesundheitsdaten.** Sie erreichen nur „Begleitete Personen“ (`/care/`) und ihre Kontoeinstellungen; eine Middleware leitet alles andere um.
- **Fachleute registrieren sich selbst** unter `/accounts/signup/professional/`. Sie geben Name, Beruf (Ärztin/Arzt, Psychotherapie, Physiotherapie, Ernährungsberatung, Training, Pflege, anderer Gesundheitsberuf) und auf Wunsch Praxis oder Einrichtung an.
  - E-Mail-Bestätigung ist Pflicht.
  - Schalter `KINDLY_PROFESSIONAL_SIGNUP_OPEN`, voreingestellt an.
- **Persönliche Konten** entstehen weiter per Einladung (`KINDLY_SIGNUP_OPEN` aus).
- **Die Berufsangabe ist nicht geprüft.** kindly sagt das überall, wo sie erscheint („eigene Angabe, nicht geprüft“). Eine echte Prüfung, etwa über den eHBA oder Ärztekammern, wäre ein eigenes Vorhaben.

### Zwei Wege zu teilen

1. **Einladung zu einem Konto.** Die Person bekommt eine E-Mail ohne Gesundheitsdaten.
   - Ohne Konto wird eines angelegt, über den bewährten Einladungsweg aus ADR-0012. Bei einer fachlichen Beziehung ist es ein Fachkonto.
   - Mit Konto genügt ein Hinweis.
   - Die teilende Person sieht in beiden Fällen dasselbe; kindly verrät nicht, ob ein Konto existiert.
   - Laufzeit: 30 Tage, 3 Monate, 1 Jahr oder bis zum Beenden.
   - Höchstens 10 Einladungen am Tag, damit sich die Einladung nicht für Massenmails missbrauchen lässt.
2. **Link mit Zugangscode** für 1 Tag, 7 Tage, 30 Tage oder bis zu einem frei gewählten Datum (höchstens 90 Tage). Für einen Gast ohne Konto.
   - **Link:** Er enthält 256 Zufallsbits. Gespeichert wird nur der SHA-256-Wert, deshalb öffnet auch eine gestohlene Datensicherung keinen Link.
   - **Zugangscode:** 8 Zeichen ohne Verwechslungsgefahr, gespeichert wie ein Passwort. Er wird getrennt weitergegeben, etwa am Telefon. Eine weitergeleitete E-Mail allein öffnet also nichts.
   - **Anzeige:** Link und Code erscheinen genau einmal.
   - **Sperre:** Nach 10 falschen Codes ist der Link gesperrt.
   - **Sitzung:** Der Gastzugang gilt in dieser Browsersitzung bis zum Ablauf.

### Beziehungsart und Punkte

- **Beziehungsarten:** Ärztin/Arzt, Therapie, Ernährungsberatung, Training, Pflege/Betreuung (fachlich) sowie Partner/in, Familie, Freund/in (privat).
- **Vorschläge:** Jede Beziehungsart schlägt Bereiche und **Punkte** vor. Die Punkte sind:
  - aktuelle Werte,
  - Verläufe,
  - Normalbereiche,
  - Tagestabelle der letzten zwei Wochen,
  - Quellen und Geräte,
  - Download als CSV.
- **Alles abwählbar:** Jeder Bereich und jeder Punkt lässt sich beim Anlegen und später („Ändern“) an- und abschalten.

### Ansicht für die Gegenseite

`/care/` zeigt die Menschen, die mit einem teilen, als Karten; für Fachkonten ist das die Startseite. Die Personenansicht zeigt nur die gewählten Punkte und ist für Konto und Gast gleich:
- Normalbereiche als Sätze,
- aktuelle Werte als Tabelle,
- Verläufe als kleine Linien ohne JavaScript,
- Tagestabelle und Download für die Arbeit.

### Datenbank

Row-Level Security bleibt die Instanz, die entscheidet (Migration `sharing/0005`):
- **Gäste:** Ein Gast hat kein Pseudonym. Lesen dürfen Gäste nur, wenn die Anfrage den Hash des Links und die Freigabe-ID trägt und der Link aktiv ist (nicht beendet, nicht abgelaufen, nicht gesperrt). Gelesen werden nur die Bereiche des Links.
- **Trigger `share_guard`:** Wer nicht die teilende Person ist, darf an einer Freigabe nur ändern, was ihm zusteht. Die empfangende Person darf sie beenden, ein Gast falsche Versuche zählen, eine Anmeldung die Freigabe übernehmen. Bereiche, Punkte und Laufzeit ändert nur die teilende Person. Die Spaltenrechte allein könnten die beiden Seiten nicht unterscheiden; ein Test zeigt, dass sonst die empfangende Person ihre Freigabe hätte erweitern können.

## Alternativen

- **Gastlink ohne Code:** einfacher, aber jede weitergeleitete oder mitgelesene E-Mail würde Gesundheitsdaten öffnen.
- **Gastzugang als echtes Wegwerfkonto:** mehr Aufwand für die Gäste und mehr verwaiste Konten. Die Sitzung mit Code leistet dasselbe.
- **Fachkonto als Kennzeichen am persönlichen Konto:** würde eigene Daten und berufliche Einsicht vermischen. Getrennte Konten sind klarer, und wer beides ist, hat zwei Konten wie bei der Verwaltung (ADR-0012).
- **Berufsprüfung jetzt:** Es gibt keine einfache, frei zugängliche Prüfung; ehrlich als „nicht geprüft“ zu kennzeichnen ist besser als eine Scheinprüfung.

## Konsequenzen

- **Rechtliches vor weiteren Nutzern:** Die Datenschutzerklärung muss Fachkonten, Einladungsmails und Gastlinks beschreiben. Fachleute verarbeiten dann Gesundheitsdaten ihrer Patientinnen und Patienten, mit eigener Verantwortung (Schweigepflicht, Dokumentation).
- **Gastzugriffe** erscheinen bei der teilenden Person als „zuletzt angesehen“.
- **Offen:** eine echte Berufsprüfung; Benachrichtigung von Fachleuten bei neuen Daten (bewusst nicht, siehe ADR-0027).
