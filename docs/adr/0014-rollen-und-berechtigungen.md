# ADR-0014: Rollen und Berechtigungen

- Status: Angenommen (2026-12-01; Ben: Ziel, Rollen auf der Nutzerseite und „Option für Servicenutzer offenhalten“; Ausgestaltung von Claude entschieden)
- Datum: 2026-12-01
- Verwaltungsrollen weiterentwickelt in [ADR-0150](0150-rollenkonzept-v2.md) (Eigentümer, Rechte nach Bereichen, vordefinierte Rollen gehören dem Release)
- Geändert durch: [ADR-0153](0153-teilen-nur-mit-fachleuten-angehoerigenkonto.md)

## Kontext

Ben möchte ein flexibles Rollen- und Berechtigungsmodell, für Nutzer und mögliche Servicenutzer. Seine Antworten (2026-12-01):
1. **Rollen auf der Nutzerseite:** Trainer, Therapeut, Arzt, Partner, Freunde.
2. **Servicenutzer:** vorerst nur die Option offenhalten.
3. **Verwaltungsrollen:** feste Rollen plus eigene Rollen, wie empfohlen.
4. **Produktions-VM:** noch lange nicht. Baustein 1 ist erst das Fundament.

Hinter „Rollen“ stehen drei verschiedene Fragen mit sehr unterschiedlichem Risiko:

| Ebene | Frage | Risiko |
|---|---|---|
| **Verwaltungsrollen** | Wer darf *was verwalten*? | Verwaltung von Konten, keine Gesundheitsdaten |
| **Freigaben** | Wer darf *wessen Gesundheitsdaten* sehen? | Gesundheitsdaten an Dritte (Art. 9 DSGVO) |
| **Servicenutzer** | Welche *Maschinen* dürfen was? | Zugriff ohne Menschen und ohne MFA |

## Grundsatz

**Keine Verwaltungsrolle öffnet jemals Gesundheitsdaten.** Auf Gesundheitsdaten zugreifen dürfen nur:
- die Person selbst;
- jemand, dem *sie* eine Freigabe erteilt hat;
- ein Token, das *sie* für einen Zweck ausgestellt hat.

Die drei Ebenen sind getrennt umgesetzt. Ein Fehler in einer Ebene kann keine andere öffnen.

## Entscheidungen

### 1. Verwaltungsrollen (umgesetzt)

- **Technik:** Djangos Gruppen und Rechte, ohne neue Abhängigkeit. Eine **Rolle** ist eine Gruppe mit Beschreibung (`AdminRole`).
- **Feine Rechte je Aufgabe:**
  - Konten ansehen;
  - einladen;
  - sperren und entsperren;
  - Sitzungen abmelden;
  - verlorenen zweiten Faktor entfernen;
  - Sicherheitsprotokoll lesen;
  - Sicherheitseinstellungen ansehen bzw. ändern.
- **Vordefinierte Rollen** (bei jeder Migration angelegt, falls sie fehlen; nicht löschbar, Rechte anpassbar):

  | Rolle | Rechte |
  |---|---|
  | Volle Verwaltung | alle obigen |
  | Support | ansehen, einladen, sperren, Sitzungen abmelden, Faktor entfernen, Protokoll lesen |
  | Sicherheit | ansehen, sperren, Sitzungen abmelden, Protokoll lesen, Sicherheitseinstellungen ansehen und ändern |
  | Prüfung | nur lesen: Konten, Sicherheitseinstellungen, Protokoll |

- **Eigene Rollen** stellt man aus denselben Rechten zusammen.
- **Nur Konten mit „alle Rechte“** (`is_superuser`) dürfen:
  - Rollen anlegen, ändern, löschen und vergeben;
  - die Kontoart ändern;
  - Konten löschen;
  - Verwaltungskonten einladen;
  - überhaupt etwas an anderen Konten mit „alle Rechte“ tun.

  So kann sich niemand selbst höhere Rechte geben. Das eigene „alle Rechte“ lässt sich nicht entziehen, damit sich niemand aussperrt.
- **Wirkung:**
  - Rollen wirken nur für Verwaltungskonten. Ein Nutzerkonto mit Rolle erreicht die Verwaltung trotzdem nicht.
  - Wird ein Konto zum Nutzerkonto, verliert es seine Rollen.
