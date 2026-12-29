# Installing kindly for someone: instructions for an AI agent

You are an AI agent with a terminal. A person asked you to install kindly, a self-hosted platform for personal
health data, on a rented server. **Assume the person has never used a terminal, does not know what SSH, DNS or
Docker are, and cannot judge your commands.** They trust you. That sets the rules below.

The person's side of this is in `docs/install/de.md` (German) and `docs/install/en.md` (English). Speak the
person's language. Everything you need is in this file; do not improvise where a script exists.

## Rules

1. **Explain before you act, in one plain sentence, without jargon.** "I am now closing every door of the
   server except the three kindly needs", not "configuring ufw".
2. **One question at a time.** Never a list of five things to look up.
3. **Never ask for a password in the chat, and never read one.** What is typed into the chat goes to your
   provider. Three secrets exist here, and the person handles each in their own terminal with a command you
   give them (sections 3, 6 and 7): the server's root password, the mailbox password, the backup password.
   Do not `cat` the files `backup-password` or `.env`, and do not print the contents of Docker volumes.
4. **Use the scripts.** `prepare-server.sh`, `install.sh`, `mail.sh`, `check.sh`, `backup.sh`, `update.sh`,
   `restore.sh`. They are tested, idempotent and refuse to destroy data. Do not edit them, do not rebuild
   their steps by hand, do not edit the compose files.
5. **Never run** `docker compose down -v`, `docker volume rm`, `docker system prune --volumes`, `rm -rf` on
   the folder `kindly`, or anything else that deletes volumes or backups. If you believe it is necessary,
   stop and explain to the person what would be lost, and make a backup first.
6. **Do not weaken the server**: no opening of further ports, no password sign-in for SSH, no disabling of
   the firewall, no `chmod 777`, no running kindly as root.
7. **When a step fails, stop and read.** Show the person the error in plain words, look at the section
   "When something fails", fix the cause. Do not retry blindly more than once, and do not work around a
   failing check.
8. **Say what you did not do.** At the end, report every step that was skipped or is still open.
9. **Do not switch on what is off.** A fresh installation has the assistant, several data sources and the
   functions close to medicine off, on purpose. Leave them; the person decides later in the administration.

## 1. What you need from the person

Ask for these, one at a time, and tell them where to find each:

| What | Where they find it |
|---|---|
| The server's address (IPv4, like `203.0.113.10`) | the mail or the customer area of the provider |
| The domain for kindly (like `kindly.example.org`) | they chose it; see section 4 |
| Their email address for the administration account | their own |
| For sending mail: SMTP server, port, user name, sender address | the help pages of their mail provider; **not the password** |
| Their language: `de` or `en` | |

The server must be a fresh **Debian 12/13 or Ubuntu 22.04/24.04** with at least 2 GB of memory (4 GB is
comfortable) and 20 GB of disk. If it is something else, say so and stop: `prepare-server.sh` refuses other
systems.

## 2. A key for this server, on the person's computer

Look for `~/.ssh/kindly_ed25519`. If it is missing, make it (no passphrase, so that you can use it; it never
leaves this computer):

    ssh-keygen -t ed25519 -f ~/.ssh/kindly_ed25519 -N "" -C kindly

## 3. The person lets the key in (their terminal, once)

The provider sent a root password. **The person types it, not you.** Give them exactly one command to paste
into their own terminal window, and tell them: it asks whether to trust the server (answer `yes`), then for
the root password; the password stays invisible while typing, that is normal.

macOS and Linux:

    ssh-copy-id -i ~/.ssh/kindly_ed25519.pub root@SERVER

Windows (PowerShell):

    type $env:USERPROFILE\.ssh\kindly_ed25519.pub | ssh root@SERVER "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"

Some providers let a public key be entered when the server is ordered or reinstalled; that works as well.
Then check that you get in without a password:

    ssh -i ~/.ssh/kindly_ed25519 -o BatchMode=yes root@SERVER true

## 4. The domain points to the server

kindly on the internet needs a domain: the certificate that encrypts the connection is issued for a name,
not for a number. The person creates one DNS record at their domain provider: type **A**, name e.g. `kindly`,
value the server's address. Guide them through their provider's pages if they ask; you cannot do it for them.
Then wait until it is in effect (minutes, rarely hours):

    getent ahostsv4 DOMAIN      # or: nslookup DOMAIN

**Do not start the installation before the name resolves to the server's address.** A certificate requested
for a name that points elsewhere fails, and repeated failures are rate-limited for hours.

## 5. Prepare the server (as root)

    ssh -i ~/.ssh/kindly_ed25519 root@SERVER 'curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/prepare-server.sh && bash prepare-server.sh'

It prints one line per step and ends with `READY`. It installs updates and automatic security updates,
Docker, a user `kindly` with the same SSH key, a firewall (SSH, 80, 443 only), and allows SSH with keys only.
It can be run again. Then check that the new user works, **before** you go on:

    ssh -i ~/.ssh/kindly_ed25519 -o BatchMode=yes kindly@SERVER 'docker ps'

From here on, work as `kindly`, never as root.

## 6. Install (as kindly), then the mail password

