# 4. Verwaltung

Das Verwaltungskonto verwaltet. Es hat keine Gesundheitsdaten und sieht die der anderen nicht: Sie liegen
unter Pseudonymen in einer eigenen Datenbank ([Sicherheit und Datenschutz](06-sicherheit-und-datenschutz.md)).
Ein Verwaltungskonto braucht immer einen zweiten Faktor.

Das erste Verwaltungskonto entsteht bei der Installation aus einem Link
([Installationsanleitung](../install/de.md#1-dein-verwaltungskonto)). Eine Einführung zeigt die wichtigsten
Stellen; sie steht im Menü am Namen unter „Einführung zeigen“.

## Übersicht

Die Startseite der Verwaltung: was jetzt Aufmerksamkeit braucht (zum Beispiel eine ausgebliebene Sicherung),
Zahlen zu Einladungen und Konten und der Zustand des Systems auf einen Blick.

## Konten

| Seite | Wozu |
|---|---|
| **Konten** | Alle, die ein Konto haben, und der Zustand jedes Kontos. Auf der Seite eines Kontos lässt sich eine Einladung erneut senden oder ein frischer Link anzeigen. |
| **Einladungen** | **Jemanden einladen** (das Konto wird angelegt, die Einladung geht per Mail, oder du bekommst den Link zum Weitergeben) oder ein **Einladungslink** für mehrere Menschen, die sich damit selbst registrieren, so oft und so lange du es erlaubst. |
| **Fachkonten** | Fachkonten prüfen und freigeben. |
| **Gruppen** | Gruppen von Personen, zum Beispiel um ihnen eine medizinische Funktion zu geben oder nicht. |

**Dich selbst lädst du mit einer zweiten Mailadresse als Person ein**, wenn du eigene Gesundheitsdaten führen
willst.

## Angebot

| Seite | Wozu |
|---|---|
| **Bausteine und Themen** | Welche Bausteine und Themen es in dieser Installation gibt. Was hier aus ist, kann niemand wählen. |
| **Medizinische Funktionen** | Jede medizinnahe Funktion einzeln schalten, für alle oder für Gruppen, mit einem Not-Aus für alle zusammen. Lies vorher [Kapitel 7](07-medizinische-funktionen.md). |
| **Katalog** | Die Messgrößen, in die alle Quellen übersetzt werden. |
| **Wissen** | Was der Assistent aus Studien und Leitlinien gelernt hat. |

## Betrieb

| Seite | Wozu |
|---|---|
| **System** | Die Version, der Speicher, die letzte Sicherung. Eine fehlende Sicherung siehst du hier. |
| **Datenquellen** | Der Stand der Quellen. Eine Quelle lässt sich für alle pausieren, zum Beispiel wenn ein Anbieter etwas geändert hat. |
| **Zugänge zu Diensten** | Schlüssel für Dienste, die einen vom Betreiber brauchen, zum Beispiel für den Assistenten. |
| **Wartung und Ankündigungen** | Eine Wartung ankündigen, einen Hinweis für alle zeigen. |
| **Mails** | Ob der Mailversand funktioniert; von hier aus lässt sich eine Testmail schicken. |

## Sicherheit und Datenschutz

| Seite | Wozu |
|---|---|
| **Sicherheitseinstellungen** | Die Regeln für Passwörter, den zweiten Faktor und die Dauer einer Sitzung. Den zweiten Faktor für alle solltest du vor dem echten Einsatz zur Pflicht machen; die Übersicht erinnert daran. |
| **Protokolle** | Was in der Verwaltung getan wurde und was bei Anmeldungen geschah. |
| **Datenschutz** | Anfragen nach der DSGVO und Datenpannen festhalten. Export und Löschung erledigen die Menschen selbst in ihren Einstellungen. |

## Nutzung

Wie die Seite genutzt wird, in Zahlen ohne Bezug zu einzelnen Menschen.

## Eigentümer

| Seite | Wozu |
|---|---|
| **Rollen** | Weitere Verwaltungskonten mit weniger Rechten, zum Beispiel nur für Hilfe bei Konten. Jede Rolle sieht nur die Seiten, für die sie Rechte hat. |
| **Technische Verwaltung** | Die Verwaltungsoberfläche des Frameworks, für ungewöhnliche Fälle. |

In einem Haushalt genügt ein einziges Verwaltungskonto mit allen Rechten. Gruppen, Rollen und die Prüfung
von Fachkonten wirst du dort selten brauchen.

## Der Assistent

1. Unter **Zugänge zu Diensten** einen eigenen Schlüssel für den Dienst des Sprachmodells hinterlegen. Jede
   Nutzung kostet danach Geld, das dieser Dienst dem Inhaber des Schlüssels berechnet.
2. Unter **Medizinische Funktionen** entscheiden, was er darf. Ohne weitere Schalter beschreibt er Werte und
   gibt allgemeine Informationen. Persönliche Empfehlungen und der Zugriff auf klinische Bereiche sind eigene
   Schalter.
3. Jede Person schaltet ihn für sich in ihren Einstellungen ein. Der Chat verlangt einen zweiten Faktor, weil
   er Tagebuch, Medikamente und Werte lesen kann.
