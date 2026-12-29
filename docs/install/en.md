# Installing kindly

This guide assumes **no prior knowledge**. You do not need to know what a server is, and you do not need to
understand commands. At the end kindly runs on a server that is yours, and you have your first account.

*Deutsch: [de.md](de.md)*

## Which way do you take?

| | **A: Rented server, with an AI assistant** | **B: At home** | **C: By hand** |
|---|---|---|---|
| For whom | for almost everybody | if a device in your home is always on anyway | if you know Linux |
| Reachable | from anywhere | in your own Wi-Fi only | as you like |
| Cost | server from about 5 € a month, domain about 1 € a month | electricity | as A or B |
| Your work | about two hours, mostly waiting and writing things down | about an hour | about an hour |

**If you are unsure, take way A.** An AI assistant does the technical work, and you do only what nobody may
do for you: pay, type passwords, create your account. The prices are rough values; they change.

---

# Way A: Rented server, with an AI assistant

## A1. Five words you need

- **Server:** a computer in a data centre that is always on. You rent it by the month. The small, cheap
  kind is called "virtual server" or "VPS".
- **Domain:** the name under which kindly is reached in the browser, for example `kindly.my-name.org`.
- **Terminal:** a window on your computer into which commands are typed as text. On a Mac the program is
  called "Terminal", on Windows "PowerShell" or "Terminal". You need it only to paste single lines.
- **AI assistant (agent):** an AI program that does not only answer but can run commands on your computer
  itself. That is the difference from an ordinary chat window.
- **Second factor:** a six-digit code from an app on your phone that you enter in addition to the password.

## A2. What you get ready

- [ ] a computer (Windows, Mac or Linux),
- [ ] your phone with an **authenticator app** (for example Aegis, 2FAS, or the one of your password manager),
- [ ] **two email addresses**: one for the administration account, a second for your own account with your
      health data (section 2 below says why),
- [ ] a **password manager**, or pen and paper. You will write down three things that nobody can recover
      for you,
- [ ] a means of payment for server and domain.

## A3. Rent a server

Any provider that rents virtual servers will do. netcup serves as the example here; elsewhere things have
similar names.

1. Choose the **smallest virtual server with at least 4 GB of memory** (2 GB will do at a pinch) and at
   least 20 GB of disk. Location: best in your country or in the EU.
2. When an **operating system** is chosen, with the order or after it: take **Debian 13** (or Debian 12,
   Ubuntu 24.04). No "additional software", no "control panel".
3. After the order you get a mail with two things you need:
   - the server's **IP address** (four numbers with dots, for example `203.0.113.10`),
   - the **root password**. It is the master key to the server. **Give it to nobody, not to the AI
     assistant either.** Later you type it yourself, one single time.

## A4. Get a domain and point it to the server

1. Order a domain, most easily at the same provider. The name does not matter; you should like it.
2. In the customer area the domain has a section **"DNS"**. Create a record there:

   | Field | Value |
   |---|---|
   | Type | `A` |
   | Name (also "Host") | `kindly` |
   | Value (also "Target", "Destination") | your server's IP address |

   Your kindly will then be called `kindly.your-domain.org`.
3. Save. Until the record is in effect everywhere, minutes pass, rarely a few hours. The assistant checks
   that itself later.

If you cannot find the place: ask your AI assistant, it explains your provider's pages to you. You have to
create the record yourself, because it has no access to your customer account.

## A5. A mailbox for sending

kindly sends invitations and links to reset a password by mail. For that it needs a mailbox through which
it may send. Take one you have already, or create a new one (many domain packages include one).

Look for "SMTP" in the help pages of your mail provider and note:

- the **outgoing mail server** (for example `smtp.example.org`),
- the **port** (mostly `587`),
- the **user name** (mostly the email address),
- the **password**. Many providers want an "app password" for this, which you create in the customer area
  of the mail provider. Take that if there is one: you can revoke it on its own later.

You enter the password yourself later, not to the assistant.

## A6. Set up the AI assistant