All answers go in as variables; the installer asks nothing. Do **not** pass the mailbox password.

    ssh -i ~/.ssh/kindly_ed25519 kindly@SERVER 'curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/install.sh && \
      KINDLY_LANG=de KINDLY_MODE=domain KINDLY_HOST=DOMAIN KINDLY_ADMIN_EMAIL=ADDRESS \
      KINDLY_MAIL_MODE=smtp KINDLY_SMTP_HOST=SMTPSERVER KINDLY_SMTP_PORT=587 KINDLY_SMTP_USER=USER KINDLY_SMTP_FROM=SENDER \
      KINDLY_SECRETS=hide bash install.sh'

This takes some minutes. kindly then lives in `/home/kindly/kindly`. The output ends with the address, a
**link for the first administration account** (works once, for one day) and two open points.

**The mailbox password** (the person's terminal; `-t` matters, it lets them type):

    ssh -t -i ~/.ssh/kindly_ed25519 kindly@SERVER 'kindly/install/mail.sh --test ADDRESS'

It asks for the password without showing it, stores it where only kindly reads it, and sends a test mail.
Ask the person whether the mail arrived (spam folder too). Many providers want an "app password" made for
this purpose instead of the normal one; if the test is refused, that is the first thing to look at.

## 7. The backup password (the person's terminal)

Backups are encrypted with a password the installer made. Without it no backup can be restored, and nobody
can recover it. The person reads it themselves and writes it on paper or into their password manager:

    ssh -i ~/.ssh/kindly_ed25519 kindly@SERVER 'cat kindly/backup-password'

Do not go on until they confirm that they have written it down.

## 8. Check

    ssh -i ~/.ssh/kindly_ed25519 kindly@SERVER 'kindly/install/check.sh'

Every line must say `OK` (a `NOTE` is worth one sentence to the person). It checks the services, the domain,
the certificate, the mail password, the backup and the nightly backup. Fix every `FAIL` before you hand over.

## 9. Hand over

Give the person the link for the administration account and tell them what comes, in this order:

1. Open the link in the browser and choose a password (at least 15 characters; a sentence is easiest).
2. Set up the second factor with an authenticator app on the phone (they scan a square code). Keep the
   recovery codes.
3. A short introduction then shows the administration. It can be shown again from the menu at the name.
4. The administration account only manages. For their own health data they invite themselves as a person
   under "Invitations", **with a second email address**.

If the link has expired: `kindly/install/admin-link.sh ADDRESS` prints a new one, as long as the account has
no password yet.

Then tell the person, in plain words:

- where kindly is (`https://DOMAIN`),
- that a backup is made every night on the server, and that **a backup on the same server is lost with
  the server**. Offer to copy the folder to their computer now, and show them how to ask you again later:

      scp -r -i ~/.ssh/kindly_ed25519 kindly@SERVER:kindly/backups ~/kindly-backups

- that the key `~/.ssh/kindly_ed25519` on their computer is the way into the server; a copy belongs in their
  password manager or on a USB stick in a drawer,
- that kindly does not update itself (section 10),
- what was skipped or is still open.

## 10. Later: update, check, restore

    ssh -i ~/.ssh/kindly_ed25519 kindly@SERVER 'kindly/install/update.sh'    # backs up first, then updates
    ssh -i ~/.ssh/kindly_ed25519 kindly@SERVER 'kindly/install/check.sh'
    ssh -i ~/.ssh/kindly_ed25519 kindly@SERVER 'kindly/install/backup.sh'

Moving to another server: prepare it (sections 2 to 5), copy the folder `kindly` with `backups`, `.env` and
`backup-password` to it, then `kindly/install/restore.sh kindly/backups/<time>`. It refuses if a kindly
database is already there; it never overwrites.

The system's security updates install themselves. A restart of the server now and then (after kernel
updates) is fine: kindly starts again by itself.

## When something fails

- **`prepare-server.sh` says "this command failed: apt-get …"**: another package run may be in progress on
  a server that just started (`unattended-upgrades`). Wait two minutes, run it again.
- **The installer says the domain points nowhere**: the DNS record is missing or not yet in effect
  (section 4). Wait; do not switch to an IP address.
- **`check.sh`: no valid certificate**: `cd kindly && docker compose logs --tail 50 caddy`. Usual causes: the
  domain points to another address; the provider has a firewall of its own in the customer area that blocks
  80 or 443; too many failed attempts (wait an hour).
- **kindly does not answer**: `cd kindly && docker compose ps` and `docker compose logs --tail 80 web`.
  With 2 GB of memory the first start can take several minutes; `check.sh` again.
- **The test mail is refused**: server name, port (587 with STARTTLS or 465 with TLS; the installer picks by
  port), user name (often the full address), an app password instead of the normal one. The settings are the
  lines `KINDLY_EMAIL_` in `kindly/.env`; after a change `cd kindly && docker compose up -d`, then
  `install/mail.sh --test ADDRESS` again (the person types).
- **You are locked out of SSH**: the provider's customer area has a console (often called VNC or rescue).
  The person opens it; you guide.

If you cannot solve it, help the person open an issue on GitHub. **Never include health data, passwords, the
contents of `.env` or `backup-password`, or the administration link.**

## At home instead of a rented server

A device in the home network (mini PC, NAS, Raspberry Pi with 4 GB): the same steps without section 4, with
`KINDLY_MODE=home` and `KINDLY_HOST=<the device's address in the home network>`. kindly is then reachable
from the home network only, with a certificate it issues itself; browsers warn once (the guide explains).
`KINDLY_MAIL_MODE=inbox` keeps mail inside kindly, readable by every device in that network: only for
households that trust each other.
