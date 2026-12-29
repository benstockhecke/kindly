"""
What is new for the testers (ADR-0079): the release notes in plain words,
shown in the start page widget "What's new". Only what people notice; the
technical changes are in git and the ADRs.

Add an entry with every release, newest first. An entry is shown once the
running version (KINDLY_VERSION) has reached it, so notes written ahead of a
release stay hidden in production until it is rolled out; in development
("dev") everything is shown.
"""

from __future__ import annotations

import re
from datetime import date

from django.conf import settings
from django.utils.translation import gettext_lazy as _

NEWS = [
    {
        "version": "v1.0.0",
        "date": None,
        "items": [
            _(
                "Version 1.0. A new password now also disconnects an outside assistant you had connected; connect it again under the assistant's settings."
            ),
        ],
    },
    {
        "version": "v0.72.0",
        "date": None,
        "items": [
            _(
                "New: a short interactive introduction on the start page for new accounts. Everyone finds it in the menu at their name: “Show the introduction”."
            ),
        ],
    },
    {
        "version": "v0.71.10",
        "date": None,
        "items": [
            _("A new diary slider on the start page takes a third of the width, not a quarter."),
        ],
    },
    {
        "version": "v0.71.9",
        "date": None,
        "items": [
            _("Small chart of the day: the ends of the scale stand above and below it, readable on a narrow widget."),
        ],
    },
    {
        "version": "v0.71.8",
        "date": None,
        "items": [
            _(
                "Diary sliders on the start page: saving empties the widget at once; what could not be saved comes back."
            ),
        ],
    },
    {
        "version": "v0.71.7",
        "date": None,
        "items": [
            _(
                "Sliders: the value above a held slider is no longer cut off by the widget; the small chart of the day fits again."
            )
        ],
    },
    {
        "version": "v0.71.6",
        "date": None,
        "items": [
            _(
                "Diary: a new slider “Restlessness” for the urge to move; “Tension” now describes only what is felt inside."
            ),
        ],
    },
    {
        "version": "v0.71.5",
        "date": None,
        "items": [
            _(
                "Diary sliders on the start page: a free text field below, if you choose (⚙); the note stays encrypted in the diary."
            ),
            _("Sliders: while your finger holds one, its value and example float above it."),
        ],
    },
    {
        "version": "v0.71.4",
        "date": None,
        "items": [
            _(
                "Diary sliders on the start page: below each, today's entries as a table or a small chart, if you choose (⚙)."
            )
        ],
    },
    {
        "version": "v0.71.3",
        "date": None,
        "items": [_("Start page on a phone: while customizing, ⚙ opens a widget's settings.")],
    },
    {
        "version": "v0.71.2",
        "date": None,
        "items": [
            _("Start page on a phone: while customizing, each widget can be removed with ×; it asks once."),
        ],
    },
    {
        "version": "v0.71.1",
        "date": None,
        "items": [
            _(
                "Kachelmannwetter and weather: “Change place” changes the place on its own, without typing the key again; it is checked at once."
            ),
        ],
    },
    {
        "version": "v0.71.0",
        "date": None,
        "items": [
            _(
                "Calendar: appointments whose title begins with words on your list (e.g. daily routines) no longer count as load; you, your assistant and your personal assistant can change the list."
            ),
            _("Kachelmannwetter: connects again; coordinates may also be written the German way."),
        ],
    },
    {
        "version": "v0.70.0",
        "date": None,
        "items": [
            _("fddb: a session that does not hold no longer stops the import; it is tried again by itself."),
            _("Start page: in the calendar widget you choose each calendar by itself and its colour."),
            _(
                "Start page: when a widget gets shorter, the ones below move up; a gap you left on purpose stays. You set the order on a phone apart from the big screen, and while customizing you see the grid again."
            ),
        ],
    },
    {
        "version": "v0.69.0",
        "date": None,
        "items": [
            _(
                "Assistant: an outside assistant that plans your days now talks with your assistant itself and can exchange arguments with it, e.g. about a veto; it still gets no values or findings."
            ),
            _(
                "Calendar: at Outlook you can mark calendars only for orientation, e.g. a template; their appointments never count as busy time."
            ),
        ],
    },
    {
        "version": "v0.68.4",
        "date": None,
        "items": [
            _(
                "Assistant: in its settings you can let it act on its own in the calendar: it enters, changes and removes entries without asking, only when it really helps, and tells you what it did. With the morning analysis it then plans the week ahead."
            ),
            _("Assistant: a stop button ends an answer while it is written."),
            _(
                "Assistant: send photos in the chat, straight from the camera or from the gallery; place and device details are removed before they are kept."
            ),
        ],
    },
    {
        "version": "v0.68.3",
        "date": None,
        "items": [
            _(
                'Calendar: %(brand)s\'s entries carry a prefix in your calendar, "%(brand)s:" by default; you can change or clear it in the settings of the calendar. %(brand)s knows its own entries also without one.'
            ),
            _("Assistant: it sees the entries in %(brand)s's calendar and can offer to take one out again."),
        ],
    },
    {
        "version": "v0.68.1",
        "date": None,
        "items": [
            _(
                "Assistant: before it speaks of a topic such as drinking, meals or sleep, it can ask your data sources for their newest data."
            ),
        ],
    },
    {
        "version": "v0.68.0",
        "date": None,
        "items": [
            _(
                "Assistant widget: in its settings you choose how often the assistant looks at it during the day: every hour, every few hours or only with the morning analysis. If it still fits, it stays."
            ),
        ],
    },
    {
        "version": "v0.67.3",
        "date": None,
        "items": [
            _(
                "Assistant: it offers a field to enter or a question on its widget only while the answer changes its advice."
            ),
        ],
    },
    {
        "version": "v0.67.2",
        "date": None,
        "items": [
            _("Assistant: it checks its widget on the start page every morning and renews what is past."),
        ],
    },
    {
        "version": "v0.67.1",
        "date": None,
        "items": [
            _(
                "Medications: the form of a medication moves it into the archive without deleting it, its entries stay; an archived one is taken again from there too."
            ),
        ],
    },
    {
        "version": "v0.67.0",
        "date": None,
        "items": [
            _(
                "Medications: “I take it again” in the list of earlier ones, which is now at the end of the page, closed."
            ),
            _(
                "Laboratory values: values that are not in the list, entered once with a name of their own, and a comment to every value."
            ),
            _(
                "Assistant: a value a data source records (e.g. drunk from Garmin) is shown on its widget, not offered for entering."
            ),
            _("Analyses: the periods before and with the CPAP therapy are no longer offered."),
            _("Analyses: in “Patterns” and “Calendar” only the value clicked last is ticked."),
        ],
    },
    {
        "version": "v0.66.3",
        "date": None,
        "items": [
            _("Data sources: for ClickUp, spaces and folders can be chosen again before a list is chosen."),
        ],
    },
    {
        "version": "v0.66.2",
        "date": None,
        "items": [
            _(
                "Assistant: it can see your medications and supplements again when you allow it the area "
                "medications; the medical functions are allowed on this server."
            ),
        ],
    },
    {
        "version": "v0.66.1",
        "date": None,
        "items": [
            _(
                "Time advisor: an outside assistant that plans your days (a Claude project or ChatGPT) can ask the "
                "assistant as your health advisor; on a firm health limit the assistant has a veto, and you decide."
            ),
            _(
                "Assistant: in kindly's calendar it enters what belongs to your health, with details and the way "
                "there and back; when an appointment comes on one, it moves it with its ways and tells you."
            ),
        ],
    },
    {
        "version": "v0.65.1",
        "date": None,
        "items": [
            _(
                "Assistant: after you confirm a proposal it goes on by itself and tells you how it went, e.g. "
                "whether Hevy took the routine."
            ),
            _("Chat: on a computer you can choose to send with Enter."),
        ],
    },
    {
        "version": "v0.65.0",
        "date": None,
        "items": [
            _(
                "Assistant: it knows which calendar each appointment belongs to and can add an entry at the same "
                "time as one in another calendar, at any hour you name."
            ),
            _(
                "Assistant: in its settings you choose per calendar whether it may read and write there; never more "
                "than %(brand)s itself may."
            ),
        ],
    },
    {
        "version": "v0.64.2",
        "date": None,
        "items": [_("Backups keep the four newest, so the server's disk no longer fills up and updates arrive again.")],
    },
    {
        "version": "v0.64.1",
        "date": None,
        "items": [_("Rollout of the previous version again; nothing changes for you.")],
    },
    {
        "version": "v0.64.0",
        "date": None,
        "items": [
            _(
                "Assistant: it can write to Hevy: new or changed routines and workouts you did, each after you "
                "confirm it in the chat."
            ),
        ],
    },
    {
        "version": "v0.63.2",
        "date": None,
        "items": [
            _("fddb works again: since 8 December the sign-in was lost right away; the cause is fixed."),
        ],
    },
    {
        "version": "v0.63.1",
        "date": None,
        "items": [
            _("fddb: the sign-in opens the page fddb leads to, as a browser does, so the session holds again."),
        ],
    },
    {
        "version": "v0.63.0",
        "date": None,
        "items": [
            _(
                "Assistant: it can show charts of your values in the chat, compare periods and zoom in, like on the "
                "Analysis page, only for the areas you allowed."
            ),
        ],
    },
    {
        "version": "v0.62.0",
        "date": None,
        "items": [
            _("Assistant: in its settings you choose the model and how long it thinks before it answers."),
            _("Assistant: it can offer to delete an appointment; you confirm or cancel right in the chat."),
            _("Assistant: the return key makes a new line; only the button sends."),
        ],
    },
    {
        "version": "v0.61.0",
        "date": None,
        "items": [
            _("New widget “Medications today”: tick off today's planned medications and supplements with one tap."),
            _(
                "Medications and supplements can count as taken unless you say otherwise: you only say when you "
                "forgot one."
            ),
        ],
    },
    {
        "version": "v0.60.0",
        "date": None,
        "items": [
            _(
                "Medications: a tap on “Taken” can be taken back, and the plan of the last 30 days can be filled in "
                "afterwards; intakes when needed can be noted for a past day and removed."
            ),
        ],
    },
    {
        "version": "v0.59.0",
        "date": None,
        "items": [
            _(
                "Your assistant is one tap away: in the bar on your phone, in the head on tablet and computer "
                "(Ctrl+K), and it opens beside the page instead of covering it. Its place in the menu is yours to move."
            ),
        ],
    },
    {
        "version": "v0.58.0",
        "date": None,
        "items": [
            _(
                "Recommendations can remove appointments of the coming days too, also from your assistant's widget; "
                "the two widgets no longer repeat each other."
            ),
        ],
    },
    {
        "version": "v0.57.0",
        "date": None,
        "items": [
            _("While you are ill, a card on the start page leads straight to entering complaints and temperature."),
            _("A recommendation whose appointments you removed from the calendar is marked as done."),
        ],
    },
    {
        "version": "v0.56.0",
        "date": None,
        "items": [
            _(
                "The morning analysis is your assistant with everything it knows from the chat: all areas you allow, "
                "the conversation and its memory."
            ),
        ],
    },
    {
        "version": "v0.55.0",
        "date": None,
        "items": [
            _("The assistant knows what it can do, what %(brand)s offers and where, and what you switched on."),
            _("Menu: drag the places with your finger (Settings, “Menu”)."),
            _("Trusted device: on your phone or tablet you can stay signed in for 30 days (Settings, “This device”)."),
            _(
                "The assistant condenses older entries of its memory into a short profile and earlier parts of the "
                "chat into a summary, so that an answer stays affordable. Your entries stay."
            ),
            _(
                "Recommendations that leave out an appointment offer to remove it from your Outlook calendar, with "
                "the way there and back."
            ),
            _("The assistant's widget asks for today's value once: no date field, and the field goes when saved."),
            _(
                "More advice knows your circumstances: fever in pregnancy, self-experiments, sleep care, weight goals "
                "and medications that slow the pulse."
            ),
        ],
    },
    {
        "version": "v0.54.0",
        "date": None,
        "items": [
            _("Your own menu: choose what stands in the bar and what under “More”, in your order (Settings, “Menu”)."),
            _(
                "Suggestions rest while you are ill, pregnant, shortly after a birth, working shifts or dividing "
                "your energy, and say why."
            ),
            _("The assistant knows what your start page shows and remembers it for three days."),
            _("Appointments count as context like the weather: no patterns or trends of their own."),
            _("Bar charts with only negative values, like the energy balance, are drawn correctly."),
        ],
    },
    {
        "version": "v0.53.0",
        "date": None,
        "items": [
            _("Acute complaints: note them at any time of the day, and change or delete every entry in the course."),
        ],
    },
    {
        "version": "v0.52.0",
        "date": None,
        "items": [
            _("Sources from files (Apple Health, ResMed …): switch them on or off on the page of the data sources."),
            _("Uploading a card again sends only what is new or changed."),
        ],
    },
    {
        "version": "v0.51.0",
        "date": None,
        "items": [
            _("Arrange the start page freely: widgets stay where you put them, gaps too."),
            _(
                "Your assistant's widget combines cards, questions, fields to enter values, a value with its chart and links."
            ),
            _("Topics with your data sources: only those your sources really fill."),
        ],
    },
    {
        "version": "v0.50.0",
        "date": None,
        "items": [
            _("Tasks widget: the newest open tasks of a space in ClickUp or a project in Todoist."),
        ],
    },
    {
        "version": "v0.49.0",
        "date": None,
        "items": [
            _("Chat with the assistant right on the start page, in a widget."),
            _("The assistant asks back when it helps: answer with a tap, a word or a number."),
            _("A widget the assistant fills for you: recommendations, reminders, a question."),
        ],
    },
    {
        "version": "v0.48.0",
        "date": None,
        "items": [
            _("Recommendations: one period per widget, each with what to do at a glance and why below it."),
            _("Calendar widget: also as hours, like in Outlook, with a colour per calendar."),
            _("Outlook through your Microsoft account: choose which of your calendars %(brand)s reads."),
        ],
    },
    {
        "version": "v0.47.0",
        "date": None,
        "items": [
            _(
                "Morning analysis: shortly after you got up, the assistant gives you recommendations for today, the "
                "week and in general, in the new widget “Recommendations”. Switch it on in the assistant settings."
            ),
            _("New widgets: the weather forecast and your calendar of the next days, each with its own settings."),
            _("Forms keep what you typed when something is wrong, and mark the field to correct."),
            _(
                "Medications: scan the barcode or take a photo of the package, and name, strength and active ingredient are filled in."
            ),
        ],
    },
    {
        "version": "v0.46.0",
        "date": None,
        "items": [
            _("Outlook is one entry under data sources: connect it with your Microsoft account or an iCal address."),
        ],
    },
    {
        "version": "v0.45.0",
        "date": None,
        "items": [
            _(
                "Todoist and ClickUp: the place for tasks with the other settings of the source, step by step: "
                "project and section, or workspace, space, folder and list."
            ),
        ],
    },
    {
        "version": "v0.44.0",
        "date": None,
        "items": [
            _(
                "Outlook: choose the calendar for your entries, with reminder and “busy” or “free”, and read "
                "your appointments through your Microsoft account if you like."
            ),
        ],
    },
    {
        "version": "v0.43.0",
        "date": None,
        "items": [
            _("Analyses are on for everyone, also in the simple view."),
            _(
                "Todoist, ClickUp and Habitify: set how entries are made there, e.g. priority, label, time and "
                "reminder."
            ),
            _("The assistant can propose a new habit in Habitify; you confirm it."),
        ],
    },
    {
        "version": "v0.42.0",
        "date": None,
        "items": [
            _(
                "Quick entry on the start page: the frequent values first, a search for the others, and new: blood "
                "pressure and acute complaints (tap a symptom to make it stronger, and the temperature)."
            ),
            _("The acute complaints tile asks up to three things of your choice."),
            _("A widget made wider or narrower takes the height its content needs."),
            _("Your own general instructions for the assistant, in its settings."),
            _("Apple Health and other file uploads appear under “+ Enter” once you switch them on."),
        ],
    },
    {
        "version": "v0.41.0",
        "date": None,
        "items": [
            _("“Help” at the top explains the page you are on."),
            _("The connections read as plain sentences, with words of their own for every value."),
            _(
                "Fewer notes on the pages: no crisis numbers in the menus for now, no reassurances about data protection."
            ),
        ],
    },
    {
        "version": "v0.40.0",
        "date": None,
        "items": [
            _(
                "A tidier menu: “More” holds medications, records and people in groups, on the computer too; the "
                "menu behind your picture is for your account only."
            ),
            _("New messages show at the top as an icon with their number."),
            _(
                "All settings in one place, with a bar: profile, form of address, modules and packages, data sources, "
                "offline use, assistant, security."
            ),
            _("Medications and supplements are one place with two tabs."),
        ],
    },
    {
        "version": "v0.39.0",
        "date": None,
        "items": [
            _(
                "“+ Enter” in groups, with what you noted most often lately on top and a tick for what you have "
                "already noted today; on the phone a short list."
            ),
            _("“Pain” and “Medication taken” lead straight to the place where you note them."),
            _(
                "Arranging the start page looks like the start page; widgets in a row with the same rows are equally tall."
            ),
        ],
    },
    {
        "version": "v0.38.0",
        "date": None,
        "items": [
            _(
                "Without a network: on a device set up under “Use offline” you can read your recent values and record "
                "entries, unlocked with your passkey; they are sent once the connection is back."
            ),
            _(
                "Acute complaints: when you need it, note cold symptoms in four groups and your body temperature. "
                "The analyses leave out the days around it."
            ),
            _("Headache diary: “No headache today” records a good day, so good and bad days can be compared."),
            _(
                "The analyses were checked again: fewer chance findings, strengths no longer overstated, your cycle "
                "is taken into account, and they show what changed after you began or ended a medication."
            ),
            _(
                "Start page: training days are counted in days a week, a value just outside its usual range shows "
                "one decimal more, and an explanation shared by several values appears once."
            ),
        ],
    },
    {
        "version": "v0.9.0",
        "date": None,
        "items": [
            _(
                "Exporting your data prepares a ZIP file in the background; an email tells you when it is ready, and it "
                "can be downloaded for seven days. Large amounts of data work now too."
            ),
            _("Choose your time zone under Profile and settings: reminders and what counts as today follow it."),
            _(
                "What you type about people and yourself (titles of documents, notes on contacts, names of tabs and "
                "periods, your own skills) is stored encrypted. A new document is named by its kind and date, not by "
                "its file name."
            ),
            _("Taking your medication counts as a value: analyses can set it against sleep or other values."),
            _(
                "The start page on a tablet: charts keep their size, arranging no longer selects text, and a widget "
                "grows with its content instead of cutting it off."
            ),
        ],
    },
    {
        "version": "v0.8.0",
        "date": None,
        "items": [
            _("A new typeface made for easy reading, the same on every device, and %(brand)s's word mark as the icon."),
            _("You can choose how %(brand)s addresses you, informally or formally, under Profile and settings."),
            _("On the phone the first screen shows your values: tabs scroll sideways, the assistant is under “More”."),
            _("No more counting of days or a share of the way: goals show where you stand, the target and the course."),
            _("A slider you have not touched shows no value; sliders no longer change colour."),
            _(
                "The report for your appointment prints with your name on every page, laboratory values with their range."
            ),
            _("The guided start asks first what concerns you, then suggests the fitting data sources."),
        ],
    },
    {
        "version": "v0.7.0",
        "date": None,
        "items": [
            _(
                "Privacy notice and imprint are linked on every page. Before %(brand)s stores health data, it asks for your "
                "consent once."
            ),
            _(
                "Connections found in your data are calculated more carefully: far fewer chance findings, and every "
                "sentence says how often the two went together."
            ),
            _(
                "Two minutes before you are signed out for inactivity, %(brand)s asks whether you are still there; what you "
                "typed is kept."
            ),
            _("The start page can be arranged with buttons too, also by keyboard."),
            _(
                "The assistant asks for your consent before it sends anything to your provider, and it works only with "
                "two-factor sign-in."
            ),
        ],
    },
    {
        "version": "v0.6.9",
        "date": None,
        "items": [
            _("The start page and “My values” load about three times faster."),
        ],
    },
    {
        "version": "v0.6.8",
        "date": None,
        "items": [
            _(
                "Polar can be connected: sleep, Nightly Recharge, daily activity, trainings and cardio load. You agree on "
                "Polar's own page; %(brand)s never sees your password."
            ),
        ],
    },
    {
        "version": "v0.6.7",
        "date": None,
        "items": [
            _(
                "Sliders move in steps of 5 and show everyday examples for every step; tension is coloured by your DBT "
                "limits. On the start page each slider is a widget of its own."
            ),
        ],
    },
    {
        "version": "v0.6.5",
        "date": None,
        "items": [
            _(
                "Weather and daylight: temperature, sunshine, daylight, UV, light, clouds, air pressure and changes of "
                "weather at your place, from Open-Meteo, or measured nearby with your Kachelmannwetter Plus key."
            ),
            _("Patterns in time: whether a value follows the weekdays, the seasons or your cycle."),
            _("Topic pages ask how you are right now and show where you stand, what you have done and what can help."),
            _("Laboratory reports: earlier comparison values are matched with yours or taken over with their date."),
            _("Medications and supplements are separate points in the menu."),
        ],
    },
    {
        "version": "v0.6.4",
        "date": None,
        "items": [
            _(
                "New order in the menu: “My values” and “My history” at the top; people and your records (documents, "
                "medications, report, emergency card) in the menu on the right."
            ),
            _(
                "Documents: you see which values were found and taken over, and can change, remove or take them over "
                "again later."
            ),
            _("Muscle soreness: a fresh map every day, with the time you entered it and arrows to earlier days."),
        ],
    },
    {
        "version": "v0.6.3",
        "date": None,
        "items": [
            _(
                "A kind sentence of the day from your own values under the greeting, a weekly review as a widget "
                "(“Your week”). No pressure."
            ),
            _("Faster pages: %(brand)s fetches a page while you point at its link, and keeps its styles and scripts."),
            _(
                "“Customize the page” brings view, adding widgets and arranging together; a new widget appears at the top. "
                "Values show their source as a logo, with a sparkle when the assistant was involved."
            ),
        ],
    },
    {
        "version": "v0.6.2",
        "date": None,
        "items": [
            _(
                "Laboratory reports: leukocytes and platelets given per microlitre (e.g. 5920 /µl) are now recognised and "
                "converted."
            ),
        ],
    },
    {
        "version": "v0.6.0",
        "date": None,
        "items": [
            _(
                "Google Calendar and Outlook can be connected with their secret calendar address: your appointments appear "
                "in the week plan, and %(brand)s sees how full your days are, for hints on stress and time management."
            ),
            _(
                "Todoist and ClickUp can be connected: %(brand)s counts open, overdue and completed tasks (without reading "
                "them), and the assistant can suggest a task, for example to reorder a medication. It is only created "
                "when you press the button, in the project or list you chose."
            ),
            _(
                "Habitify can be connected: your habits appear with what you kept each day and how often over the weeks."
            ),
        ],
    },
    {
        "version": "v0.5.0",
        "date": None,
        "items": [
            _(
                "Meals now show estimated vitamins, minerals and other nutrients of the day, from the German Nutrient "
                "Database (BLS) and Ciqual. %(brand)s places each entry of your food diary in these tables; the "
                "assistant can use them too."
            ),
        ],
    },
    {
        "version": "v0.4.4",
        "date": None,
        "items": [
            _(
                "The assistant is better protected against hidden instructions: names from food databases are cleaned "
                "before it sees them, every web search question is checked twice for anything about you, and shared "
                "research knowledge is only used once a second search confirmed it or it was approved."
            ),
        ],
    },
    {
        "version": "v0.4.3",
        "date": None,
        "items": [
            _(
                "The assistant remembers what you tell it about yourself and what it finds in your values; every insight "
                "is checked against your values first. On the assistant page you see where each entry comes from."
            ),
            _(
                "Research knowledge is shared: statements the assistant looked up are kept for everyone, but only when "
                "a study or guideline backs them."
            ),
        ],
    },
    {
        "version": "v0.4.2",
        "date": None,
        "items": [
            _("Clearer names: you choose topics, and each topic brings its functions."),
            _(
                "Safer assistant: the part that reads your data never goes on the internet; a separate researcher without "
                "your data looks things up."
            ),
            _(
                "When a form shows an error, what you typed stays. On the phone, empty tiles move to the end of the start "
                "page."
            ),
        ],
    },
    {
        "version": "v0.4.1",
        "date": None,
        "items": [
            _(
                "%(brand)s speaks more plainly and the same everywhere: one name for each thing, fewer technical words, “du” "
                "on every page."
            ),
            _(
                "Easier to tap and to read: bigger buttons and checkboxes, all tabs visible on the phone, better contrast "
                "in dark mode, “Show password” at every password field."
            ),
            _("Under “More” you now always find your data sources and the numbers for help in a crisis."),
        ],
    },
    {
        "version": "v0.4.0",
        "date": None,
        "items": [
            _(
                "New: your assistant, a well-read friend for questions about your health and your data. It works with your "
                "own access to Anthropic (Claude) or OpenAI (ChatGPT); you decide what it may see. The button is at the "
                "bottom right."
            ),
        ],
    },
    {
        "version": "v0.3.5",
        "date": None,
        "items": [
            _(
                "Under Modules and packages you now see which modules your data sources fill, and switch them on with one "
                "tap."
            ),
        ],
    },
    {
        "version": "v0.3.4",
        "date": None,
        "items": [
            _(
                "New widget “Muscle soreness”: tap on a stylised body where your muscles are sore. With Hevy, the muscles "
                "you trained yesterday are marked. Add it on the start page with “Arrange the page” → “+ Widget”."
            ),
        ],
    },
    {
        "version": "v0.3.3",
        "date": None,
        "items": [
            _(
                "New data source YAZIO: your food diary with energy and nutrients, on the same meals page as fddb. "
                "At your own risk, like fddb: please read the notes before connecting."
            ),
        ],
    },
    {
        "version": "v0.3.0",
        "date": None,
        "items": [
            _("“What's new” on the start page: here you see what changed with each update."),
            _("After signing up, a short guided start asks which data sources and which packages you want."),
            _("You can change your email address, also with a second factor: %(brand)s asks for it again first."),
            _(
                "Sign in with a passkey (Face ID, Touch ID, fingerprint or your password manager): under Profile → "
                "Security → Two-factor authentication → Add passkey."
            ),
        ],
    },
    {
        "version": "v0.2.0",
        "date": date(2026, 12, 6),
        "items": [
            _("Welcome to the beta! %(brand)s is open to invited people only."),
            _(
                "With “Tell us” at the top of every page you can report what does not work or what you are missing. If "
                "you like, an image of the page goes along, so we see what you saw."
            ),
            _("Where a second factor is required, %(brand)s now says so instead of leading back to the same page."),
        ],
    },
]


def _number(version: str):
    found = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)(?:-.*)?", version or "")
    return tuple(int(n) for n in found.groups()) if found else None


def shown(running: str | None = None) -> list[dict]:
    """The entries up to the running version, newest first."""
    running = _number(running if running is not None else settings.KINDLY_VERSION)
    return [n for n in NEWS if running is None or _number(n["version"]) <= running]