You need an AI assistant that can **run commands** on your computer. Such programs are called "agent" or
"coding agent"; examples are Claude Code, Codex CLI or Gemini CLI. Install one by its maker's guide. Most
cost a subscription or are paid by use; an installation of kindly needs little of that.

An ordinary chat window in the browser is not enough, because it can run nothing. If that is all you have,
you can still use it: show it the file [`install/AGENT.md`](../../install/AGENT.md), have it give you each
command, and paste it into the terminal yourself.

**How to deal with the assistant:**

- It asks before it runs something. As long as it follows this guide, you can agree.
- **Never type a password into the conversation.** Everything you write there goes to the assistant's maker.
  For passwords it gives you a line that you run in the terminal yourself.
- **Say no and ask**, if it wants to delete something and `volume`, `down -v`, `prune` or `rm -rf` appears.
  That is where your data is.
- If you do not understand something, ask: "Explain that as if I had never set up a computer." You may say
  that as often as you like.

## A7. The request

Start the assistant and paste this text. Replace the four places in angle brackets first.

```text
Please install kindly on my rented server. I have no technical experience.

First read these instructions for you and follow them exactly:
https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md

My details:
- IP address of the server: <203.0.113.10>
- Domain for kindly: <kindly.my-domain.org>
- My email address for the administration account: <me@example.org>
- Language: English
- Mailbox for sending: server <smtp.example.org>, port 587, user name <me@example.org>

Explain every step to me in one simple sentence before you do it. Ask me only one question at a time.
Never ask me for a password; give me the command that I type myself instead.
```

## A8. What happens now

The assistant works for about half an hour. Most of it it does alone. **Four times it is your turn:**

| When | What you do |
|---|---|
| At the start | You paste **one line** into your terminal and type the **root password** from your provider's mail. Nothing appears while you type, no asterisks either. That is normal. Before that the terminal asks whether you trust the server: answer `yes`. |
| After the installation | You paste one line into the terminal and type the **password of the mailbox**. kindly then sends you a test mail. |
| After that | You paste one line into the terminal. It shows the **backup password**. **Write it down.** Without it no backup can be restored, and nobody can get it back for you. |
| At the end | The assistant gives you a **link**. With it you create your administration account (next section). The link is valid for one day and works once. |

What the assistant does in that time, in ordinary words: it brings the server up to date and switches on
automatic security updates. It closes every way in except the three kindly needs. It sets the access so
that one gets in only with a key that lies on your computer, and no longer with a password. It installs
kindly, gets a certificate for the encrypted connection and sets up a backup for every night. At the end it
checks everything.

**Three things you have written down at the end:**

1. the **backup password**,
2. the **address** of your kindly (`https://kindly.your-domain.org`),
3. where the **key to the server** is: the file `kindly_ed25519` in the folder `.ssh` in your user folder.
   Copy it into your password manager or onto a USB stick. If your computer is lost, you otherwise get back
   onto the server only through your provider's customer area.

Go on with **"1. Your administration account"**.

---

# After the installation (all ways)

The pictures show kindly's interface, which is German for now.

## 1. Your administration account

Open the link you got at the end of the installation in the browser.

**Choose a password.** At least 15 characters. A whole sentence is easiest to remember.

![The page "Create account" with the field for the new password](img/admin-set-password.png)

**Set up the second factor.** Open the authenticator app on your phone, choose "Add" or the plus there and
hold the camera at the black-and-white square. The app then shows a six-digit code; type it in below.
kindly then shows **recovery codes**: write them down. With them you get in when the phone is gone.

![The page "Activate authenticator app" with the square to scan](img/admin-second-factor.png)

**The introduction.** You are now in the administration. A short introduction shows you the most important
places. You can call it up again at any time: in the menu at your name at the top right, under "Show the
introduction".

![The administration with the first step of the introduction](img/admin-tour-start.png)

## 2. Invite yourself and others

**The administration account only manages.** It has no health data of its own and does not see those of
the others. For your own data you invite yourself as a person, **with your second email address**. That
keeps apart who manages and whose data it is.

