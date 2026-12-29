# About kindly

*Deutsch: [ueber-kindly.md](ueber-kindly.md)*

kindly is a platform for personal health, fitness and lifestyle data that you run yourself. It collects what
your watch, scale, apps and you yourself record over the day in one place, shows it plainly and compares it
with your own history. This page explains where the project comes from, whom it is for, why parts of it look
like a larger service, and in which setting you can use it.

## How kindly came about

kindly began at the end of November 2026 as the private project of one person. Two things came together:

- **The wish for a place of one's own for one's own data.** Sleep sits in the watch's app, training in a
  second one, nutrition in a third, blood pressure on a slip of paper, lab values in a PDF. Each app shows
  its slice, none the whole, and the data lie with a different provider each.
- **The question how far one can get today building software with an AI assistant**, when one is
  responsible for the architecture oneself but does not write the code oneself.

The code therefore comes almost entirely from an AI assistant (Claude Code). The decisions were made by a
human. They are recorded one by one: under [adr/](adr/) lie about 200 short architecture notes (in German),
each with the alternatives, the decision and what is given up for it. Whoever wants to know why something is
the way it is finds it there. The notes are a working record and were not smoothed afterwards; they name the
operator by first name and also show paths that were dropped.

The way in short:

1. **Foundation:** sign-in, connecting data sources, importing raw data.
2. **Topics and building blocks:** from the diary through sleep, blood pressure and headache to women's
   health. Everyone chooses what they need; the rest stays invisible.
3. **Accompanying:** professional accounts for doctors, therapists and trainers, and accounts for relatives,
   with whom a person can share chosen areas.
4. **Closed beta:** a few invited people, with an administration, consent, privacy texts and a way to
   report bugs.
5. **The decision against a service:** in mid-December 2026 it was settled that kindly will not be run as
   an offer for many, neither commercially nor otherwise. It stays a tool for one's own household.
6. **Publication:** so that others can do the same for themselves, the code is open (AGPL-3.0).

## Whom kindly is for

**For people who want to keep their health data themselves**, for themselves or their household, and who
rent a small server or let a device run at home for that. No technical knowledge is needed: the
[installation guide](install/en.md) assumes that an AI assistant does the setting up.

kindly fits well if you

- have several sources (watch, training app, food diary, CPAP device) and want to see them together,
- want to watch something over a longer time: sleep, blood pressure, headache, mood, cycle, weight,
- want to come to an appointment with ordered values and questions instead of screenshots,
- want to share single areas with someone you trust, and be able to end that at any time.

kindly does **not** fit if you

- look for a device that raises an alarm. kindly monitors nobody and alerts nobody,
- look for a diagnosis or a recommendation for treatment. For that there are doctors and approved medical
  devices,
- look for a finished service where somebody else takes care of operation, backup and updates,
- look for software for a practice or a clinic.

The interface is German for now. The texts are built to be translatable; an English version is missing.

## Why kindly looks like more than it is

For a while kindly was meant as a **service for several people who do not know each other**. That idea was
given up; its traces remained. Whoever installs kindly for themselves alone therefore meets things that are
more than a household would need:

| What you see | Where it comes from |
|---|---|
| A separate **administration account** that has no health data and does not see those of the others | An operator should not be able to read the data of their users. |
| **Invitations**, without which nobody can sign up | The closed beta. |
| **Consent** before the first entry, a **privacy notice**, an **imprint**, the question about age | Duties of a service towards its users (GDPR). |
| **Professional accounts** with a review, **relatives' accounts**, **groups**, **roles** in the administration | Accompaniment by people outside one's own household. |
| **Medical functions** that are switched one by one, with an emergency stop | The boundary to a medical device (next section). |
| **Notices** such as "kindly does not replace a medical examination", careful wording, no promise of diagnosis or treatment | A service has to write like that for its intended purpose to stay credible. A test in the project checks it to this day. |
| Texts that address you like a customer, for example on the public pages under `/fuer/` | They were written for the one original operation. |

None of this gets in the way in one's own household, and some of it is good there too: separate accounts
for managing and for one's own data are a clean habit, and careful texts harm nobody. But you should know
two things:

- **Texts about the operation need your details.** Who runs kindly, where it runs and which providers take
  part only the operator knows. It stands in the file `.env` ([operation](handbuch/05-betrieb.md), German); if
  something is missing, the privacy notice shows a marked gap. Whoever runs kindly for others has to check
  these texts.
- **The multi-user parts are built and tested, but were never tried at scale.** The beta was small.

## kindly and medical device law

**This section is not legal advice.** The project worked it out itself, from the wording of the provisions
and guidance named below (as of December 2026). No lawyer has reviewed it. Authorities and courts may see
single points differently. It is written from the view of the European Union and Germany; elsewhere other
rules apply. Whoever offers kindly to others in a professional or business setting needs advice of their own.