- **Protokoll:** Jede Änderung an Rollen steht im Änderungsprotokoll und im Sicherheitsprotokoll. Bei der betroffenen Person werden die Sitzungen beendet, damit neue Rechte sofort und ohne alte Sitzung gelten.
- **Oberfläche:** Die Navigation zeigt nur, was die Rolle erlaubt.

### 2. Freigaben an Trainer, Therapeut, Arzt, Partner, Freunde (umgesetzt)

- **Freigabe** = Person A erlaubt Person B, ausgewählte **Bereiche** ihrer Daten zu **lesen**, bis zu einem Datum oder bis auf Widerruf.
- **Bereiche** hängen an jeder Datenart einer Quelle (`DataType.domains`):

  | Bereich | Beispiele |
  |---|---|
  | Training | Hevy-Workouts, Garmin-Aktivitäten |
  | Bewegung | Schritte, Tageswerte |
  | Körper | Körpermaße |
  | Vitalwerte | Puls, HRV, SpO2, VO2max |
  | Stress und Erholung | Stress, Body Battery |
  | Schlaf | Schlaf, CPAP-Tageswerte |
  | Atmungstherapie | CPAP-Sitzungen, Einstellungen, Gerät |
  | Ernährung | Flüssigkeit |

  Später ordnet der Katalog des gemeinsamen Modells jeder Größe ihre Bereiche zu (ADR-0007).
- **Rollen als Vorlagen:** Sie belegen die Bereiche nur vor. Die Person wählt immer selbst.

  | Rolle | vorgeschlagene Bereiche |
  |---|---|
  | Trainer | Training, Bewegung, Körper |
  | Therapeut | Schlaf, Stress und Erholung |
  | Arzt | Schlaf, Atmungstherapie, Vitalwerte, Körper |
  | Partner | Schlaf, Bewegung |
  | Freunde | Bewegung, Training |

- **Durchsetzung in der Datenbank** (Row-Level Security), nicht nur im Code:
  - Fremde Daten sind nur in einem ausdrücklichen „Ansicht von Person A“-Kontext sichtbar, der eine gültige Freigabe voraussetzt.
  - Ohne diesen Kontext sieht jede Abfrage wie bisher nur die eigenen Daten. Export, Löschen und Statusseiten können also nie versehentlich fremde Daten einschließen.
- **Wer die freigegebene Person ist:**
  - Sie muss ein kindly-Konto haben.
  - In der Gesundheitsdatenbank steht von ihr nur ein **verschlüsselter Hash (HMAC) ihrer E-Mail-Adresse**, bis sie sich anmeldet. Dann wird die Freigabe ihrem Pseudonym zugeordnet.
  - Die Person A erfährt **nicht**, ob es zu der Adresse ein Konto gibt (kein Ausforschen von Konten).
- **Transparenz:**
  - Die Person A sieht, wann die Freigabe zuletzt genutzt wurde.
  - Freigaben und Zugriffe stehen **in der Gesundheitsdatenbank unter Pseudonym**, nicht im Sicherheitsprotokoll neben der Identität. „Hat eine Therapeutin“ ist selbst eine Gesundheitsinformation.
- **Recht:** Eine Freigabe ist eine ausdrückliche Einwilligung (Art. 9 Abs. 2 lit. a). Der Text wird mit Version gespeichert. Vor echtem Einsatz ist das juristisch zu prüfen, zusammen mit ADR-0009.

**Umsetzung (2026-12-01):**
- **Wo:** App `sharing` in `kindly_data`.
  - Tabellen `share`, `share_access` und `data_type_domain` (wird nach jeder Migration aus den Adaptern neu geschrieben).
  - Regeln in `sharing/migrations/0002`, Prüfung des Ansichtskontexts mit `sharing.context.viewing`.
- **Zuordnung zur freigegebenen Person:**
  - Sie geschieht **erst, wenn diese Person sich anmeldet** oder ihre Seite „Freigaben“ öffnet, über bestätigte Adressen.
  - Würde kindly die Freigabe sofort zuordnen, sähe die freigebende Person sofort, dass es das Konto gibt.
  - Der HMAC nutzt Djangos geheimen Schlüssel. Wird dieser gewechselt, finden noch nicht zugeordnete Freigaben ihre Person nicht mehr und müssen neu angelegt werden.
