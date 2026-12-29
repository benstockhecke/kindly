# ADR-0015: Gemeinsames Datenmodell – Umsetzung (Baustein 2, Kern)

- Status: Angenommen (2026-12-01; Ben: „Mache alles wie von dir vorgeschlagen“, Laborwerte vorerst manuell; Ausgestaltung von Claude entschieden, an Ben delegiert)
- Datum: 2026-12-01
- Baut auf: [ADR-0007](0007-gemeinsames-datenmodell.md) (Rohdaten bleiben unverändert, gemeinsames Modell daneben)

## Kontext

Bisher kam eine Quelle nach der anderen dazu (Hevy, Garmin, ResMed). Jede liefert ihre eigene Sprache: Hevy „weight_kg“, Garmin „restingValue“, ResMed „AHI“. Ben fragte, ob das noch modular ist, auch mit neuen Daten (Laborwerte, Tellmegen, fddb), und wie man die Silos sinnvoll zusammenbringt, ohne unflexibel zu werden.

## Entscheidung

### 1. Vier Schichten

| Schicht | Was | Wo |
|---|---|---|
| 1. Rohdaten | unverändert, je Quelle (wie bisher) | `raw_record`, `raw_file` |
| 2. Mapper | übersetzen *eine* Datenart *einer* Quelle, versioniert | `health/mappers.py` |
| 3. Gemeinsames Modell | eine Sprache, ein Eintrag je Quelle und Messung | `observation`, `episode` |
| 4. Verknüpfung und Sichten | Dubletten erkennen, Vorrang, Tageswerte | `episode_link`, Seiten |

Eine neue Quelle braucht einen Adapter (Schicht 1) und Mapper (Schicht 2). Schicht 3 und 4 bleiben unverändert.

### 2. Katalog statt Schema

Was ein Wert *bedeutet*, steht als Datensatz im Katalog (`concept`), nicht als Spalte: Code, Einheit, plausibler Bereich, Bereiche für Freigaben, Nachkommastellen. Eine neue Messgröße ist ein neuer Katalogeintrag, keine Migration.

- **Codes:** LOINC, wo ein Code die Bedeutung genau trifft. Alle verwendeten Codes wurden am HL7-Terminologieserver (tx.fhir.org) geprüft: Sie existieren, sind aktiv, und die Einheit passt (26 Codes am 2026-12-01, 13 weitere Laborwerte am 2026-12-02). Sonst gilt ein eigener Code `kindly:…`, zum Beispiel für Garmins HRV: Das ist ein Nacht-Mittel des RMSSD, LOINC kennt nur SDNN. SNOMED CT folgt später, falls nötig (Lizenzfrage).
- **Einheiten:** UCUM. Je Messgröße gibt es eine kanonische Einheit. Weitere Einheiten werden bei der Eingabe mit Umrechnung angenommen (z. B. Glukose mmol/L → mg/dL). Eingetragen sind nur Umrechnungen mit eindeutigem, verbreitet veröffentlichtem Faktor. Der Originalwert und die Originaleinheit bleiben erhalten. Gespeichert wird immer der UCUM-Code; angezeigt wird eine lesbare Form (`health/units.py`, z. B. „µg/dL“ statt „ug/dL“, „{ratio}“ ohne Einheit).
- **Mitgelieferte Einträge** (`managed`) stehen in `health/catalog.py` und werden bei jedem `migrate` aktualisiert. In der Verwaltung lassen sie sich nicht ändern. Eigene Einträge legt die Verwaltung an (Rechte `health.view_concept` / `health.change_concept`).

### 3. Gemeinsames Modell

- **Observation (Messwert):** ein Wert einer Messgröße zu einem Zeitpunkt oder über einen Zeitraum. Dazu kommen der Tag, für den er zählt, die IANA-Zeitzone, die Herkunft und der Verweis auf den Rohdatensatz.
- **Episode:** etwas mit Anfang und Ende, das Messwerte enthält, z. B. ein Training oder eine Nacht.
- **Herkunft (provenance)** und damit die Vorrang-Reihenfolge: Labor > Medizingerät > Wearable > App > Schätzung > eigene Angabe.
- **Zeitreihen** (Herzfrequenz im Minutentakt, ResMed-Kurven) kommen bewusst *nicht* in `observation`. Sie bleiben in den Rohdaten bzw. Dateien und bekommen später eine eigene Speicherform, wenn eine Ansicht sie braucht.
- Keine Freitexte (Titel, Notizen), keine Namen, keine Profilbilder und keine GPS-Positionen im Modell.

