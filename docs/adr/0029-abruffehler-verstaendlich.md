# ADR-0029: Abruffehler verständlich anzeigen

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Auf der Seite „Datenquellen“ stand je Datenart eine Spalte „Letzter Fehler“, zum Beispiel „die Quelle hat unerwartet geantwortet (11 Versuche)“. Ben verstand die Meldung nicht.

Der Anlass: Bei Garmin scheiterte seit dem 02.12.2026 jeder Abruf. Die Ursache war, dass Garmin beim Tausch des Schlüssels gegen ein Zugangstoken mit HTTP 404 antwortete, weil es den Schlüssel nicht mehr gab. kindly ordnete das als „unerwartete Antwort“ ein und versuchte es immer weiter.

Gefehlt haben drei Dinge:
- was genau passiert ist,
- seit wann,
- was kindly als Nächstes tut und was man selbst tun kann.

## Entscheidung

- **Fehlerart:** Jeder Quellenfehler hat eine Art (`kind`): Schlüssel, anderes Konto, Wartebitte der Quelle, vorübergehend, unbrauchbare Antwort, Fehler in kindly.
  - Je Art gibt es einen Hinweis, was kindly tut und was die Person tun kann (`sources/problems.py`).
- **Technisches Detail:** Zum Fehler kommt ein kurzes Detail wie „HTTP 404“, gespeichert in `sync_state.last_error_detail`.
  - Es enthält nie den Antworttext der Quelle, denn darin können Daten oder Kennungen stehen.
- **Gelöschter Garmin-Schlüssel:** HTTP 404 beim Token-Tausch heißt bei Garmin „Schlüssel existiert nicht“. Das gilt jetzt als Schlüsselproblem.
  - Die Verbindung steht dann auf „braucht Aufmerksamkeit“, und kindly hält den Abruf an, statt endlos weiterzuversuchen.
- **Anzeige:** Ein Hinweisblock erscheint nur, wenn der letzte Versuch fehlgeschlagen ist. Ein erfolgreicher Abruf löscht den Fehler.
  - Datenarten mit demselben Fehler stehen in einem Block, ein kaputter Schlüssel ergibt also eine Meldung statt einer pro Datenart.
  - Der Block nennt Grund und Detail, den letzten erfolgreichen Abruf, die Zahl der Versuche, den letzten und den nächsten Versuch sowie den Hinweis.
- **Tabelle:** Die Spalte „Letzter Fehler“ heißt jetzt „Letzter Abruf“ und zeigt „✓ in Ordnung“, „✕ fehlgeschlagen“ oder „angehalten“, mit Text und nicht nur mit Farbe.
- **Abrufabstand:** Die Seite nennt den tatsächlichen Abstand je Quelle aus der Verwaltung (ADR-0027) statt pauschal „etwa einmal pro Stunde“.

## Alternativen

- **Den Antworttext der Quelle anzeigen:** Er wäre am genauesten. Er kann aber Kennungen enthalten, bei Garmin etwa die ID des Schlüssels, ist englisch und für Laien ebenso unverständlich.
- **Benachrichtigung per E-Mail:** Nach ADR-0027 bewusst noch nicht.

## Begründung

Eine Fehlermeldung ist nur nützlich, wenn sie sagt, ob man etwas tun muss und was. Bei vorübergehenden Fehlern lautet die Antwort „nichts“. Das zu sagen, beruhigt und verhindert, dass jemand unnötig den Schlüssel neu anlegt.

## Konsequenzen

- Neue Quellen sollen ihren Fehlern ein Detail mitgeben (`SourceError(message, detail=...)`) und die passende Fehlerart verwenden.
- Ältere gespeicherte Fehler haben keine Art. Sie gelten als „unbrauchbare Antwort“, bis der nächste Versuch sie ersetzt.
