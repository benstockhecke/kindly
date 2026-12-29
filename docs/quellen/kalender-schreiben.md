# Kalender schreiben: Apps bei Google und Microsoft einrichten (ADR-0140)

Damit Personen kindly erlauben können, in ihren Google- oder Outlook-Kalender zu schreiben, braucht kindly je eine eigene App bei Google und bei Microsoft. Die Client-IDs sind nicht geheim. Die Secrets bekommt nur der Worker. Ohne Client-ID ist das jeweilige Modul aus.

Rückleitungsadressen (Redirect-URIs):

| Google | Microsoft |
|---|---|
| `https://<deine Domain>/sources/gcal_write/connected/` | `https://<deine Domain>/sources/outlook_write/connected/` |

Eine eigene Domain ist nötig: Google erlaubt hier keine IP-Adressen.

## Google (Google Cloud Console)

1. Auf console.cloud.google.com ein Projekt anlegen, z. B. „kindly“.
2. **APIs & Dienste → Bibliothek:** die „Google Calendar API“ aktivieren.
3. **Google Auth Platform**, früher „OAuth-Zustimmungsbildschirm“:
   - **Branding:** App-Name „kindly“, Support-E-Mail, Startseite `https://<deine Domain>/`, Links zu Datenschutz und Impressum.
   - **Zielgruppe:** „Extern“, Status „Test“. Unter **Testnutzer** die Google-Konten der Personen eintragen, höchstens 100.
   - **Datenzugriff:** nur diese Rechte hinzufügen:
     - `openid`
     - `https://www.googleapis.com/auth/calendar.app.created` („Sekundäre Kalender erstellen und deren Termine verwalten“)
4. **Clients → Client erstellen:**
   - Typ „Webanwendung“.
   - Unter „Autorisierte Weiterleitungs-URIs“ die Adresse aus der Tabelle eintragen.
   - Client-ID und Client-Secret kopieren.
5. Client-ID und Client-Secret in kindly eintragen: Verwaltung → Zugänge zu Diensten. Das Secret wird sofort verschlüsselt.

Im Testmodus läuft die Anmeldung bei Google nach 7 Tagen ab. kindly zeigt dann „bitte neu verbinden“. Für den Dauerbetrieb muss die App bei Google geprüft werden („Veröffentlichen“ und Prüfung der sensiblen Rechte). Das gehört vor eine Vermarktung.

## Microsoft (Entra)

1. Auf entra.microsoft.com unter **App-Registrierungen → Neue Registrierung**:
   - Name „kindly“.
   - Unterstützte Kontotypen: „Konten in einem beliebigen Organisationsverzeichnis und persönliche Microsoft-Konten“. Das passt zu `KINDLY_MICROSOFT_TENANT=common`.
   - Umleitungs-URI: Plattform „Web“, die Adresse aus der Tabelle.
   - Ein privates Microsoft-Konto braucht dafür ein Verzeichnis (Tenant). Das legt Azure beim ersten Anmelden kostenlos an („Standardverzeichnis“).
2. **Zertifikate & Geheimnisse → Neuer geheimer Clientschlüssel:**
   - Gültigkeit höchstens 24 Monate. Am besten gleich einen Termin zum Erneuern eintragen.
   - Den **Wert** kopieren, nicht die ID.
3. **API-Berechtigungen → Berechtigung hinzufügen → Microsoft Graph → Delegierte Berechtigungen:**
   - `Calendars.ReadWrite`, `offline_access`, `openid`;
   - `User.Read` darf bleiben, wird aber nicht genutzt.
4. Die **Anwendungs-ID (Client-ID)** von der Übersicht in kindly eintragen: Verwaltung → Zugänge zu Diensten.
5. Dort auch den Clientschlüssel eintragen.

Bis Microsoft die App verifiziert, sehen Personen beim Anmelden „nicht verifizierter Herausgeber“.

## Prüfen

1. In kindly unter „Datenquellen“ auf „Google Kalender (schreiben)“ bzw. „Outlook Kalender (schreiben)“ gehen und verbinden.
2. Nach der Rückkehr steht die Verbindung kurz auf „wird geprüft“, dann auf „aktiv“.
3. Einen Eintrag mit Uhrzeit im Kalender anlegen. Nach spätestens einer Minute steht er im Kalender „kindly“ dort.
