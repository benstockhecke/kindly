# ADR-0001: Entwicklungsumgebung

- Status: Angenommen
- Datum: 2026-11-30

> **Fassung für die Veröffentlichung.** Das Original beschreibt den Aufbau einer einzelnen Installation (Rechner, Netz, Anbieter). Hier steht, was davon für das Projekt gilt.

## Kontext

Der größte Teil des Codes entsteht mit einem KI-Assistenten, der in der Entwicklungsumgebung Befehle ausführen kann. Alles, was er liest, geht an seinen Anbieter. Die Umgebung muss deshalb klein und abgeschottet sein.

## Entscheidung

- Entwickelt wird in einer eigenen virtuellen Maschine, getrennt von allem anderen. Alle Dienste laufen per Docker Compose.
- Das Benutzerkonto hat keine Administratorrechte. Docker läuft ohne Root-Rechte.
- Das Netz lässt nur das Nötige nach außen.
- **Nie echte Gesundheitsdaten** in der Entwicklungsumgebung. Für die echte Nutzung gibt es ein eigenes System.

## Alternativen

- **Eine Maschine pro Dienst:** zu viel Aufwand.
- **Container statt einer virtuellen Maschine:** teilen den Kernel mit dem Wirt, schwächere Trennung.
- **Docker mit Root-Rechten:** weniger Reibung, aber wer Docker benutzen darf, ist dann praktisch Administrator.

## Konsequenzen

- Die Entwicklung bildet eine Produktion nicht exakt nach.
- Ports, die Docker veröffentlicht, umgehen eine Firewall auf derselben Maschine. Die Datenbank bekommt deshalb keinen veröffentlichten Port.
