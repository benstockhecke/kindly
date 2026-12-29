# 6. Sicherheit und Datenschutz

Gesundheitsdaten gehören zu den Daten, die das Gesetz am stärksten schützt. kindly ist von Anfang an darauf
angelegt. Dieses Kapitel beschreibt, wie, und was trotzdem beim Betreiber liegt.

**Keine Software ist fehlerfrei.** kindly wurde sorgfältig gebaut und getestet, aber von keiner unabhängigen
Stelle geprüft (kein Penetrationstest, kein Audit). Sicherheitslücken meldest du wie in
[SECURITY.md](../../SECURITY.md) beschrieben, nicht in einem öffentlichen Issue.

## Wie die Daten getrennt sind

- **Zwei Datenbanken.** In der einen liegt, was einen Menschen identifiziert: Konto, Mailadresse, Anmeldung,
  Sitzungen. In der anderen liegen die Gesundheitsdaten, unter einem **zufälligen Pseudonym**, das sich nicht
  aus Konto oder Mailadresse errechnen lässt. Zwischen den beiden gibt es keine Fremdschlüssel; die
  Zuordnung Konto → Pseudonym steht nur in der ersten ([ADR-0008](../adr/0008-pseudonymisierung.md)).
- **Getrennte Rechte der Dienste.** Der Dienst, der Daten bei Quellen abholt, hat keinen Zugang zur Datenbank
  der Konten. Er kann technisch nicht feststellen, wem die Daten gehören, die er verarbeitet.
- **Schutz je Zeile in der Datenbank.** Die Datenbank selbst prüft, dass eine Anfrage nur Zeilen des
  Pseudonyms sieht, für das sie gestellt wird. Ein Fehler in der Anwendung allein gibt deshalb nicht die Daten
  eines anderen frei.
- **Die Verwaltung sieht keine Gesundheitsdaten.** Verwaltungskonten haben kein Pseudonym und keinen Weg zu
  den Seiten, die Gesundheitsdaten zeigen.

## Was verschlüsselt ist

- **Unterwegs:** jede Verbindung über HTTPS; mit eigener Domain mit einem Zertifikat von Let's Encrypt.
- **Gespeicherte Zugänge zu Datenquellen** und **freie Texte, die Menschen nennen oder etwas über die
  Gesundheit sagen** (Notizen, Titel von Dokumenten, Angaben zu Kontakten) liegen
  zusätzlich verschlüsselt in der Datenbank, mit Schlüsseln, die kindly bei der Installation erzeugt und die
  nicht in der Datenbank liegen.
- **Sicherungen** sind mit dem Sicherungspasswort verschlüsselt.
- **Nicht verschlüsselt** ist die Datenbank als Ganzes auf der Platte des Servers. Wer den Server oder seine
  Platte in die Hand bekommt, bevor er ausgeschaltet ist, kann an Daten gelangen. Bei einem gemieteten Server
  vertraust du insoweit dem Anbieter. Wer das nicht will, betreibt kindly zu Hause oder verschlüsselt die
  Platte des Servers selbst.

## Anmeldung

- Passwörter: mindestens 15 Zeichen, nicht aus bekannten Datenlecks, nicht der Mailadresse ähnlich.
- **Zweiter Faktor:** Pflicht für Verwaltungskonten; für alle anderen kann die Verwaltung ihn zur Pflicht
  machen. Wege: Authenticator-App, Wiederherstellungscodes, mit eigener Domain auch Passkeys.
- Heikle Schritte (Passwort, Mailadresse oder zweiten Faktor ändern, Daten herunterladen, Konto löschen)
  verlangen das Passwort erneut.
- Sitzungen enden nach einer Weile ohne Aktivität. Ein Gerät, das nur eine Person benutzt, kann sie als
  vertraut kennzeichnen.
- Jede Person sieht ihr eigenes **Sicherheitsprotokoll**: Anmeldungen, Änderungen, angemeldete Geräte.

## Protokolle

- Das Protokoll der Verwaltung hält fest, was Verwaltungskonten geändert und angesehen haben.
- Protokolle und Logs enthalten **keine Gesundheitsdaten und keine Schlüssel**. Netzadressen werden gekürzt
  gespeichert.
- Mails von kindly nennen nie den Inhalt: nur, dass es etwas Neues gibt.

## Rechte der Menschen

Jede Person kann in ihren Einstellungen selbst

- **alle ihre Daten herunterladen** (eine ZIP-Datei, auch die Rohdaten der Quellen),
- **einzelne Einträge und Bereiche löschen**,
- **ihr Konto löschen**; mit dem Pseudonym verschwinden alle Zeilen, die darauf verweisen,
- **jede Freigabe beenden** und sehen, wann zuletzt jemand hineingesehen hat.

## Was beim Betreiber liegt

- **Der Server:** Updates (nach `prepare-server.sh` automatisch), der Schlüssel zum Server, der Zugang zum
  Kundenbereich des Anbieters. Schütze diesen Zugang mit einem zweiten Faktor.
- **Die Sicherungen:** eine Kopie außerhalb des Servers, das Sicherungspasswort an einem dritten Ort.
- **Der Weg nach außen:** Der Webprozess darf über das Docker-Netz `br-kindly-mail` ins Internet, damit er Mails
  verschicken kann. Die Skripte begrenzen das nicht weiter. Wer sich mit Firewalls auskennt, erlaubt auf dem
  Server aus diesem Netz nur den Port des Mailservers; ein Einbrecher im Webprozess käme dann schlechter hinaus.
- **Das Postfach für den Versand:** Über Mails zum Zurücksetzen eines Passworts lässt sich ein Konto ohne
  zweiten Faktor übernehmen. Schütze das Postfach entsprechend.
- **Zweiter Faktor für alle:** vor dem echten Einsatz in den Sicherheitseinstellungen zur Pflicht machen.

## Datenschutzrecht

Keine Rechtsberatung.

- **Im eigenen Haushalt** (du, Partnerin oder Partner, Familie) gilt die DSGVO für dich als Betreiber in der
  Regel nicht („Haushaltsausnahme“).
- **Für Menschen außerhalb** bist du Verantwortlicher im Sinn der DSGVO, und Gesundheitsdaten sind besonders
  geschützt (Art. 9). Du brauchst unter anderem eine zutreffende Datenschutzerklärung, ein Verzeichnis der
  Verarbeitungstätigkeiten, meist eine Datenschutz-Folgenabschätzung, einen Vertrag zur Auftragsverarbeitung
  mit dem Anbieter des Servers und einen Plan für Datenpannen. Die Verwaltung hat unter „Datenschutz“ Seiten
  für Anfragen und Pannen; der [Datenarten-Katalog](../recht/datenarten.md) ordnet jede Tabelle einem Zweck
  und einer Frist zu. Diese Unterlagen sind Entwürfe aus dem ursprünglichen Betrieb und nicht anwaltlich
  geprüft.
- **Die Texte in kindly** (Einwilligung, Datenschutzerklärung, Impressum) wurden für den ursprünglichen
  Betrieb geschrieben. Wer für andere betreibt, muss prüfen, ob sie für den eigenen Betrieb stimmen. Die Angaben zum Betreiber kommen aus `.env` ([Betrieb](05-betrieb.md)).
- **Der Assistent** sendet, wenn er eingeschaltet ist, Fragen und die dazu nötigen Daten an den Dienst des
  Sprachmodells. Das ist ein weiterer Empfänger und gehört in jede Datenschutzerklärung.
