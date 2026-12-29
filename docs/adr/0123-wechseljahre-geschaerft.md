# ADR-0123: Wechseljahre geschärft (Zielgruppe Z1)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z1

## Kontext

Das Thema `menopause` gibt es seit ADR-0062. Für die Beta als Zielgruppe fehlten drei Dinge:
- ein Bogen für die Gynäkologie;
- Krafttraining als Angebot im Plan;
- ein Einstieg für Frauen ohne Uhr: Tagebuch zuerst.

## Entscheidung

- **Bogen „Gynäkologie“** (Bogenart aus ADR-0122):
  - Hitzewallungen, Nachtschweiß und Blutungen aus dem Wechseljahre-Abschnitt;
  - Schlaf, Stimmung, MRS, Blutdruck und Gewicht als Werte;
  - MRS und PHQ-9 als Fragebögen, dazu Medikamente und Laborwerte;
  - Zeitraum 90 Tage.
- **Krafttraining als Vorschlag:**
  - Auf der Wechseljahre-Seite (Reiter „Herz & Stimmung“) legt ein Knopf zwei wöchentliche Einträge (Dienstag und Freitag, 18:00–18:45) als **Vorschlag** in den Wochenplan.
  - Sie warten wie Vorschläge von Fachleuten auf „Annehmen“ oder „Ablehnen“. Es gibt keine Erinnerung und keinen Zähler.
  - Ein Thema schlägt dasselbe nur einmal vor. Die Markierung liegt verschlüsselt im Eintrag.
  - Dafür gibt es die neue Herkunft `topic` („kindly, aus deinem Thema“), im gemeinsamen Vokabular der Vorschläge (`core.suggestions`, DA-27). Die Datenbankprüfung ist erweitert.
- **Tagebuch zuerst:**
  - Themen haben ein Feld `daily` mit ihrem Eintrag des Tages. Er steht als erster Knopf im Startseiten-Element „Heute“, vor Kalender und Tagebuch.
  - Für die Wechseljahre ist das „Hitzewallungen heute“.
  - Geprüft mit der Persona Petra (Mitte 50, ohne Uhr) bei 390 px auf dev.

## Alternativen

- **Krafttraining fest in den Plan schreiben:** verworfen. Das wäre eine Pflicht und kein Angebot.
- **Ein eigenes Startseiten-Element je Thema:** verworfen. Das macht mehr Teile auf der Startseite; der Knopf in „Heute“ genügt.

## Konsequenzen

- Weitere Themen bekommen ihren Tageseintrag über `daily`: Kopfschmerz, Alkohol, Energie, Rauchstopp.
- Die Herkunft `topic` steht auch dem Behandlungsplan zur Verfügung. Dort wird sie bisher nicht benutzt.

## Regulatorik

- **Zweckbestimmung:** unverändert. Der Krafttraining-Vorschlag beruht auf einer allgemeinen Empfehlung der International Menopause Society. Er ist nicht aus den Daten der Person abgeleitet und keine Therapie.
- **Medizinprodukt:** grün.
- **Neue Empfänger:** keine. Der Bogen geht nur dorthin, wohin die Person ihn gibt.
- **DSFA und Verzeichnis:** keine Änderung.