For orientation: the former German Medical Devices Act (Medizinproduktegesetz, MPG) was replaced for medical
devices on 26 May 2021. Since then the **EU Medical Device Regulation** (Regulation (EU) 2017/745, "MDR")
applies, and in Germany the Medizinprodukterecht-Durchführungsgesetz (MPDG).

### What it depends on

**1. What is the software intended for?**

- A medical device is what is "intended by the manufacturer" for a medical purpose, among them "diagnosis,
  prevention, monitoring, prediction, prognosis, treatment or alleviation of disease" (Art. 2(1) MDR).
  Software is named there expressly.
- What counts is the intended purpose: the use for which the device is intended according to the data
  supplied by the manufacturer on the label, in the instructions for use and in promotional or sales
  materials or statements (Art. 2(12)). So how a product is described and promoted counts too. Misleading
  claims are prohibited (Art. 7).
- Software "intended for life-style and well-being purposes" is not a medical device (recital 19). The
  guidance of the EU's coordination group (MDCG 2019-11 rev. 1, June 2025) names wellness and fitness apps
  expressly as software that is not a medical device. Nor is software that only stores, archives,
  communicates or simply searches data.
- The same guidance looks at **modules one by one**: modules with a medical purpose fall under the
  regulation, modules without one do not. The manufacturer has to draw and name the boundary clearly.
- Software that provides information used to take decisions with diagnostic or therapeutic purposes is at
  least class IIa (Annex VIII, rule 11). That class needs a notified body.
- Independently of any disease, devices for the control or support of conception count as medical devices
  (Art. 2(1)). The guidance gives as an example an app that calculates fertile days from basal body
  temperature and the days of the cycle.

**2. Is it made available on the market?**

- The regulation governs the placing on the market, making available on the market and putting into service
  of medical devices (Art. 1(1)). It does not mention what somebody builds and uses only for themselves.
- "Making available on the market" is "any supply of a device […] in the course of a commercial activity,
  whether in return for payment or free of charge" (Art. 2(27)). **So "free of charge" does not protect.**
  What matters is the business setting.
- What "commercial" means is explained in the European Commission's guide to the product rules (the "Blue
  Guide" 2022, section 2.2): supply in a business-related context. Non-profit organisations can act that way
  too. It is assessed case by case, by regularity, the characteristics of the product and the intentions.
  Occasional supplies by charities or by people pursuing a hobby should as a rule not count. The guide is
  not binding.

**3. Two cases in which it applies even without supply**

- **Health institutions:** devices that a health institution manufactures and uses itself count as put into
  service (Art. 5(4)). The relief for them has strict conditions (Art. 5(5)).
- **Services at a distance:** whoever uses a device in the course of a commercial activity, for payment or
  free of charge, to provide diagnostic or therapeutic services over the internet or other channels needs a
  device that complies with the regulation (Art. 6(2)).

The manufacturer is whoever manufactures a device, or has it manufactured, and markets it under their own
name (Art. 2(30)). In Germany, infringements can be prosecuted as criminal or administrative offences
(sections 92 to 94 MPDG).

### What kindly is and is not

kindly's [intended purpose](zweckbestimmung.md) (German) reads: a personal diary for health, fitness and
lifestyle data. kindly is **not** intended to detect, predict, monitor, treat or alleviate diseases, to
control therapies or to judge the effectiveness of medical devices. kindly is not intended as a medical
device, bears no CE mark and has been examined by no body.

An intended purpose holds only if the functions fit it. That is why the functions the project regards as
close to medicine are **separate, named parts, and after the installation all of them are off**: hints at
possible early warning signs, comparisons of days with and without a medication, the adapting of a training
plan, the display of a sensor's glucose values, personal advice by the assistant, the banding of
questionnaire scores, the rating of the AHI in breathing therapy, the guidelines' threshold for blood
pressure, and more. The full list is under
[medical functions](handbuch/07-medizinische-funktionen.md) (German). These functions are in the code
because they were built and tried. They are **not clinically evaluated**. kindly does not calculate fertile
days, with or without a switch.

**Where the boundary is close even as delivered.** Some functions that are on are, in the project's view,
defensible but not beyond doubt. Whoever uses kindly only for themselves need not worry. Whoever offers it
to others in a business setting should have exactly these points checked:

- **Breathing therapy (CPAP):** kindly shows the device's values, such as the AHI, and their course (also
  next to the weeks before), and includes them in general evaluations. It does not call them good or bad. The guidance counts modules intended to
  monitor the medical performance of a medical device among medical devices.
