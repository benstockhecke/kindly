# kindly

**Your health and fitness data in one place that belongs to you.** kindly is a web application you run
yourself, at home or on a server of your own. It brings together what your devices and apps measure and what
you enter yourself, and shows it in plain language. Friendly to yourself.

*Deutsch: [README.de.md](README.de.md)*

![The start page of an invented person: sleep, resting pulse, heart rate variability and steps with their usual range](docs/img/readme/start.png)

> kindly is **not a medical device**. It does not diagnose, treat or replace a doctor. What it is meant for
> and what not: [docs/zweckbestimmung.md](docs/zweckbestimmung.md) (German).

## What it does

- **Collects:** sleep, activity, training, weight, blood pressure, glucose, nutrition, CPAP therapy and more,
  from connected sources (among others Garmin, Polar, Hevy, Apple Health export, ResMed SD card, calendars)
  and from what you enter by hand.
- **Diary:** mood, energy, tension, pain and notes, with sliders that show an example for every step.
- **Makes sense of it:** a start page you arrange yourself, trends, and relations between your values,
  always with what the numbers can and cannot say.
- **Share on purpose:** give a partner, a trainer or a therapist access to exactly the areas you choose.
- **Assistant (optional):** answers questions about your own data. Off unless you switch it on; it needs your
  own key at Anthropic, costs money per use and sends the data it works on to Anthropic.
- **Private by design:** no telemetry, no tracking, nothing sent to the makers. Your data stay on your device;
  kindly contacts another service only where you connect one yourself. The one exception, a check of new
  passwords against known leaked ones that reveals neither the password nor its full fingerprint, is described
  in the installation guide.

The interface is currently **German**. English is being worked on.

## A look inside

All people and values in these pictures are invented. The interface is German for now.

### For yourself: several sources, one picture

A watch, a training app and your own diary, evaluated together. Every day kindly looks for values that move together, says how sure that is, and says what it does not mean: a relation is no cause.

![Discovered relations between bedtime, sleep, resting pulse and mood, each with a small chart](docs/img/readme/zusammenhaenge.png)

<table>
  <tr>
    <td width="50%"><img src="docs/img/readme/schlaf-stimmung.png" alt="Mood against hours of sleep as a scatter chart"></td>
    <td width="50%"><img src="docs/img/readme/trainings.png" alt="Trainings from two sources with the training load"></td>
  </tr>
  <tr>
    <td>Explore on your own: mood from the diary against sleep from the watch</td>
    <td>Training: strength from the app, runs from the watch, one load</td>
  </tr>
</table>

### On the phone

<table>
  <tr>
    <td width="33%"><img src="docs/img/readme/handy-home.png" alt="Start page on a phone"></td>
    <td width="33%"><img src="docs/img/readme/handy-tagebuch.png" alt="Diary with sliders on a phone"></td>
    <td width="33%"><img src="docs/img/readme/handy-enter.png" alt="Page for entering values on a phone"></td>
  </tr>
  <tr>
    <td>How today is</td>
    <td>The diary: every step of a slider has an example</td>
    <td>Everything to enter in one place</td>
  </tr>
</table>

### For those who accompany you

A trainer, a therapist or a relative gets an account of their own and sees only the areas you share. You can end that at any time.

![A trainer's view of a person who shares training, movement and sleep](docs/img/readme/fachkonto.png)

### For whoever runs it

The administration looks after accounts, building blocks and operation. It does not see health data.

<table>
  <tr>
    <td width="50%"><img src="docs/img/readme/verwaltung.png" alt="Overview of the administration: nothing needs attention"></td>
    <td width="50%"><img src="docs/img/readme/medizinische-funktionen.png" alt="The list of medical functions, all switched off"></td>
  </tr>
  <tr>
    <td>What needs attention, and how the system is</td>
    <td>Functions close to medicine are separate and off until you decide otherwise</td>
  </tr>
</table>

## Documentation

- **[About kindly](docs/about.md):** how the project came about, whom it is for, why parts of it look like
  a larger service, and **in which setting you can use it without falling under medical device law**.
- **[Handbook](docs/handbuch/README.md)** (German): use, accompanying, administration, operation, security
  and privacy, medical functions, development, reference.
- **[Installation guide](docs/install/en.md)** ([Deutsch](docs/install/de.md)).

## Install

**You do not need to understand the technology.** The **[installation guide](docs/install/en.md)**
([Deutsch](docs/install/de.md)) leads you step by step: you rent a small server, and an AI assistant sets
kindly up on it. You do only what nobody may do for you: pay, type passwords, create your account. The
assistant has instructions of its own ([install/AGENT.md](install/AGENT.md)).

If you know Linux and Docker, two lines will do:

    curl -fsSLO https://raw.githubusercontent.com/benstockhecke/kindly/main/install/install.sh
    bash install.sh

That works on a rented server as well as at home on a mini PC, a NAS or a Raspberry Pi with 4 GB.

Updating is one command (`install/update.sh`) and makes a backup first.

## If you run kindly for other people

Within your own household you need nothing more. As soon as you run kindly for people outside it, you are
responsible for their data under data-protection law (in the EU: the GDPR). Health data are specially
protected there. Read the section "Running kindly for others" in the installation guide first.

## Help, errors, wishes

- Questions and wishes: the issues of this repository. **Never post real health data, names or passwords.**
- Security problems: privately, see [SECURITY.md](SECURITY.md).
- kindly is made by volunteers. Help comes as time allows, and it is never medical advice.

## Contributing and licence

How to help: [CONTRIBUTING.md](CONTRIBUTING.md). kindly is free software under the
[GNU Affero General Public License, version 3 or later](LICENSE): you may use, study, change and pass it on;
if you offer a changed kindly to others over a network, you must offer them your changes too. Works of others
that kindly contains: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
