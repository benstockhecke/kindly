# ADR-0016: Verknüpfung mit wählbaren Verfahren (Schlaf und Training)

- Status: Angenommen (2026-12-02, Ben: „Passt alles.“)
- Datum: 2026-12-02
- Baut auf: [ADR-0015](0015-gemeinsames-modell-umsetzung.md) (Schicht 4 und Nachtrag „Auswertungen sind neu berechenbare Ableitungen“)

## Kontext

Bisher kannte kindly ein festes Verfahren: Trainings aus zwei Quellen werden verknüpft, wenn sie sich zu mindestens 50 % überschneiden. Als Nächstes sollen die Garmin-Nacht und die ResMed-Therapie zu einer Nacht zusammenkommen. Ben möchte den Nutzern dabei so viel Freiheit wie möglich lassen: Sie sollen verschiedene Verfahren nutzen können, sofern es welche gibt.

### Recherche (2026-12-02)

- **Es gibt kein fertiges Verfahren für CPAP-Gerät und Uhr.** Studien, die beides kombinieren, gleichen die Daten mit eigenen Skripten ab und nennen genau das als Schwachstelle ([Frontiers in Sleep 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12713821/)). Eine laufende Studie mit Garmin und CPAP will beide Quellen erst noch vergleichen ([NCT07377968](https://clinicaltrials.gov/study/NCT07377968)).
- **Zeitintervalle statt Tagessummen:** Aufsummierte CPAP-Werte unterscheiden nicht zwischen Nickerchen und einer zusammenhängenden Nacht ([PMC10258439](https://pmc.ncbi.nlm.nih.gov/articles/PMC10258439)).
- **Die Geräte messen Verschiedenes:** Das Konsens-Schlaftagebuch trennt „im Bett / Schlafversuch“ von „geschlafen“ ([Carney et al. 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3250369)). Die Maskenzeit entspricht eher dem ersten, Garmin eher dem zweiten. Eine Verknüpfung darf deshalb keine fast deckungsgleichen Zeiten verlangen. Eine spätere Auswertung kann daran anknüpfen: CPAP-Nutzung als Anteil der Schlafzeit ([JMIR 2022](https://www.jmir.org/2022/12/e39489)).
- **Schlaf-Fenster:** GGIR sucht zuerst ein Fenster, in dem Schlaf wahrscheinlich ist ([van Hees et al. 2018](https://www.nature.com/articles/s41598-018-31266-z)). IEEE 1752.1 unterscheidet den Hauptschlaf (`is_main_sleep`) von Nickerchen ([IEEE 1752.1-2021](https://standards.ieee.org/ieee/1752.1/6982/)).
- **Tagesgrenzen:** ResMed zählt einen Tag von 12 bis 12 Uhr, Garmin ordnet eine Nacht dem Aufwachtag zu. Bei ResMed ergeben die Masken-Intervalle (`MaskOn`/`MaskOff`, Minuten ab 12 Uhr) zusammen genau die Nutzungsdauer.
- **Mehrere Quellen:** Android (Health Connect) entscheidet über eine Rangfolge, die der Nutzer festlegt ([Google](https://support.google.com/android/answer/12990553?hl=en)). Apple gibt sich überschneidende Schlafdaten unverändert an die App weiter ([Apple Developer Forum](https://developer.apple.com/forums/thread/842919)).

## Entscheidung

### 1. Verfahren sind austauschbare Bausteine

- **Was ein Verfahren mitbringt:** einen Namen, eine Beschreibung, die Herkunft der Idee und eine Version (`health/linking.py`).
- **Was es tut:** Es bekommt die Episoden einer Art und liefert Gruppen („gehören zusammen“). Es ist eine reine Funktion und hat keinen Zugriff auf die Datenbank.
- **Episodenarten:**
  - Schlaf: Garmin-Nacht und ResMed-Masken-Intervall;
  - Training: Hevy und die Uhr.
- **Verfahren:**

| Verfahren | Schlaf | Training | Idee |
|---|---|---|---|
| **Nachtfenster** (C) | Voreinstellung | wählbar | Intervalle aller Quellen zusammenfassen, wenn sie sich überschneiden oder die Lücke höchstens *x* Minuten beträgt (Voreinstellung 60). Wie GGIRs Schlaf-Fenster |
| **Überschneidung** (B) | wählbar | Voreinstellung | Zwei Episoden aus verschiedenen Quellen gehören zusammen, wenn sie sich zu mindestens *x* % der kürzeren überschneiden (Voreinstellung 50). Das bisherige Trainingsverfahren |
| **Aufwachtag** (A) | wählbar | – | Alles, was zum selben Aufwachtag gehört. Einfach und nachvollziehbar, Nickerchen landen aber in der Nacht |
| **Keine** | wählbar | wählbar | Jede Aufzeichnung steht für sich |

- **Hauptschlaf und Nickerchen:** Die längste Schlaf-Gruppe eines Aufwachtags ist der Hauptschlaf, die übrigen sind Nickerchen (wie `is_main_sleep` in IEEE 1752.1). Ausnahme: Eine Gruppe, die sich zeitlich mit dem Hauptschlaf überschneidet (weil die Person sie herausgenommen hat), gehört zur selben Nacht und ist kein Nickerchen.

### 2. Der Nutzer wählt

- **Je Episodenart** wählt er ein Verfahren und stellt dessen Parameter in festen Grenzen ein (Tabelle `linking_choice`). Ohne eigene Wahl gilt die Voreinstellung.
- **Handentscheidungen gehen immer vor**, unabhängig vom Verfahren:
  - „Aus dieser Gruppe lösen“ und „Zusammenführen“ stehen in `episode_link`, mit den Entscheidungen `rejected` und `joined`.
  - Sie zeigen auf Rohdatensätze und überstehen deshalb jede Neuberechnung und jeden Verfahrenswechsel.
- **Reihenfolge:** Verfahren → Zusammenführungen → Trennungen. Eine Trennung gewinnt, weil sie die jüngere, ausdrücklichere Aussage über ein Paar ist. Wer zwei Gruppen zusammenführt, hebt damit frühere Trennungen zwischen deren Mitgliedern auf.

### 3. Berechnet beim Anzeigen, nicht gespeichert

- **Gruppen werden bei jedem Aufruf neu berechnet.** Das sind ein paar hundert Intervalle, sortiert und zusammengefasst.
- **Folgen:**
  - Es gibt keinen Zwischenspeicher, der veralten kann.
  - Ein Verfahrenswechsel und eine neue Version wirken sofort.
  - Der Worker schreibt keine Verknüpfungen mehr. Die bisherigen automatischen Einträge in `episode_link` sind gelöscht (Migration).
- **Die Version** wird angezeigt. Sobald Ergebnisse gespeichert werden (spätere Auswertungen), kommt sie mit in den Speicher (Nachtrag zu ADR-0015).

### 4. Freigaben

- **Wer eine Freigabe hat, sieht die Wahl und die Handentscheidungen des Besitzers.** Lesen geht nur im Ansichtskontext, und nur, wenn die Freigabe den Bereich der Episodenart enthält („sleep“ bzw. „training“).
- Die Schlüssel der Episodenarten sind deshalb dieselben wie die Freigabe-Bereiche.
- Eine Freigabe-Seite mit Nächten gibt es noch nicht. Die Datenbank-Regel steht trotzdem schon und ist getestet.

### 5. ResMed liefert Intervalle

- **Der ResMed-Mapper (Version 2)** erzeugt aus `MaskOn`/`MaskOff` je Intervall eine Episode „CPAP-Nutzung (Maske auf)“.
- **Ihr Tag ist der Aufwachtag:** Therapietag + 1, wie bei Garmin.
- **Die Tageswerte** (AHI, Leck, Druck) bleiben Messwerte des Therapietags. Die Seite „Nächte“ zeigt sie bei den zugehörigen Intervallen.

## Alternativen

- **Ein festes Verfahren für alle:** einfacher, aber gegen Bens Ziel. Außerdem gibt es fachlich kein anerkanntes Verfahren, das sich aufdrängt.
- **Ergebnisse speichern** (wie bisher die automatischen Trainingslinks): Dann bräuchte jeder Verfahrens- oder Parameterwechsel eine Neuberechnung im Hintergrund. Bei der Datenmenge eines Menschen lohnt sich das nicht.
- **Ganze ResMed-Therapietage statt Intervallen:** Ein Nickerchen am Nachmittag würde den Tag dann über den halben Tag strecken. Das widerspricht der Empfehlung, mit Zeitstempeln zu arbeiten.
- **Trennen als Paar-Entscheidung, die wieder über Dritte verbunden werden kann:** Das wäre widersprüchlich („A und B sind getrennt“, stehen aber in derselben Gruppe). Darum teilt kindly eine Gruppe so auf, dass kein getrenntes Paar zusammenbleibt.

## Konsequenzen

- **Unterschiedliche Verfahren:** Wählen zwei Nutzer unterschiedliche Verfahren, sind ihre Auswertungen nicht direkt vergleichbar. Für eine Datenspende (ADR-0009) muss später ein festes Verfahren vorgeschrieben werden.
- **Neue Verfahren** sind eine Funktion plus Registereintrag. Ändert sich, was ein Verfahren liefert, steigt seine Version.
- **Offen:**
  - eine Vorrang-Reihenfolge der Quellen, die der Nutzer festlegt (eigener Schritt);
  - Nächte in Freigaben anzeigen;
  - Auswertungen wie „CPAP-Nutzung als Anteil des Schlafs“.
