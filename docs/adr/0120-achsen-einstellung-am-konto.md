# ADR-0120: Achsen der Diagramme einstellbar, am Konto gespeichert

- Status: Angenommen
- Datum: 2026-12-08

## Kontext

Ben möchte die Skalen und Einteilungen der Diagramme „on the fly“ anpassen. v0.9.7 brachte über jedem Diagramm mit einer Werteachse ein zugeklapptes Feld „Achse“ mit Von, Bis und der Zahl der Gitterlinien. Gespeichert wurde das zunächst nur im Browser (localStorage). Viele nutzen mehrere Geräte, und der Browser-Speicher geht beim Löschen der Websitedaten unbemerkt verloren.

## Entscheidung

- Die Einstellung gehört zur Person und wird **am Konto** gespeichert: eine Zeile je Person in der Tabelle `health_chart_axes` mit einem JSON-Feld `{Wertcode[|Umrechnung]: {low, high, div}}`. Das folgt dem Muster der Monatsansicht (ADR-0028).
- Die Einstellung gilt **je Wert** in allen Diagrammen: Verlauf, Trends, Erkunden, X gegen Y, Boxplot und die Wertseite. Ein umgerechneter Wert (Logarithmus, z-Wert) hat eine eigene Skala und deshalb eine eigene Einstellung.
- Die Seite bringt die Einstellungen mit (`#axis-setup`, nur auf Seiten mit Diagrammen). Änderungen gehen kurz nach dem Tippen an `POST /values/axes/`. Beim Verlassen der Seite wird noch Offenes mit `keepalive` gesendet.
- Der Server nimmt nur endliche Zahlen und die bekannten Stufen der Gitterlinien an, höchstens 500 Werte je Person. Eine leere Einstellung heißt wieder „automatisch“.
- Es gilt dieselbe Zeilensicherheit (Row-Level Security) wie für alle Gesundheitsdaten. Die Zeile wird mit der Person gelöscht und steht im Datenexport (`chart_axes`).
- Was ein Gerät in v0.9.7 schon gespeichert hatte, wird beim ersten Laden ins Konto übernommen und im Browser gelöscht.

## Alternativen

- **Nur im Browser (v0.9.7):** Das braucht keine Datenbank, aber die Einstellung gilt je Gerät und kann unbemerkt verloren gehen.
- **Eine Zeile je Wert:** Das wäre genauer zu fragen, bringt aber für ein paar Dutzend Einträge nichts.

## Konsequenzen

- Es gibt eine Migration und eine kleine Schnittstelle, aber keine neue Abhängigkeit.
- Getrennte Einstellungen je Gerät gibt es nicht mehr.
- Achsengrenzen sind keine Gesundheitsdaten, werden aber genauso geschützt wie diese.
