# kindly – how this project works

kindly is a platform for personal health and fitness data that people run themselves. This file is for
people and coding assistants working on the code.

- Architecture decisions: [docs/adr/](docs/adr/) (German). The current shape: ADR-0162.
- Installing kindly: [docs/install/](docs/install/). Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).

## Architecture in short

- **Server:** Django under `src/`, one app per subject, layers checked by a test (ADR-0098).
- **Interface:** a React app under `frontend/`. Rules: [frontend/CLAUDE.md](frontend/CLAUDE.md).
- **Contract:** `shared/openapi.json` and `shared/routes.json`, generated from the code, compared by a test.
- **Context files:** every folder that is worked on has a short `CLAUDE.md`. Read it first, then the code.
- **Style:** Ruff for Python, Biome for TypeScript. Never format by hand.

## Conventions

- Code, identifiers, commit messages: English. Architecture records: German. Interface texts: translatable.
- Dependencies only under permissive licences (MIT, BSD, Apache-2.0, MPL-2.0, PostgreSQL, PSF, LGPL). No GPL
  or AGPL dependencies. No larger verbatim copies of other people's code.
- Commit lock files. Tests with pytest.
- Times: UTC plus the IANA time zone at the time of measurement.

## Data and secrets – strict

- **Invented test data only.** No real health data, passwords or keys in the repository, prompts, tests or logs.
- Secrets only through environment variables or secret files that are in `.gitignore`.
- Logs without health data and without tokens.
