# ADR-0171: Anleitungen beim Verbinden, eigene Apps bei Microsoft und Google

- Status: Angenommen (Anleitungen, Garmin); eigene Apps in Arbeit
- Datum: 2026-12-12
- Anlass: Ben am 2026-12-12: „Ich will als Nutzer die Graph API mit eigenem Microsoft-Konto einrichten können, ohne ‚Magie‘ auf dem Server machen zu müssen.“ Auf die Rückfragen: „1. B, 2. Ja, 3. Ja, mit Bildern (oder Ausschnitten). Für Garmin kannst du direkt auch eine kurze Anleitung fertigmachen.“

## Entscheidung

1. **Anleitungen auf der Verbinden-Seite.**
   - Jede Quelle kann Schritte mitbringen (`Adapter.connect_steps`: Text, Bild, Link).
   - Die Bilder sind **echte Screenshots** der jeweiligen Oberfläche (Ben: „Die Garmin-Screenshots wirken simuliert, ich will aber die richtigen Bilder“). Namen, E-Mail und Schlüssel sind herausgeschnitten. Bis sie da sind, steht die Anleitung als Text.
   - Gezeichnete Ausschnitte haben wir verworfen: Sie wirken unecht.
   - Vor einer Vermarktung: Rechte an den Screenshots fremder Oberflächen klären, wie bei den Logos (ADR-0038).
2. **Garmin:** vier Schritte zum Personal API Token (Seite öffnen, Bedingungen und Laufzeit, Schlüssel kopieren, einfügen und erneuern), zunächst ohne Bilder. Fakten: `docs/quellen/garmin.md`, Abschnitt 1 A.
3. **Eigene App bei Microsoft (Weg B, Gerätecode):**
   - Die Person registriert eine App mit „Öffentliche Clientflows zulassen“ und trägt nur die Client-ID ein.
   - kindly zeigt einen Code für microsoft.com/devicelogin. Der Worker holt die Tokens, ohne Secret und ohne Umleitungsadresse.
   - Hürde: Seit 2024 braucht ein privates Microsoft-Konto für eine App-Registrierung ein eigenes Verzeichnis (kostenloses Azure-Konto).
4. **Eigene App bei Google:**
   - Google erlaubt den Gerätecode-Weg nicht für Kalenderrechte. Deshalb legt die Person einen eigenen OAuth-Client „Webanwendung“ im **persönlichen Modus** an und trägt Client-ID und Secret ein.
   - Im persönlichen Modus gilt die App nur für das eigene Konto. Es gibt keine Prüfung, keine Warnseite und keinen Token-Ablauf nach 7 Tagen.
   - Die Umleitungsadresse zeigt auf die jeweilige kindly-Umgebung (HTTPS, echter Domainname).
   - Das Secret wird verschlüsselt gespeichert, nur der Worker liest es.

## Alternativen

- **Nur eine zentrale App je Umgebung** (bisher): Das braucht Einrichtung auf dem Server, die Ben vermeiden will. Sie bleibt als zusätzlicher Weg, wo es sie gibt.
- **Eigene App mit Secret auch bei Microsoft:** Das Secret läuft nach höchstens 24 Monaten ab, und es braucht je Umgebung eine Umleitungsadresse. Verworfen zugunsten des Gerätecodes.

## Regulatorik

- Zweckbestimmung unverändert, kein Medizinprodukt (grün).