### 4. Mapper: versioniert und neu berechenbar

- Ein Mapper ist eine reine Funktion `payload → Messwerte/Episoden` mit einer Versionsnummer.
- Am Rohdatensatz stehen `mapped_version` und `mapped_sha256`. Übersetzt wird nur, was neu ist, sich geändert hat oder dessen Mapper eine neue Version hat. Ein an der Quelle gelöschter Datensatz verliert seine Werte; wird er wiederhergestellt, kommen sie zurück.
- Werte außerhalb des plausiblen Bereichs und unbekannte Einheiten werden **nicht** übernommen, sondern als Warnung gezählt (`import_run.mapping_warnings`, Log ohne Werte). Ein stiller Bedeutungswechsel an der Quelle (lb statt kg) fällt so auf.
- Ein fehlerhafter Mapper bricht keinen Import ab. Die Rohdaten sind gespeichert, der Fehler wird gezählt.
- **Wann übersetzt wird:**
  - der Worker direkt nach jedem Lauf und jedem Upload, für diese Verbindung;
  - `migrate` bei jedem Start und `housekeeping` täglich, für alle Personen (`manage.py remap`, `--all` für alles).

### 5. Wer schreibt was (Datenbank erzwingt es)

- **Worker:** schreibt das Modell für importierte Daten.
- **Webprozess:** schreibt Rohdaten und Modell **nur für eigene Eingaben** (Quelle `kindly`). Das erzwingen restriktive Policies (`AS RESTRICTIVE`), die keine andere Policy aufweiten kann.
  - Der Webprozess ändert nie den Inhalt von Rohdaten: Er hat kein UPDATE-Recht darauf, nur auf die beiden Buchhaltungsspalten der Übersetzung.
  - Eine geänderte Laboreingabe ist deshalb ein neuer Datensatz, der den alten ersetzt.
- **Owner-Rolle** (migrate, housekeeping): darf die Pseudonyme auflisten, um für alle neu zu berechnen. Mehr darf sie über die Pseudonyme nicht wissen. Alternativen waren ein Leserecht des Workers auf alle Verbindungen oder eine eigene Warteschlange. Beides wäre breiter oder aufwendiger gewesen.
- Isolation und Freigaben wie bei den Rohdaten: eigene Zeilen über `subject_isolation`. Lesen über eine Freigabe geht nur im Ansichtskontext und nur, wenn sich die Bereiche der Freigabe mit den Bereichen des Katalogeintrags überschneiden.

### 6. Eigene Eingaben: Laborwerte

- Eingaben sind Rohdaten der Quelle „kindly“ (`ManualSource`, Datenart `lab_result`). Sie gehen damit durch denselben Weg wie importierte Daten: Rohdaten → Mapper → Modell. Dazu gehören Export, Löschung und Freigabe.
- Die Quelle ist registriert, damit Bereiche und Beschriftungen funktionieren. Auf der Seite „Datenquellen“ erscheint sie nicht (`listed = False`).
- Neuer Freigabe-Bereich „Laborwerte“ (`lab`), in der Vorlage „Arzt“ enthalten.

### 7. Verknüpfung v1 (Schicht 4; abgelöst durch [ADR-0016](0016-verknuepfung-waehlbare-verfahren.md): wählbare Verfahren, Gruppen werden beim Anzeigen berechnet)