In the administration go to **"Invitations"** and then **"Invite someone"**. Enter the email address. The
person gets a mail with a link.

![The page "Invitations" in the administration](img/admin-invitations.png)

## 3. Your own account

Open the link from the invitation mail. Best in another browser or in a private window, so that you are
not still signed in as the administration.

1. Choose a password, as above.
2. **Consent.** kindly stores health data only with your express consent.

   ![The page "Your consent"](img/person-consent.png)

3. **Choose topics.** Pick what you want to use kindly for. That can be changed at any time.

   ![The choice of topics at the first start](img/person-welcome.png)

4. **The introduction.** Here too a short introduction shows you where things are.

   ![The start page with the first step of the introduction](img/person-tour-start.png)

   You find it again in the menu at your name, under "Show the introduction". The settings in which you
   connect a watch, a scale or apps are there too.

   ![The menu at the name with "Settings" and "Show the introduction"](img/person-menu.png)

On the phone you open the same address in the browser. With "Add to Home Screen" in the browser's menu
kindly then lies on the phone like an app.

<img src="img/phone-start.png" alt="The start page on a phone" width="260">

## 4. Backing up

- kindly makes an encrypted backup **every night at 3:15**. The last seven stay. The administration shows
  when the last one ran and warns when it fails to come.
- **A backup that lies only on the server is lost with the server.** Fetch it onto your computer regularly,
  for example once a month. Tell your AI assistant:

  ```text
  Fetch the backups from my kindly server onto my computer. The instructions for you:
  https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md
  ```

- A backup can be restored only with the **backup password**.

## 5. Updating

kindly does not look for new versions itself, because it sends nothing to the outside by itself. On GitHub
you can have yourself notified ("Watch" → "Custom" → "Releases"). Then you tell your assistant:

```text
Update my kindly and check afterwards that everything runs. The instructions for you:
https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md
```

Before every update a backup is made by itself. The security updates of the server itself install
automatically.

## 6. When something does not work

Tell your assistant what you see, as literally as you can, and ask it:

```text
Something is wrong with my kindly: <what you see>. Check it with install/check.sh and fix the cause.
Delete nothing while doing so. The instructions for you:
https://raw.githubusercontent.com/benstockhecke/kindly/main/install/AGENT.md
```

Frequent cases:

- **The link for the administration account has expired.** The assistant can issue a new one.
- **The invitation does not arrive.** Look into the spam folder. Otherwise something is wrong with the
  mailbox for sending; often an app password is missing.
- **Password forgotten.** You can reset it on the sign-in page; kindly sends a link by mail.
- **Phone with the authenticator app lost.** Take a recovery code.
- **The browser shows a warning about the certificate** (way A only): then the domain does not point to
  your server, or the provider blocks the access in a firewall of its own in the customer area.

If you two get no further, open an issue on GitHub. **Never include real health data, passwords, the backup
password or the link for the administration account.**

---

# Way B: At home

kindly runs on a device in your home network and is reachable from there only. You need no domain and no
rented server.

- **Device:** a mini PC, a NAS or a Raspberry Pi 4 or 5 with at least 4 GB of memory, with Linux, always
  on. At least 10 GB of free disk.
- **With an AI assistant:** give it the request from A7 and write, instead of server and domain: "kindly is
  to run at home on the device with the address `<192.168.1.50>`, in the home network only."
- **The browser warns about the certificate at the first visit.** At home that is normal: kindly issues the
  certificate itself, and your browser does not know the issuer. Choose "Advanced" and "Continue to …".
  Without the warning for good: have the assistant give you the issuer's certificate and import it on your
  devices:

      cd ~/kindly && docker compose exec caddy cat /data/caddy/pki/authorities/local/root.crt > kindly-ca.crt

- **Mail without a mailbox:** at home kindly can catch its mails itself. You read them at
  `https://<address>/mailpit/`. **Careful:** every device in your home network can open this inbox and so
  use invitations and reset links too. Take this only if you trust all devices and people in your home
  network.
- You can move to a rented server later: a backup can be restored there.