- **Blood pressure week:** kindly calculates the average of a week of readings without judging it.
- **Usual range:** values such as resting pulse, sleep and heart rate variability are compared with the
  person's own history, with general hints on recovery and lifestyle.
- **Acute illness:** fixed hints from patient information, the same for everybody, say when to see a doctor,
  for example after three days of fever. kindly says nothing about the cause.
- **Lab values:** a value is compared only with the range the laboratory itself states.
- **Questionnaires:** the score of published questionnaires is added up.
- **Names:** building blocks are named after what one records. Some topics are named after their occasion,
  even where that is an illness ("high blood pressure", "sleep apnoea").

### Who publishes kindly

The source code is published by a private person free of charge, without running it for others, without
payment and without a business setting. In the project's understanding that is not making available on the
market in the sense of the regulation, and the intended purpose is not medical. Whoever passes kindly on
under their own name, changes it or offers it as a service assesses that anew for themselves.

### In which setting you can use kindly

| Setting | The project's assessment |
|---|---|
| **You use kindly for yourself**, as it is installed. | No concern. The intended purpose is a diary, and you make nothing available to anybody. |
| **You use kindly for yourself and switch on functions close to medicine.** | You still make nothing available to anybody. The regulation governs the supply and putting into service of devices, not which software you privately apply to your own data. But you act on your own responsibility: the functions are unexamined and can be wrong. Take no decision about medication or treatment on this basis. |
| **Your household or your private circle uses kindly too**, free of charge and without any business connection. | In the project's understanding no supply in the course of a commercial activity, so as above. Everyone decides for themselves; switch nothing on for others that they do not want and understand themselves. The larger and less familiar the circle and the more regular the offer, the more it looks like a service. Mind data protection law (below). |
| **You offer kindly to others in a professional or business setting**, with the functions as delivered. That includes an association or institution without a profit motive, and an offer that is free. | In the project's assessment a diary for lifestyle and well-being and not a medical device, **as long as you also describe and promote it that way**. That is not certain: have the borderline cases named above checked, or switch them off. The duties of data protection law for health data apply in full ([security and privacy](handbuch/06-sicherheit-und-datenschutz.md), German). |
| **You offer kindly to others in such a setting and switch on functions close to medicine**, or you promote it with a medical benefit. | **Not without legal advice and not without a conformity assessment.** You thereby give the software a medical purpose yourself and make it available to others. Then the duties of the regulation fall on you, depending on the function with a notified body (rule 11). That you take no money changes nothing. |
| **A practice, clinic or counselling service uses kindly to decide about diagnosis or treatment**, or cares for people with it at a distance. | That is a medical purpose. kindly is not intended and not approved for it, and for health institutions and services at a distance the regulation applies even without supply (above, no. 3). The professional accounts are meant for a person **showing** a professional what they recorded themselves, as they would bring a diary. |

Three things hold in every setting:

- **kindly does not replace a medical or psychotherapeutic examination or treatment.** With complaints, in
  a crisis or before a change to medication, turn to a professional.
- **Values can be missing or wrong.** They come from consumer devices and from imports that can break when
  a provider changes something.
- **The software comes without warranty**, as far as the law permits (sections 15 and 16 of the licence).
  Whoever runs kindly for others is liable to them under general law themselves.

### Neighbouring law

- **Data protection (GDPR):** the GDPR does not apply to processing "by a natural person in the course of a
  purely personal or household activity" (Art. 2(2)(c)), that is, with no connection to a professional or
  commercial activity (recital 18). Courts read this narrowly. As soon as your operation goes beyond it you
  are the controller, and health data are specially protected (Art. 9).
- **The EU AI Act** (Regulation (EU) 2024/1689): the assistant inside kindly is off after the installation
  and works only with a key of the operator's own. Whoever uses AI purely personally and not professionally
  has no duties as a deployer under the act (Art. 2(10)). Whoever offers the assistant to others should have
  this law checked as well, above all the transparency duties (Art. 50) and, if the software were a medical
  device, the rules for high-risk AI (Art. 6(1), Annex I).

### Sources

- Regulation (EU) 2017/745 on medical devices: recital 19; Art. 1, 2, 5, 6, 7; Annex VIII rule 11.
- MDCG 2019-11 rev. 1 (June 2025): guidance on qualification and classification of software.
- Commission notice 2022/C 247/01: the "Blue Guide" on the implementation of EU product rules, section 2.2.
- Medizinprodukterecht-Durchführungsgesetz (MPDG); Regulation (EU) 2016/679 (GDPR); Regulation (EU)
  2024/1689 (AI Act).

## Read on

- [Installation guide](install/en.md)
- [Documentation](README.md) (German): use, administration, operation, security, development
- [Architecture decisions](adr/) (German)
- [Contributing](../CONTRIBUTING.md) · [Reporting security problems](../SECURITY.md)
