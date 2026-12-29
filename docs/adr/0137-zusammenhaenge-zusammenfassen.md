# ADR-0137: Werte im Gleichschritt und errechnete Werte als ein Befund, Aussagen in Alltagssprache

- Status: Angenommen
- Datum: 2026-12-09
- Anlass: Ben am 2026-12-09 zu Aussagen der Analyse:
  - „Strecke und Schritte dürften quasi linear zusammenhängen … Logisch lineare Zusammenhänge sollten kombiniert werden.“
  - „die Schlafbewertung abhängig von dem HRV in der Nacht“, „auch von der Schlafdauer“.
  - „Nicht am höchsten, sondern am spätesten. Prüfe einmal alle möglichen resultierenden Aussagen auf Umgangssprachlichkeit.“

## Entscheidung

1. **Werte im Gleichschritt.** Die tägliche Entdeckung (Rezept `discover`, Version 7) misst für jedes Wertepaar, wie eng es am selben Tag zusammenläuft (Korrelation der Abweichungen, `methods.TWIN_R` = 0,9, mindestens 90 gemeinsame Tage). Solche Werte heißen hier „Zwillinge“. Zwei Paare sind fest hinterlegt (`features.KNOWN_TWINS`), weil sie sicher zusammengehören und ältere Ergebnisse die Zwillinge noch nicht kennen: Schritte und Strecke, Standardgläser und Gramm Alkohol.
   - Befunde, die sich nur im Zwilling unterscheiden (gleicher anderer Wert, gleiche Verzögerung, gleiche Richtung), werden einer, z. B. „waren **Schritte und Strecke über den Tag** … öfter niedriger“.
   - Ein Befund zwischen zwei Zwillingen ist erwartbar und wird weggeklappt.
   - Zeitliche Muster (Wochentag, Jahreszeit, Schicht, Zyklus) mit gleicher Form werden ein Satz mit beiden Werten. Muster-Karten nennen den Zwilling: „Alkohol aus Getränken genauso“.
   - Unter „Über diese Analyse“ steht, welche Werte zusammen gezeigt werden.
2. **Errechnete Werte.** `features.COMPOSITES` hält fest, woraus Geräte einen Wert errechnen (Garmin- und Polar-Schlafbewertung, Polar-Erholung, Body Battery, HRV-Wochenmittel, Gesamtverbrauch, Schlafeffizienz, MRS-Summe). Steht ein Befund zum errechneten Wert neben einem zu einem seiner Bestandteile, mit gleichem anderem Wert und gleicher Verzögerung, so wird der errechnete Wert im Befund des Bestandteils genannt: „**Schlafbewertung** war dabei ebenfalls niedriger. Garmin errechnet die Schlafbewertung aus …“.
3. **Selbstverständlich:** Die CPAP-Nutzungsdauer und die Schlafdauer (samt Phasen) derselben Nacht. Die Maske ist nur auf, während man schläft.
4. **Alltagssprache.** Jeder Wert hat eigene Wörter: Uhrzeiten werden „später/am spätesten“, Dauern „länger/am längsten“, gezählte Ereignisse „häufiger/am häufigsten“, Mengen „mehr/am meisten“, alles andere „höher/am höchsten“.
   - Sätze zu Mustern und Trends stehen ohne Verb nach dem Namen („Schritte: am Dienstag am meisten“), damit Einzahl und Mehrzahl stimmen.
   - Befundsätze kennen Mehrzahl-Namen (`features.PLURAL`).
   - Bei Trends steht kein doppeltes Vorzeichen mehr („weniger: um 2,2 /h“ statt „niedriger: -2,2 /h“).
   - Schichten heißen „nach Frühschicht“ statt „nach Schichten ‚früh‘“.

## Was wir dafür aufgeben

- Hängen zwei Werte nur fast zusammen, kann ein echter Unterschied im kleineren Befund untergehen. Die Zahlen und das Bild zeigen das stärkste Paar.
- Die Liste der errechneten Werte ist von Hand gepflegt. Neue Geräte-Werte müssen dort ergänzt werden.
- Artikel („der Sonnenaufgang“) setzen die Sätze weiterhin nicht. Dafür bräuchte jeder Wert sein grammatisches Geschlecht.

## Nachtrag 2026-12-09: Werte, die nur die Jahreszeit sind

Die Analyse meldete „Wenn Sonnenaufgang später war als sonst, war Schritte 2 Tage später öfter niedriger: an etwa 100 von 100 solchen Tagen“. Ursache:
- Beide Werte werden auf ihre Standardabweichung gebracht, danach wird der langsame Verlauf herausgerechnet (Knickpunkte alle 75 Tage).
- Vom Sonnenaufgang bleibt dann fast nichts übrig. Die Stärke pro Standardabweichung dieses winzigen Rests kann weit über 1 liegen, und daraus wurden „100 von 100“.
- Nachgestellt mit synthetischen Daten (`test_a_value_that_is_only_the_season_is_not_paired`): Der Bereich reichte von −1,15 bis +0,44.

Entscheidung: Erklären Verlauf und Wochentag einen Wert zu mindestens 95 % (`methods.SEASON_ONLY`), wird er nicht gepaart (Grund `only_the_season`). Das betrifft Sonnenaufgang, Sonnenuntergang und Tageslänge. Wetter mit eigenem Auf und Ab wie Temperatur oder Sonnenschein bleibt. Die Rezepte `discover` (Version 8) und `association` (Version 4) rechnen neu.
