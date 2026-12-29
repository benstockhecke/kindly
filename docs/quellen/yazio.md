# Quelle: YAZIO (Ernährungstagebuch)

Stand: 2026-12-06. Entscheidung: Weg A, inoffizielle App-Schnittstelle mit ausdrücklicher Einwilligung, wie bei fddb (ADR-0038).

## Was es gibt

- **Keine offizielle Schnittstelle.** Die App spricht mit `https://yzapi.yazio.com`, undokumentiert.
- **Export:**
  - In der App gab es einen CSV-Export des Tagebuchs per Mail. Ob es ihn noch gibt, ist unklar, Quellen von 2026 widersprechen sich, teils heißt es „nur PDF mit Pro“.
  - Daneben gibt es den Datenexport nach DSGVO, Format unbekannt.
- **Community-Projekte**, die die Schnittstelle nachgebaut haben. Wir übernehmen nur Fakten über das Protokoll, keinen Code:

  | Projekt | Lizenz | Letzte Änderung | Inhalt |
  |---|---|---|---|
  | [saganos/yazio_public_api](https://github.com/saganos/yazio_public_api) | MIT | 06/2026 | Swagger für v15, Beispiele (`examples/login.js`) |
  | [juriadams/yazio](https://github.com/juriadams/yazio) | keine angegeben | 10/2026 | TypeScript-Client, laut Commit „v20 API“ |
  | [aleksandr-bogdanov/yazio-exporter](https://github.com/aleksandr-bogdanov/yazio-exporter) | MIT | 02/2026 (Code) | Python-Exporter für v15 |
  | [fliptheweb/yazio-mcp](https://github.com/fliptheweb/yazio-mcp) | MIT | 11/2026 | MCP-Server, Endpunkte teils v16, User-Agent je Version |

## Protokoll laut diesen Quellen (ungeprüft)

- **Anmeldung:** `POST /v15/oauth/token`.
  - Felder: `client_id`, `client_secret`, `username`, `password`, `grant_type=password`.
  - Erneuern mit `grant_type=refresh_token`.
  - Antwort: `access_token`, `refresh_token`, `expires_in` (z. B. 2 Tage).
  - Aufrufe mit `Authorization: Bearer …`.
  - `client_id`/`client_secret` sind die festen Kennungen der YAZIO-App, keine persönlichen. Sie stehen in den Projekten oben.
  - **Widerspruch:** Formular- oder JSON-Kodierung.
- **Tagebuch:** `GET /user/consumed-items?date=YYYY-MM-DD`.
  - Entweder `{products, recipe_portions, simple_products}` oder eine Liste.
  - Einträge mit `daytime` (breakfast, lunch, dinner, snack), `product_id`, `amount` (Gramm?), `serving`, `serving_quantity`.
- **Produkt:** `GET /products/{id}`.
  - `nutrients` mit Schlüsseln wie `energy.energy`, `nutrient.protein`, `nutrient.fat`, `nutrient.carb`, dazu Vitamine und Mineralstoffe.
  - **Widerspruch:** Angabe pro Gramm oder pro 100 g.
- **Weitere Endpunkte:** `/user` (Einheiten, Zeitzone), `/user/widgets/daily-summary`, `/user/goals/unmodified`, `/user/water-intake`, `/user/exercises`, `/user/bodyvalues/weight/last`.
- **Versionen:** v15 (zwei Quellen), v16 und v20 (nur in Commit-Titeln). Vielleicht ist es je Endpunkt verschieden.

## Strukturtest

Im eigenen Terminal ausführen:

```sh
docker compose exec worker python manage.py probe_yazio
```

- **Eingabe:** E-Mail, Passwort sowie `client_id` und `client_secret` der App, alles verdeckt.
- **Ausgabe:** Statuscodes je Version, Feldnamen, Arten der Werte, Anzahlen sowie Einheiten und Zeitzone.
- **Nie in der Ausgabe:** Lebensmittel, Mengen, Gewichte, Daten von Einträgen. Das prüft `tests/test_yazio.py`.

### Ergebnis des ersten Laufs (2026-12-06)

- **Anmeldung:** `POST /v15/oauth/token` als **Formular** liefert HTTP 200. Das Token gilt 172800 s (2 Tage). Das Erneuern per Refresh-Token funktioniert.
- **Versionen:** Alle geprüften Endpunkte antworten unter v15, v16 und v20 mit demselben Status. Wir nehmen v15, weil es am besten beschrieben ist.
- **Profil `/user`:** Es enthält Einheiten (`unit_energy`, `unit_mass`, `unit_length`, `unit_serving`, `unit_glucose`) und `timezone_offset` in Minuten, aber keine IANA-Zeitzone. Daneben stehen Name, E-Mail, Geburtsdatum, Größe und Startgewicht. Davon übernehmen wir nichts, außer was zum Umrechnen nötig ist.
- **Tagebuch:** Es ist ein Objekt `{products, recipe_portions, simple_products}` aus drei Listen. Der **Aufbau der Einträge** ergab sich erst mit einzelnen Testeinträgen.
- **Tageszusammenfassung `/user/widgets/daily-summary`:** Sie enthält Energie und Makronährstoffe je Mahlzeit (`meals.<breakfast|lunch|dinner|snack>.nutrients`), dazu `steps`, `water_intake`, `activity_energy`, Ziele und Einheiten.
- **Ziele `/user/goals/unmodified`:** Schritte, Gewicht, Energie, Kohlenhydrate, Fett, Eiweiß und Wasser.
- **Wasser `/user/water-intake`:** `water_intake` als Zahl.
- **Bewegung `/user/exercises`:** zwei Listen, `training` und `custom_training`; ohne Einträge geprüft.
- **Gewicht `/user/bodyvalues/weight/last`:** `date` ohne Zeitzone, `value`, `id`, `source`, `gateway`, `external_id`.
- **Andere Körperwerte** (`body_fat`, `waist`, `blood_pressure`, `glucose`) mit `/last` liefern HTTP 400. Vermutlich gibt es keine Werte, oder der Endpunkt braucht einen Zeitraum.

### Zweiter Lauf mit Testeinträgen (2026-12-06)

Der erste Lauf hatte den heutigen Tag ausgelassen, ein Fehler im Strukturtest, inzwischen behoben.

- **Produkt-Eintrag:** `id`, `date` (Ortszeit ohne Zone), `daytime`, `product_id`, `amount` (Zahl in der Grundeinheit), `serving`, `serving_quantity`, `type`.
- **Schnelleintrag (`simple_products`):** `id`, `date`, `daytime`, `name`, `is_ai_generated`, `type` und `nutrients` mit absoluten Werten (`energy.energy`, `nutrient.carb`, `nutrient.fat`, `nutrient.protein`).
- **Produkt `/products/<id>`:** `name`, `base_unit` (hier `g`), `category`, `servings[]` (`serving`, `amount`) und `nutrients` mit Energie, Makros, Zucker, Ballaststoffen, Fettsäuren, Natrium, Mineralstoffen und Vitaminen. Die Energie lag unter 10, die Werte gelten also **pro Gramm**.
- **Mahlzeiten (`daytime`):** `breakfast`, `lunch`, `dinner`, `snack`.
- **Rezeptportionen:** nicht geprüft; der Aufbau ist weiter offen.

Umgesetzt in ADR-0080.
