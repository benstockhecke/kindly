# Security

kindly holds health data. A security problem here can hurt people, so please report it privately.

## How to report

- Use **"Report a vulnerability"** under the *Security* tab of this repository (GitHub's private reporting).
  Only the maintainers can read it.

Please do **not** open a public issue for a security problem, and never put real health data, passwords or
keys into a report. A description, the version and the steps to reproduce it are enough.

## What to expect

- An answer within seven days.
- A fix or a plan for it, and a note in the release that closes it. You are named if you wish.
- kindly is run by volunteers. There is no bug bounty.

## Which versions get fixes

Only the newest release. Updating is one command (`install/update.sh`), which makes a backup first.

## For people who run kindly

- Keep it up to date. kindly does not look for updates by itself, because it sends nothing to anyone (no
  telemetry). Watch the releases of this repository (*Watch → Custom → Releases*).
- Run it behind HTTPS only; the installer sets that up.
- Every administration account needs a second factor. Do not share accounts.