- **Trainings:** Zwei Trainings aus verschiedenen Quellen, die sich zu mindestens 50 % der kürzeren Dauer überschneiden, gelten als dasselbe Training (Hevy und die Uhr). Sie werden zusammen gezeigt, jede Quelle mit ihren Werten, und nichts wird verschmolzen.
- Die Person kann eine Verknüpfung lösen („Nicht dasselbe Training“). Das bleibt auch nach einer Neuberechnung so, weil Verknüpfungen auf die Rohdatensätze zeigen und nicht auf die neu erzeugten Episoden.
- **Vorrang bei Tageswerten:** Haben mehrere Quellen einen Wert für denselben Tag, wird der aus der verlässlichsten Herkunft gezeigt, die anderen stehen daneben.

## Alternativen

- **Ein breites Schema mit Spalten je Messgröße** (`steps`, `resting_hr`, …): Jede neue Größe bräuchte eine Migration, und die Bedeutung stünde im Code statt in den Daten.
- **FHIR vollständig übernehmen** (Observation-Ressourcen als JSON): mächtig, aber für Ben ohne Vorkenntnisse sehr viel Begriffswelt. Die Begriffe (Observation, LOINC, UCUM) sind übernommen. Ein späterer FHIR-Export bleibt möglich.
- **Zusammenführen beim Import** (Dubletten sofort verschmelzen): Das wäre nicht rückgängig zu machen und widerspräche ADR-0007. Darum gibt es die Verknüpfung als eigene Schicht.
- **Werte direkt beim Import übersetzen, ohne Versionen:** Ein Fehler im Mapper ließe sich dann nicht für alte Daten beheben.

## Begründung

Bedeutung im Katalog, Übersetzung in kleinen versionierten Mappern und die Verknüpfung getrennt davon: So bleibt jede Schicht einzeln austauschbar. Neue Quellen und Messgrößen kommen ohne Umbau dazu. Ein Fehler lässt sich aus den Rohdaten jederzeit neu berechnen.

## Konsequenzen

- Jede neue Quelle braucht neben dem Adapter Mapper und gegebenenfalls Katalogeinträge.
- Ändert sich, was ein Mapper erzeugt, **muss seine Version steigen**. Sonst bleiben alte Ergebnisse stehen.
- Die Oberfläche zeigt vorerst Tabellen. Diagramme brauchen eine neue Abhängigkeit, das entscheidet Ben.
- **Offen:**
  - Zeitreihen;
  - ~~Verknüpfung für Schlaf (Garmin-Nacht und ResMed-Therapie)~~: erledigt mit ADR-0016;
  - Ernährung (fddb);
  - Genetik (Tellmegen), die nicht in `observation` passt, sondern ein eigenes Modell braucht;
  - SNOMED CT.

## Nachtrag 2026-12-02: Auswertungen sind neu berechenbare Ableitungen

Ben fragte, ob sich die Algorithmen für Analysen später noch anpassen lassen. Damit das so bleibt, gilt für alle künftigen Auswertungen (Trends, Zusammenhänge, eigene Scores, Verknüpfungsregeln):

- **Nur abgeleitet:** Eine Auswertung liest das gemeinsame Modell (oder die Rohdaten) und schreibt nie zurück. Von Hand gepflegte Ergebnisse gibt es nicht.
- **Versioniert:** Jeder Algorithmus hat eine Versionsnummer wie ein Mapper. Ergebnisse tragen die Version, mit der sie berechnet wurden. Ändert sich, was er liefert, steigt die Version, und die Ergebnisse werden neu berechnet.
- **Jederzeit neu berechenbar:** Gespeicherte Ergebnisse sind nur ein Zwischenspeicher. Sie lassen sich löschen und aus den Daten wiederherstellen.
- **Entscheidungen der Person bleiben:** Was die Person selbst festlegt (z. B. „Nicht dasselbe Training“), hängt an den Rohdatensätzen und nicht an berechneten Ergebnissen. Es übersteht jede Neuberechnung.

**Grenzen (bewusst):**
- Was nie als Rohdaten gespeichert wurde, kann keine neue Version nachholen. Deshalb speichern Adapter die Rohdaten vollständig.
- Ältere Ergebnisse werden nicht aufbewahrt. Soll später nachvollziehbar sein, was jemand zu einem Zeitpunkt gesehen hat (z. B. über eine Freigabe), braucht das eine eigene Entscheidung (Ergebnisse mit Stand speichern).