---

# Way C: By hand

For everybody used to a terminal. Requirements: Linux, Docker with the Compose plugin, `curl`, `gnupg`, at
least 2 GB of memory. For use on the internet: a domain that points to the server, and ports 80 and 443 open.

A fresh Debian or Ubuntu server can be prepared with one script (updates, Docker, a user `kindly`,
firewall, SSH with keys only). As root:

    curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/prepare-server.sh
    bash prepare-server.sh

Then as the user kindly is to run as:

    curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/install.sh
    bash install.sh

The installer asks for the language, the kind of use (at home or on the internet), the address, your email
address and the mailbox for sending. At the end it shows the address, the link for the administration
account and the backup password. kindly then lies in the folder `kindly` in the home directory.

| Command | What for |
|---|---|
| `~/kindly/install/check.sh` | checks services, domain, certificate, mail, backup |
| `~/kindly/install/backup.sh` | a backup now (otherwise every night) |
| `~/kindly/install/update.sh` | backs up, fetches the new version, checks; shows the way back on an error |
| `~/kindly/install/mail.sh --test <address>` | set the mailbox password and send a test mail |
| `~/kindly/install/admin-link.sh <address>` | a new link for the first administration account |
| `~/kindly/install/restore.sh ~/kindly/backups/<time>` | restore a backup; refuses if data is there already |
| `cd ~/kindly && docker compose stop` / `up -d` | stop and start |
| `cd ~/kindly && docker compose logs --tail 50 web` | look, when kindly does not answer |

**Moving:** prepare the server on the new device, copy the folder `kindly` with `backups`, `.env` and
`backup-password` over, then `restore.sh`. If `backup-password` is missing, create the file with the backup
password you wrote down.

The settings are in `~/kindly/.env`. After a change: `cd ~/kindly && docker compose up -d`.

---

## What kindly sends to the outside

kindly sends nothing to its makers: no usage numbers, no error reports, no search for updates. Only this goes
out:

- **Mails**, through the mailbox you named.
- **Requests to services someone connects themselves** (for example Garmin or a calendar), with that
  person's credentials.
- **Weather**, if someone switches the weather source on: the chosen place goes to Open-Meteo.
- **Password check:** when someone sets a new password, it is checked against a list of stolen passwords
  (haveibeenpwned.com). Only the first five characters of a fingerprint leave the device, never the password.
- **The assistant**, only if you switch it on and store a key of your own: it sends the question and the data
  it works on to Anthropic. That costs money per use.
- **Certificate** (only on a rented server): your server gets it from Let's Encrypt, naming your domain.

## What is off after the installation

- The **assistant inside kindly** (not the AI assistant that helps you install).
- Sources for which you as the operator need an access of your own at the provider (**Polar**, **writing
  into Google Calendar**, **writing into Outlook**).
- Sources **without an official interface** (**fddb**, **Yazio**). They read, with the person's sign-in, data
  for which the provider offers no official way. Check the provider's terms before you switch them on
  (`KINDLY_SOURCE_FDDB=true` in `.env`; Yazio in the administration).
- The **functions close to medicine** that an operator has to allow expressly, and the **assistant's advice
  on training, nutrition, medication and treatment**. kindly is not a medical device. Under Administration →
  Medical functions each function says what it does and whether it is on; read that before you allow anything.

## Running kindly for others

- **Within your own household** (you, your partner, family) data-protection law as a rule does not apply to
  you as the operator (the "household exemption" of the GDPR).
- **For people outside it** you are the "controller" in the sense of the GDPR, and health data are specially
  protected. Among other things you need a privacy notice, a record of processing and mostly a data
  protection impact assessment. Enter in `.env` who runs kindly (`KINDLY_OPERATOR_NAME`,
  `KINDLY_OPERATOR_ADDRESS`, `KINDLY_OPERATOR_EMAIL`) and where it runs (`KINDLY_OPERATOR_HOSTING`); kindly shows that in the privacy notice and the imprint.
- This guide is no legal advice. Get advice before you run kindly for others.
