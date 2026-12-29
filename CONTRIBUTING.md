# Contributing to kindly

Thank you for wanting to help. kindly is a platform for personal health and fitness data that people run
themselves. It is written for people, not for experts: please keep that in mind in everything you add.

## Before you start

- **Never use real data.** No real health data, names, passwords or keys in code, tests, issues, screenshots
  or logs. Tests use invented data only.
- **Ask first for larger changes.** Open an issue and describe what you want to change and why. Decisions
  about the architecture are written down as short records in `docs/adr/` (in German).
- **Dependencies:** only with a reason, and only under a permissive licence (MIT, BSD, Apache-2.0, MPL-2.0,
  PSF, LGPL). No GPL or AGPL dependencies, although kindly itself is AGPL: the maintainers want to stay able
  to change kindly's own licence.

## How the project is built

- **Server:** Django under `src/`, one app per subject. Each folder has a short `CLAUDE.md` that says where to
  start and which rules hold there. Read it first.
- **Interface:** a React app under `frontend/`; rules in `frontend/CLAUDE.md`.
- **Contract:** `shared/openapi.json` and `shared/routes.json` are generated from the code and compared by a
  test.
- **Languages:** code, identifiers and commit messages in English. Texts of the interface are translatable;
  German exists, English is being worked on. Architecture records are in German.

## Running it and the tests

    docker compose up -d --build          # the development stack on https://localhost
    docker compose run --rm --build test  # all server tests
    cd frontend && npm ci && npm run check   # the interface: types, style, tests

Style is checked by tests: Ruff for Python, Biome for TypeScript. Never format by hand.

## Pull requests

- Small and about one thing. Say what it changes for the person using kindly.
- With tests. A change in behaviour without a test is not finished.
- By sending a pull request you agree that your contribution is licensed under the AGPL-3.0-or-later, like
  the rest of kindly.

- **How it gets in:** this repository receives one commit per version from the maintainers' own repository. An
  accepted pull request is taken over there, with your name in the commit, and appears here with the next
  version; the pull request is then closed, not merged. That is no refusal.

## Conduct

The [code of conduct](CODE_OF_CONDUCT.md) holds everywhere in this project.
