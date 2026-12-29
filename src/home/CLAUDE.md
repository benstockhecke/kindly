# Startseite (`home`)

Widgets auf einem Raster, das die Person anordnet (ADR-0024). Schicht „composition“: darf die Fach-Apps importieren.

## Einstieg

- `widgets.py`: die Arten (`KINDS`, `PRO_KINDS`), Größen, Prüfen und Reparieren einer Anordnung.
- `views.py`: `home` gibt die Hülle der App aus; `collect()` sammelt, was die Widgets teilen; `BUILDERS` baut je Art den Inhalt; `place`, `put`, `configure`, `enter` ändern die Seite (von der API und den alten Formularen genutzt). `_pro_home`: die Startseite der Fachkonten, noch vom Server gebaut.
- `api.py`: die API der App (ADR-0162): `GET /home/start`, Anordnen, Hinzufügen, Einstellungen, Schnelleintrag.
- `hubs.py`: „Eintragen“ (ADR-0166: `GROUPS`, `ENTRIES` mit Gruppe und Schlüssel, `entry_hub`) und die Themenseiten. `usage.py`: „Zuletzt“ und Status „heute“ aus den eigenen Einträgen, eine Abfrage über die Rohdaten. `news.py`: „Neu in …“.

## Regeln

- **Die persönliche Startseite ist die der App** (`frontend/src/features/home`). `templates/home/` und `static/js/home.js` dienen nur noch der Startseite der Fachkonten.
- **Aussagen an einer Stelle:** Bewertungen kommen aus `health.assess` und gehen als fertiger Text über die API. Roh kommt nur, was die App zeichnet.
- **Tests** lesen die Startseite über `conftest.start_page(client)` (Hülle plus Daten der API) oder direkt über die API.

## Prüfen

```
docker --context kindly-dev compose run --rm -T test pytest -q -p no:cacheprovider tests/test_home_api.py tests/test_home.py
```
