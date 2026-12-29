# Architekturentscheidungen (ADR)

Eine ADR hält eine Entscheidung fest: Kontext, Entscheidung, Alternativen, Folgen. Vorlage: [0000-vorlage.md](0000-vorlage.md).

## Regeln

- Dateiname `NNNN-kurzer-titel.md`, erste Zeile `# ADR-NNNN: Titel`, darunter `- Status:` und `- Datum:`.
- Status beginnt mit **Entwurf**, **Angenommen** oder **Zurückgenommen**; ein Teil, der nicht mehr gilt, steht dort als „teilweise ersetzt durch ADR-XXXX“.
- Eine ADR wird nicht umgeschrieben. Ändert sich etwas, kommt ein datierter **Nachtrag** dazu oder eine neue ADR. Ändert eine neue ADR eine alte, steht in der neuen `- Ändert: ADR-XXXX` und in der alten `- Geändert durch: ADR-YYYY`.
- Jede ADR steht in der Liste unten. Geprüft von `tests/test_adr.py`.
- Recherche-Aufträge und andere Begleittexte gehören nicht hierher, sondern nach `docs/recherche/` oder `docs/konzept/`.

## Liste

| Nr. | Titel | Status | Datum |
|---|---|---|---|
| [0001](0001-entwicklungsumgebung.md) | Entwicklungsumgebung | Angenommen | 2026-11-30 |
| [0002](0002-entwicklungssystem-kindly-dev.md) | Eigenes Entwicklungssystem kindly-dev | Angenommen | 2026-11-30 |
| [0003](0003-anmeldung.md) | Anmeldung und Konten | Angenommen | 2026-11-30 |
| [0004](0004-laufzeit-und-werkzeuge.md) | Laufzeitumgebung, Abhängigkeiten und Geheimnisse | Angenommen | 2026-11-30 |
| [0005](0005-import-architektur.md) | Import-Architektur: Worker, Adapter, Synchronisation, Rohdaten | Angenommen | 2026-11-30 |
| [0006](0006-datentrennung-und-tokenschutz.md) | Datentrennung (DB-Rollen, Row-Level Security) und Schutz der Quellenschlüssel | Angenommen, teilweise ersetzt | 2026-11-30 |
| [0007](0007-gemeinsames-datenmodell.md) | Gemeinsames Datenmodell über allen Quellen | Angenommen | 2026-12-01 |
| [0008](0008-pseudonymisierung.md) | Pseudonymisierung und Trennung der Identitätsdaten | Angenommen | 2026-12-01 |
| [0009](0009-datenspende.md) | Datenspende für Produktverbesserung und Algorithmen | Angenommen | 2026-12-01 |
| [0010](0010-ci.md) | Automatische Tests (CI) mit Forgejo Actions | Angenommen | 2026-12-01 |
| [0011](0011-datei-eingang.md) | Datei-Eingang: Upload, verschlüsselte Originaldateien, Import im Worker | Angenommen | 2026-12-01 |
| [0012](0012-verwaltung-getrennt.md) | Verwaltung getrennt von der Nutzeroberfläche | Angenommen | 2026-12-01 |
| [0013](0013-protokolle.md) | Protokolle, Sicherheitsprotokoll und Aufbewahrung | Angenommen | 2026-12-01 |
| [0014](0014-rollen-und-berechtigungen.md) | Rollen und Berechtigungen | Angenommen | 2026-12-01 |
| [0015](0015-gemeinsames-modell-umsetzung.md) | Gemeinsames Datenmodell – Umsetzung (Baustein 2, Kern) | Angenommen | 2026-12-01 |
| [0016](0016-verknuepfung-waehlbare-verfahren.md) | Verknüpfung mit wählbaren Verfahren (Schlaf und Training) | Angenommen | 2026-12-02 |
| [0017](0017-analyse-engine.md) | Analyse-Engine (Baustein 3) | Angenommen | 2026-12-02 |
| [0018](0018-tagebuch-eigene-angaben.md) | Tagebuch – eigene Angaben zum Tag (zurückgenommen) | Zurückgenommen | 2026-12-02 |
| [0019](0019-diagramme-ohne-bibliothek.md) | Diagramme ohne fremde Bibliothek | Angenommen | 2026-12-02 |
| [0020](0020-analyseseite-zusammenhaenge-vergleich-rezepte.md) | Analyseseite mit täglichen Zusammenhängen, eigenem Vergleich und fundierten Rezepten | Angenommen | 2026-12-02 |
| [0021](0021-analyse-arbeitsflaeche.md) | Analyse als Arbeitsfläche mit Tabs, Zeiträumen und Diagrammkarten | Angenommen | 2026-12-02 |
| [0022](0022-triviale-zusammenhaenge.md) | Triviale Zusammenhänge allgemein erkennen | Angenommen | 2026-12-02 |
| [0023](0023-erkunden-und-muster.md) | Frei erkunden, Detailgrad und Muster eines Werts | Angenommen | 2026-12-03 |
| [0024](0024-startseite-mit-widgets.md) | Startseite mit frei anordenbaren Widgets | Angenommen | 2026-12-03 |
| [0025](0025-trends-ebenen-diagrammarten.md) | Trendanalyse, zuschaltbare Ebenen und weitere Diagrammarten | Angenommen | 2026-12-03 |
| [0026](0026-taegliche-analysen-trends-widgets.md) | Tägliche Analysen, Trend-Tab und Widgets für alles Sichtbare | Angenommen | 2026-12-03 |
| [0027](0027-zeitplan-naechtliche-analysen-auffaelligkeit.md) | Zeitplan, nächtliche Analysen und einstellbare Auffälligkeit | Angenommen | 2026-12-03 |
| [0028](0028-anregungen-intervals-icu.md) | Anregungen aus intervals.icu, kritisch übernommen | Angenommen | 2026-12-03 |
| [0029](0029-abruffehler-verstaendlich.md) | Abruffehler verständlich anzeigen | Angenommen | 2026-12-03 |
| [0030](0030-quellenmodule-abschalten-reihenfolge.md) | Quellenmodule, abschaltbare Datenarten und Reihenfolge der Quellen | Angenommen | 2026-12-03 |
| [0031](0031-datenquellen-uebersicht-und-modulseite.md) | Datenquellen als Übersicht mit Modulseiten | Angenommen | 2026-12-03 |
| [0032](0032-selbstfuersorge-profil-navigation-logos.md) | kindly als Produkt der Selbstfürsorge – Profil, Navigation, Logos, Wortwahl | Angenommen | 2026-12-03 |
| [0033](0033-kontoarten-und-freigabewege.md) | Nutzer- und Fachkonten, Einladung und Gastlink, wählbare Freigabepunkte | Angenommen | 2026-12-03 |
| [0034](0034-empfehlungen-aus-belastbarer-forschung.md) | Empfehlungen aus belastbarer Forschung | Angenommen | 2026-12-03 |
| [0035](0035-fachkonten-pruefung-rollenansichten-startseite.md) | Prüfung der Fachkonten, Ansichten je Fachrolle, Startseite für Fachleute | Angenommen | 2026-12-03 |
| [0036](0036-schwerpunkt-anfragen-und-freigeben.md) | Fachleute fragen ihren Schwerpunkt an, die Person gibt ihn frei | Angenommen | 2026-12-03 |
| [0037](0037-ganze-bereiche-oder-einzelne-werte.md) | Ganze Bereiche als Standard, einzelne Werte optional | Angenommen | 2026-12-03 |
| [0038](0038-fddb-modul.md) | fddb-Modul über die Tagebuchseite, optional und mit geschützter Anmeldung | Angenommen | 2026-12-03 |
| [0039](0039-energie-gewicht-eigene-messungen.md) | Energiebilanz, Verbrauch aus Tagebuch und Gewicht, eigene Messungen | Angenommen | 2026-12-03 |
| [0040](0040-manuelle-eingaben-profil-offizieller-name.md) | Manuelle Eingaben, Körperwerte im Profil, offizieller Name für Freigaben | Angenommen | 2026-12-04 |
| [0041](0041-psychische-gesundheit-tagebuch-themen.md) | Psychische Gesundheit – Tagebuch, Themen als Module, Fragen als Objekte | Angenommen | 2026-12-04 |
| [0042](0042-themen-anspannung-antrieb-krisenplan.md) | Themen „Anspannung und Gefühle“ und „Antrieb und Stimmung“, Krisenplan, Wochenkarte (Entwurf) | Entwurf | 2026-12-04 |
| [0043](0043-adressbuch-fachverzeichnis.md) | Adressbuch und Fachverzeichnis | Angenommen | 2026-12-04 |
| [0044](0044-dokumente-laborwerte-erkennen.md) | Dokumente, Laborwerte aus Befunden übernehmen, Dokumente teilen | Angenommen | 2026-12-04 |
| [0045](0045-psyche-und-kalender.md) | Bereich „Psyche“ und Kalender für die Wochenstruktur | Angenommen | 2026-12-04 |
| [0046](0046-kalender-vorschlaege-verzeichnis-opt-in.md) | Vorschläge für den Kalender, Bedienung im Raster, Verzeichnis nur mit Zustimmung | Angenommen | 2026-12-04 |
| [0047](0047-einfache-und-ausfuehrliche-ansicht.md) | Einfache und ausführliche Ansicht, Mappe, „Heute“ | Angenommen | 2026-12-04 |
| [0048](0048-erinnerungen.md) | Erinnerungen | Angenommen | 2026-12-04 |
| [0049](0049-medikation.md) | Medikation | Angenommen | 2026-12-04 |
| [0050](0050-frageboegen.md) | Fragebögen | Angenommen | 2026-12-04 |
| [0051](0051-behandlungsplan-notizen-fachseite.md) | Plan mit Aufgaben, Notizen für die nächste Stunde, Fachseite „seit deinem letzten Blick“ | Angenommen | 2026-12-04 |
| [0052](0052-mitbringbogen-notfallpass.md) | Mitbringbogen und Notfallpass | Angenommen | 2026-12-04 |
| [0053](0053-frauengesundheit.md) | Frauengesundheit | Angenommen | 2026-12-04 |
| [0054](0054-schmerzen-fruehwarnzeichen.md) | Thema „Schmerzen und Beschwerden“, Frühwarnzeichen | Angenommen | 2026-12-04 |
| [0055](0055-ziele-selbstversuche-trainingsbelastung.md) | Ziele, Selbstversuche (N-of-1), Trainingsbelastung | Angenommen | 2026-12-04 |
| [0056](0056-hevy-routine-mahlzeiten.md) | Trainingsplan als Hevy-Routine, Mahlzeiten-Ansicht | Angenommen | 2026-12-04 |
| [0057](0057-praxisteams-vertretung.md) | Praxisteams und Vertretung durch Angehörige | Angenommen | 2026-12-04 |
| [0058](0058-module-und-pakete-icons.md) | Module und Pakete, Icons | Angenommen | 2026-12-04 |
| [0059](0059-navigation-nach-aufgaben-designsystem.md) | Navigation nach Aufgaben, kleines Designsystem | Angenommen, teilweise ersetzt | 2026-12-04 |
| [0060](0060-seiten-nach-der-ui-pruefung.md) | Seiten nach der UI-Prüfung | Angenommen | 2026-12-04 |
| [0061](0061-usability-runde-tablet.md) | Usability-Runde nach dem Tablet-Test | Angenommen | 2026-12-04 |
| [0062](0062-wechseljahre.md) | Unterstützung in den Wechseljahren | Angenommen | 2026-12-04 |
| [0063](0063-nahrungsergaenzung.md) | Nahrungsergänzung | Angenommen | 2026-12-04 |
| [0064](0064-foto-der-verpackung.md) | Foto der Verpackung | Angenommen | 2026-12-04 |
| [0065](0065-wirkstoff-packung-lesen-nachschlagen.md) | Wirkstoff, Packung lesen und im Internet nachschlagen | Angenommen | 2026-12-04 |
| [0066](0066-stress-und-achtsamkeit.md) | Stress und Achtsamkeit | Angenommen | 2026-12-05 |
| [0067](0067-meine-themen.md) | Meine Themen und selbstverständliche Zusammenhänge | Angenommen | 2026-12-05 |
| [0068](0068-lebensmitte-und-pakete-nach-lebensbereichen.md) | Lebensmitte (40–60) und Pakete nach Lebensbereichen | Angenommen | 2026-12-05 |
| [0069](0069-bausteine.md) | Bausteine statt Module, jeder für ein Thema | Angenommen | 2026-12-05 |
| [0070](0070-pakete-sind-lagen-bausteine-themen.md) | Pakete sind Lagen, Bausteine sind Themen oder Werkzeuge | Angenommen | 2026-12-05 |
| [0071](0071-startseite-ordnet-ein.md) | Die Startseite ordnet ein | Angenommen | 2026-12-05 |
| [0072](0072-betrieb-beta.md) | Betrieb mit Staging und einer ersten Produktion für die Beta | Angenommen | 2026-12-06 |
| [0073](0073-einladungen-in-der-beta.md) | In der Beta nur mit Einladung, verwaltet in der Verwaltung | Angenommen | 2026-12-06 |
| [0074](0074-rueckmeldungen-aus-der-beta.md) | Rückmeldungen aus der Beta mit Seitenabbild | Angenommen | 2026-12-06 |
| [0075](0075-pflicht-zum-zweiten-faktor-erklaert.md) | Fehlt ein vorgeschriebener zweiter Faktor, sagt die Seite warum | Angenommen | 2026-12-06 |
| [0076](0076-benutzeruebersicht-fuer-den-betrieb.md) | Benutzerübersicht für den Betrieb | Angenommen | 2026-12-06 |
| [0077](0077-ausrollen-durch-claude-ohne-zugang.md) | Claude rollt auf Anweisung aus, ohne Zugang zur Produktion | Angenommen | 2026-12-06 |
| [0078](0078-adresse-aendern-und-passkeys.md) | E-Mail-Adresse ändern mit zweitem Faktor, Passkeys zum Anmelden | Angenommen | 2026-12-06 |
| [0079](0079-was-ist-neu-und-gefuehrter-einstieg.md) | „Was ist neu“ auf der Startseite und ein geführter Einstieg | Angenommen | 2026-12-06 |
| [0080](0080-import-aus-yazio.md) | Import aus YAZIO | Angenommen | 2026-12-06 |
| [0081](0081-muskelkater-koerperkarte.md) | Muskelkater auf einer Körperkarte | Angenommen | 2026-12-06 |
| [0082](0082-bausteine-aus-datenquellen.md) | Welche Bausteine die Datenquellen füllen | Angenommen | 2026-12-06 |
| [0083](0083-assistent.md) | Der Assistent – ein belesener Freund im Chat | Angenommen | 2026-12-06 |
| [0084](0084-usability-pruefung.md) | Usability-Prüfung und Überarbeitung (2026-12-06) | Angenommen | 2026-12-06 |
| [0085](0085-assistent-schutz-vor-prompt-injection.md) | Assistent – Schutz vor Prompt Injection | Angenommen, teilweise ersetzt | 2026-12-07 |
| [0086](0086-themen-und-funktionen.md) | Themen und Funktionen; offene Punkte der Usability-Prüfung | Angenommen | 2026-12-07 |
| [0087](0087-gedaechtnis-und-forschungswissen.md) | Gedächtnis aus eigenen Worten und geprüften Erkenntnissen, gemeinsames Forschungswissen | Angenommen | 2026-12-07 |
| [0088](0088-assistent-haertung.md) | Assistent – drei weitere Härtungen gegen Prompt Injection | Angenommen, teilweise ersetzt | 2026-12-07 |
| [0089](0089-naehrwertdatenbank.md) | Eigene Nährwert-Datenbank aus BLS und Ciqual, geschätzte Nährstoffe je Tag | Angenommen | 2026-12-07 |
| [0090](0090-kalender-ueber-ical.md) | Kalender über die geheime iCal-Adresse (Google, Outlook) | Angenommen | 2026-12-07 |
| [0091](0091-aufgabendienste.md) | Aufgabendienste Todoist und ClickUp: lesen als Zahlen, schreiben nur nach Bestätigung | Angenommen | 2026-12-07 |
| [0092](0092-habitify.md) | Habitify als Quelle für Gewohnheiten | Angenommen | 2026-12-07 |
| [0093](0093-freundliche-rueckmeldung.md) | Freundliche Rückmeldung aus den eigenen Daten | Angenommen | 2026-12-07 |
| [0094](0094-wetter-und-tageslicht.md) | Wetter und Tageslicht (Open-Meteo, Kachelmannwetter) | Angenommen | 2026-12-07 |
| [0095](0095-zeitliche-muster.md) | Zeitliche Muster: Wochentag, Jahreszeit, Zyklus | Angenommen | 2026-12-07 |
| [0096](0096-regler-mit-beispielen.md) | Regler in 5er-Schritten, mit Beispielen und Farben, je Regler ein Widget | Angenommen | 2026-12-07 |
| [0097](0097-polar-accesslink.md) | Polar über AccessLink mit OAuth | Angenommen | 2026-12-07 |
| [0098](0098-schichten-der-apps.md) | Schichten der Apps | Angenommen | 2026-12-07 |
| [0099](0099-auftragswarteschlange-worker.md) | Auftragstabelle für den Worker | Angenommen | 2026-12-07 |
| [0100](0100-analyse-aus-dem-seitenaufruf.md) | Langsame Seiten: JIT aus, Aufbereitung zwischenspeichern | Angenommen | 2026-12-07 |
| [0101](0101-forschungswissen-ohne-fremden-text.md) | Gemeinsames Forschungswissen ohne fremden Text | Angenommen | 2026-12-08 |
| [0102](0102-assistent-pruefungen-im-code.md) | Assistent – Datenflüsse im Code prüfen, nicht per Modell | Angenommen | 2026-12-08 |
| [0103](0103-einwilligung-und-datenschutzerklaerung.md) | Einwilligung, Datenschutzerklärung und Impressum | Angenommen | 2026-12-08 |
| [0104](0104-fehler-mit-folgen-fuer-daten.md) | Fehler mit Folgen für Daten und Freigaben (AP 2 des Tests vom 2026-12-07) | Angenommen | 2026-12-08 |
| [0105](0105-statistik-kalibriert.md) | Statistik der Analysen auf Autokorrelation kalibriert | Angenommen, teilweise ersetzt | 2026-12-08 |
| [0106](0106-abgrenzung-medizinprodukt.md) | Abgrenzung zum Medizinprodukt: Betreiberschalter und Texte | Angenommen | 2026-12-08 |
| [0107](0107-robustheit-grenzen.md) | Grenzen für Anfragen, Dateien, Aufträge und Netz | Angenommen | 2026-12-08 |
| [0108](0108-barrierefreiheit-nach-dem-test.md) | Barrierefreiheit nach dem Test vom 2026-12-07 | Angenommen | 2026-12-08 |
| [0109](0109-usability-und-rest-nach-dem-test.md) | Usability, Übersetzung und Betrieb nach dem Test vom 2026-12-07 (AP 8 und AP 9) | Angenommen | 2026-12-08 |
| [0110](0110-design-review-2026-12-08.md) | Gestaltung nach dem Design-Review vom 2026-12-08 | Angenommen | 2026-12-08 |
| [0111](0111-anrede-du-oder-sie.md) | Anrede wählbar, du oder Sie | Angenommen | 2026-12-08 |
| [0112](0112-gleichzeitig-schreiben.md) | Gleichzeitig sicher schreiben | Angenommen | 2026-12-08 |
| [0113](0113-export-und-neuberechnung-im-worker.md) | Export und Neuberechnung im Worker, Erinnerungen in der Zeitzone der Person | Angenommen | 2026-12-08 |
| [0114](0114-garantien-in-der-datenbank.md) | Garantien in die Datenbank | Angenommen | 2026-12-08 |
| [0115](0115-lesepfade-begrenzen.md) | Lesepfade begrenzen | Angenommen | 2026-12-08 |
| [0116](0116-datenschutz-im-modell.md) | Systemschnitt und Datenschutz im Modell | Angenommen | 2026-12-08 |
| [0117](0117-fachmodell-schaerfen.md) | Fachmodell schärfen | Angenommen | 2026-12-08 |
| [0118](0118-zustaende-als-episode.md) | Zustände als Episode | Angenommen | 2026-12-08 |
| [0119](0119-menue-daten-auswertungen-plan.md) | Menü nach Herkunft – Meine Daten, Auswertungen, Plan | Angenommen | 2026-12-08 |
| [0120](0120-achsen-einstellung-am-konto.md) | Achsen der Diagramme einstellbar, am Konto gespeichert | Angenommen | 2026-12-08 |
| [0121](0121-upgrade-probe.md) | Upgrade-Probe vor jedem Produktions-Release | Angenommen | 2026-12-08 |
| [0122](0122-zielgruppen-einstieg-messung-name.md) | Einstieg nach Zielgruppe, Nutzung ohne Personenbezug, Name als Einstellung, öffentliche Seiten, Bögen je Fachrichtung | Angenommen | 2026-12-09 |
| [0123](0123-wechseljahre-geschaerft.md) | Wechseljahre geschärft (Zielgruppe Z1) | Angenommen | 2026-12-09 |
| [0124](0124-weniger-alkohol.md) | Weniger Alkohol (Zielgruppe Z2), Bereich „Genussmittel“ | Angenommen | 2026-12-09 |
| [0125](0125-kopfschmerz-tagebuch.md) | Migräne und Kopfschmerz (Zielgruppe Z3) | Angenommen | 2026-12-09 |
| [0126](0126-was-heute-guttun-koennte.md) | „Was heute gut tun könnte“, ganzheitliches Training Stufe A (Zielgruppe Z4) | Angenommen | 2026-12-09 |
| [0127](0127-trainingsplan-wie-war-es.md) | Trainingsplan von Fachleuten mit „Wie war es?“ (Zielgruppe Z5, Stufe B) | Angenommen | 2026-12-09 |
| [0128](0128-alltag-und-fokus.md) | Alltag und Fokus (Zielgruppe Z6, ADHS bei Erwachsenen) | Angenommen | 2026-12-09 |
| [0129](0129-energie-einteilen.md) | Energie einteilen (Zielgruppe Z7, Long COVID und ME/CFS) | Angenommen | 2026-12-09 |
| [0130](0130-rauchstopp.md) | Rauchstopp (Zielgruppe Z8) | Angenommen | 2026-12-09 |
| [0131](0131-schichtarbeit.md) | Schichtarbeit (Zielgruppe Z9) | Angenommen | 2026-12-09 |
| [0132](0132-sucht-mit-beratungsstelle.md) | Sucht mit Beratungsstelle (Zielgruppe Z10) | Angenommen, hinter Schalter | 2026-12-09 |
| [0133](0133-glukose-im-blick.md) | Glukose im Blick (Zielgruppe Z11, Diabetes) | Angenommen, hinter Schalter | 2026-12-09 |
| [0134](0134-lizenzpflichtige-frageboegen.md) | ASRS, HIT-6 und MIDAS hinter einem Schalter | Angenommen | 2026-12-09 |
| [0135](0135-training-stufe-c.md) | Stufe C: kindly passt die Menge eines Trainingsplans an | Angenommen, hinter Schalter | 2026-12-09 |
| [0136](0136-stufe-c-eigene-entscheidung.md) | Stufe C auch auf eigene Entscheidung der Person | Angenommen, hinter Schalter | 2026-12-09 |
| [0137](0137-zusammenhaenge-zusammenfassen.md) | Werte im Gleichschritt und errechnete Werte als ein Befund, Aussagen in Alltagssprache | Angenommen | 2026-12-09 |
| [0138](0138-ki-beachtet-kalender.md) | Die KI beachtet Kalender und Sport-Blocker bei Vorschlägen | Angenommen | 2026-12-09 |
| [0139](0139-plan-in-todoist-habitify.md) | Aufgaben des Plans in Todoist und Habitify, in beide Richtungen | Angenommen | 2026-12-09 |
| [0140](0140-kalender-schreiben.md) | Einträge in Google und Outlook schreiben, auf Wunsch der Person | Angenommen | 2026-12-09 |
| [0141](0141-grenzen-der-verwaltung.md) | Grenzen der Verwaltung | Angenommen | 2026-12-09 |
| [0142](0142-kontoarten-unveraenderlich.md) | Kontoarten sind unveränderlich | Angenommen | 2026-12-09 |
| [0143](0143-bausteine-verwalten.md) | Bausteine und Themen verwalten | Angenommen | 2026-12-09 |
| [0144](0144-themen-bausteine-medizinische-module.md) | Themen und Bausteine wie Plugins, medizinische Bausteine, freier Assistent | Angenommen | 2026-12-09 |
| [0145](0145-medizinische-funktionen-schalten.md) | Medizinische Funktionen zentral und einzeln schalten, Gruppen von Personen | Angenommen | 2026-12-09 |
| [0146](0146-testgruppen-wartung-ankuendigungen.md) | Bausteine und Themen für Testgruppen, Wartungsmodus, Ankündigungen | Angenommen | 2026-12-10 |
| [0147](0147-support-kennwort-link.md) | Support-Rollen senden einen Link für ein neues Kennwort | Angenommen | 2026-12-10 |
| [0148](0148-protokolle.md) | Protokolle – Audit-Log und Betriebsprotokoll | Angenommen | 2026-12-10 |
| [0149](0149-nachrichten-benachrichtigungen.md) | Nachrichten zwischen Person und Fachperson, Benachrichtigungseinstellungen | Angenommen | 2026-12-10 |
| [0150](0150-rollenkonzept-v2.md) | Rollenkonzept v2 – Eigentümer, Rechte nach Bereichen, Rollen gehören dem Release | Angenommen | 2026-12-10 |
| [0151](0151-verwaltung-ergaenzt.md) | Verwaltung ergänzt – Systemzustand, Notbremse für Datenquellen, Mails, Datenschutz, Vermerke, Rollen auf Zeit | Angenommen | 2026-12-10 |
| [0152](0152-navigation-und-seitenmuster-der-verwaltung.md) | Navigation und Seitenmuster der Verwaltung | Angenommen | 2026-12-10 |
| [0153](0153-teilen-nur-mit-fachleuten-angehoerigenkonto.md) | Teilen ohne Vergleich – Konten für Fachleute und pflegende Angehörige, kurze Links für das Umfeld | Angenommen | 2026-12-10 |
| [0154](0154-zwei-rollen-hinter-einer-anmeldung.md) | Zwei Rollen hinter einer Anmeldung – eigener Bereich und Pflege von Angehörigen | Angenommen | 2026-12-10 |
| [0155](0155-assistent-liest-analyseergebnisse.md) | Der Assistent liest kindlys Analyse-Ergebnisse, nur zu freigegebenen Werten | Angenommen | 2026-12-10 |
| [0156](0156-belegte-zusammenhaenge-in-den-analysen.md) | Zusammenhänge, die Studien belegen, in den Analysen | Angenommen | 2026-12-10 |
| [0157](0157-fachansichten-je-rolle.md) | Fachansichten je Rolle | Angenommen | 2026-12-11 |
| [0158](0158-zweiter-faktor-fuer-fachkonten.md) | Zweiter Faktor für Fachkonten | Angenommen | 2026-12-11 |
| [0159](0159-apple-health-export.md) | Apple Health über die Exportdatei | Angenommen | 2026-12-11 |
| [0160](0160-upload-in-teilen.md) | Große Uploads in Teilen | Angenommen | 2026-12-11 |
| [0161](0161-nachtverlauf-cpap-und-uhr.md) | Nachtverlauf von CPAP und Uhr | Angenommen | 2026-12-11 |
| [0162](0162-react-app-django-api-pwa.md) | React-App, Django als API, PWA und eine Architektur für kleine Kontexte | Angenommen, teilweise ersetzt | 2026-12-11 |
| [0163](0163-offline-mit-passkey.md) | Offline lesen und eintragen, verschlüsselt mit einem Passkey | Angenommen | 2026-12-12 |
| [0164](0164-akut-krank.md) | Akute Beschwerden – Symptome in Gruppen, Temperatur, Krankheitsphasen | Angenommen | 2026-12-12 |
| [0165](0165-analysearchitektur.md) | Analysearchitektur – geprüfte Statistik, Testfamilien aus Merkmal-Beschreibungen, neue Fragearten | Angenommen | 2026-12-12 |
| [0166](0166-eintragen-gruppen-zuletzt-status.md) | Seite Eintragen: Gruppen, Zuletzt, Status | Angenommen | 2026-12-12 |
| [0167](0167-informationsarchitektur.md) | Informationsarchitektur | Angenommen | 2026-12-12 |
| [0168](0168-hilfe-hinweise-satzteile.md) | Hilfe zur Seite, weniger Hinweise, Satzteile der Zusammenhänge | Angenommen | 2026-12-12 |
| [0169](0169-datei-quellen-anweisung-kachelhoehe.md) | Datei-Quellen von Hand, eigene Anweisung an den Assistenten, Kachelhöhe nach Breite | Angenommen | 2026-12-12 |
| [0170](0170-einstellungen-fuer-dienste-gewohnheiten.md) | Einstellungen je Dienst, Gewohnheiten vom Assistenten, Analysen für alle | Angenommen | 2026-12-12 |
| [0171](0171-anleitungen-und-eigene-apps.md) | Anleitungen beim Verbinden, eigene Apps bei Microsoft und Google | Angenommen | 2026-12-12 |
| [0172](0172-morgendliche-analyse.md) | Morgendliche Analyse und Widget „Empfehlungen“ | Angenommen | 2026-12-13 |
| [0173](0173-wetter-kalender-widgets-formulare.md) | Wetter- und Kalender-Widget; Formulare behalten Eingaben und zeigen das falsche Feld | Angenommen | 2026-12-13 |
| [0174](0174-medikament-per-barcode.md) | Medikament per Barcode oder Foto der Packung eintragen | Angenommen | 2026-12-13 |
| [0175](0175-schluessel-in-der-verwaltung.md) | Schlüssel der Dienste in der Verwaltung | Angenommen | 2026-12-13 |
| [0176](0176-assistent-rueckfragen-und-widgets.md) | Rückfragen des Assistenten, Chat-Widget und Widget des Assistenten | Angenommen | 2026-12-13 |
| [0177](0177-aufgaben-widget-titel.md) | Aufgaben-Widget mit Titeln aus gewählten Spaces | Angenommen | 2026-12-13 |
| [0178](0178-menue-selbst-ordnen.md) | Das Menü selbst ordnen | Angenommen | 2026-12-14 |
| [0179](0179-ratschlaege-kennen-die-umstaende.md) | Ratschläge kennen die Umstände | Angenommen | 2026-12-14 |
| [0180](0180-assistent-kennt-die-uebersicht.md) | Der Assistent kennt die Übersichtsseite | Angenommen | 2026-12-14 |
| [0181](0181-assistent-kennt-sich-und-kindly.md) | Der Assistent kennt sich selbst und kindly | Angenommen | 2026-12-14 |
| [0182](0182-termine-einer-empfehlung-entfernen.md) | Termine einer Empfehlung aus dem Kalender entfernen | Angenommen | 2026-12-14 |
| [0183](0183-wissen-des-assistenten-verdichten.md) | Was mit jeder Antwort mitgeht, wird verdichtet | Angenommen | 2026-12-14 |
| [0184](0184-vertrautes-geraet.md) | Vertrautes Gerät | Angenommen | 2026-12-14 |
| [0185](0185-morgenanalyse-ist-der-assistent.md) | Die Morgenanalyse ist der Assistent selbst | Angenommen | 2026-12-14 |
| [0186](0186-assistent-mit-einem-tipp.md) | Der Assistent mit einem Tipp, auf jedem Gerät | Angenommen | 2026-12-14 |
| [0187](0187-diagramme-und-denktiefe-im-chat.md) | Diagramme im Chat, Modell und Denktiefe, Vorschläge mit Abbrechen | Angenommen | 2026-12-15 |
| [0188](0188-assistent-schreibt-in-hevy.md) | Der Assistent schreibt in Hevy | Angenommen | 2026-12-16 |
| [0189](0189-kalenderrechte-des-assistenten.md) | Kalenderrechte des Assistenten und Termine „zur selben Zeit“ | Angenommen | 2026-12-16 |
| [0190](0190-rueckmeldung-nach-bestaetigung.md) | Der Assistent erfährt, was aus seinen Vorschlägen wurde, und macht nach einer Bestätigung weiter | Angenommen | 2026-12-16 |
| [0191](0191-zeitberater-und-gesundheitsberater.md) | Ein externer Zeitberater fragt kindly; kindly hat ein Veto, Ben entscheidet | Angenommen | 2026-12-16 |
| [0192](0192-assistent-volle-kalenderrechte-stopp-fotos.md) | Volle Kalenderrechte des Assistenten, Stopp und Fotos im Chat | Angenommen | 2026-12-17 |
| [0193](0193-veroeffentlichung-als-open-source.md) | Veröffentlichung als Open Source: AGPL, ohne Historie, erzeugter öffentlicher Stand | Angenommen | 2026-12-22 |
| [0194](0194-entwicklung-auf-github.md) | Entwickelt wird auf GitHub | Angenommen | 2026-12-29 |
