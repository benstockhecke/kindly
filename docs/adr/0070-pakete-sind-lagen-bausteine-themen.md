# ADR-0070: Pakete sind Lagen, Bausteine sind Themen oder Werkzeuge

- Status: Angenommen
- Datum: 2026-12-05

## Kontext

Auf der Paketseite fiel Ben einiges auf:
- Paket und Baustein hießen teils gleich, etwa der Baustein „Wechseljahre“ im Paket „Wechseljahre“.
- Ein Paket auszuschalten nahm auch Bausteine mit, die andere Pakete brauchten.
- Einzelne Bausteine ließen sich in der Paketkarte nicht schalten.
- Es waren mehrere Bereiche gleichzeitig offen.
- Unter „Mehr“ fehlten die Dokumente.

## Entscheidung

**Begriffe** (Ben):
- **Pakete** sind Lagen: eine Lebensphase, eine Erkrankung oder etwas Ähnliches.
- **Bausteine** sind ein Werkzeug oder ein einzelnes Thema, etwa „Blutdruck“. Dazu passt dann ein Paket „Bluthochdruck“.

**Umbenennungen:**
- Pakete: Blutdruck → **Bluthochdruck**, Besser schlafen → **Schlafstörungen**, Schlaf und CPAP → **Schlafapnoe**, Schmerz → **Chronische Schmerzen**.
- Bausteine: Wechseljahre → **Wechseljahresbeschwerden**, Besser schlafen → **Schlaftagebuch**, Vorsorge → **Vorsorge-Kalender**.
- Männergesundheit wird in **Prostata** (nachts, Blase) und **Sexualität** (Lust, Erektion) geteilt. Die „Energie“ fällt weg, sie steht schon im Tagebuch.
- „Gewicht und Ernährung“ wird in **Übergewicht**, **Untergewicht** und **Bewusst essen** geteilt.
- „Meine Themen“ und der geführte Einstieg folgen diesen Namen.

**Pakete merken:**
- kindly speichert die eingeschalteten Pakete (`User.packages`). Bestehende Konten bekommen alle Pakete, deren Bausteine vollständig an waren.
- Ein eingeschaltetes Paket hat alle seine Bausteine an, außer man schaltet einen gezielt ab. Erneutes Einschalten schaltet alle wieder an.
- Ausschalten nimmt nur die Bausteine, die in keinem anderen eingeschalteten Paket stecken.
- Jeder Baustein in einer Paketkarte lässt sich antippen. Beim Ausschalten gehen Bausteine mit, die ihn brauchen, zum Beispiel Kinderwunsch mit Zyklus.
- Themen ohne eigenen Baustein, etwa „Übergewicht“ oder „Schlafapnoe“, erscheinen unter „Meine Themen“, wenn ihr Paket eingeschaltet ist. Vorher galt: wenn alle Bausteine an waren.

**Bedienung:**
- Die Bereiche der Paketseite und der einzelnen Bausteine schließen sich gegenseitig (`<details name>`, dazu eine kleine Absicherung in `tabs.js`).
- Unter „Mehr“ steht „Dokumente“.

## Konsequenzen

Ein Test prüft, dass kein Paket so heißt wie einer seiner Bausteine.