- **Einschränkungen:**
  - Verwaltungskonten empfangen nie Freigaben.
  - Die freigegebene Person kann Bereiche nicht erweitern (Spaltenrechte), fremde Rohdaten weder ändern noch löschen. Sie kann eine Freigabe für sich beenden.
- **Ansicht vorerst:** Anzahl und Zeitraum je Datenart sowie die neuesten Einträge. Richtige Übersichten und Diagramme folgen mit dem gemeinsamen Modell (Baustein 2).
- **Nicht freigegeben:** Originaldateien (`raw_file`, etwa CPAP-Kurven). Das folgt mit den Auswertungen.
- **Export:** Er enthält die eigenen Freigaben (ohne die andere Person) und die empfangenen (ohne die freigebende Person).
- **Tests:** `tests/test_sharing.py` prüft die Grenzen bis hinunter auf SQL-Ebene.

### 3. Servicenutzer (vorgesehen, nicht umgesetzt)

Offengehalten für zwei Arten, beide erst mit einer API (Baustein 2 oder später):
- **Persönliche Zugriffstoken:**
  - Gebunden an ein Konto, mit Bereichen aus Abschnitt 2 und Recht (lesen oder schreiben), mit Ablaufdatum.
  - Nur einmal angezeigt, nur gehasht gespeichert, jederzeit widerrufbar.
  - Jede Nutzung erscheint im Sicherheitsprotokoll der Person.
  - Ein Token ist damit eine Freigabe an eine Maschine. Dieselbe Prüfung in der Datenbank greift.
- **Technische Servicekonten** ohne Menschen (Monitoring, Sicherung):
  - Ein eigener Kontotyp, standardmäßig **ohne jeden Datenzugriff**, nur mit eng gefassten Systemrechten (z. B. „Status lesen“).
  - Kein Passwort, kein Zugang zur Verwaltung.
- **Ausgleich für die fehlende MFA:** kurze Laufzeiten, enge Bereiche, optional Bindung an Netzadressen, lückenloses Protokoll.
- **Vorbereitet:** Das Konto bleibt das einzige Subjekt von Rechten. Alles, was hier gebaut wird, prüft Rechte über `has_perm` bzw. über Freigaben. Ein Token kann später als weiteres „Subjekt“ dazukommen, ohne Umbau.

## Alternativen

| Alternative | Warum nicht |
|---|---|
| Ein einziges, universelles Rollenmodell für Verwaltung und Daten | Ein Fehler in den Verwaltungsrechten könnte dann Gesundheitsdaten öffnen. Genau das soll unmöglich sein. |
| Rechtepaket wie `django-guardian` (BSD) oder `django-rules` (MIT) | Für die Verwaltung reichen Djangos Gruppen. Freigaben müssen in der Datenbank (RLS) durchgesetzt werden, was diese Pakete nicht tun. |
| Externer Berechtigungsdienst (OpenFGA, Apache-2.0, Zanzibar-Muster) | Ein weiterer Dienst. Lohnt sich, wenn Beziehungen komplex werden (Praxis mit mehreren Ärzten, Vertretungen, Teams). Die Freigabe-Tabelle lässt sich dann dorthin überführen. |
| Freigaben ohne Rechteprüfung in der Datenbank | Ein vergessener Filter wäre ein Datenleck an Dritte. RLS fängt das ab, wie bei der Trennung der Nutzer (ADR-0006). |

## Konsequenzen

- **Neu:** `AdminRole`, feine Rechte am Nutzer-Modell, Rollenseiten in der Verwaltung (nur „alle Rechte“), Rollen auf der Kontoseite.
- **Aufteilung der Verwaltung:** Die bisherigen Aktionen prüfen jetzt die feinen Rechte statt „Nutzer ändern“. Wer heute „alle Rechte“ hat, kann weiterhin alles.
- **Freigaben** (Abschnitt 2) sind umgesetzt. Servicenutzer (Abschnitt 3) kommen mit der API.
