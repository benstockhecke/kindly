// The texts of the drinks diary and of "Smoke-free". Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  save: { de: "Speichern" },
  today: { de: "Heute" },
  sleep: { de: "Schlaf" },
  tryOut: { de: "Ausprobieren" },
  toTrials: { de: "Zu den Selbstversuchen" },
  // drinks
  drinks: { de: "Getränke" },
  drinksLead: {
    de: {
      du: "Notier, was du getrunken hast, in Standardgläsern. Deine Nächte stehen daneben. Ohne Bewertung: Was du daraus machst, entscheidest du.",
      sie: "Notieren Sie, was Sie getrunken haben, in Standardgläsern. Ihre Nächte stehen daneben. Ohne Bewertung: Was Sie daraus machen, entscheiden Sie.",
    },
  },
  dayBefore: { de: "Tag davor" },
  dayAfter: { de: "Tag danach" },
  nothing: { de: "An diesem Tag nichts" },
  notedNothing: { de: "Notiert: an diesem Tag nichts." },
  lastWeeks: { de: "Die letzten Wochen" },
  noEntries: { de: "keine Einträge" },
  standardGlass: {
    de: {
      du: "Ein Standardglas enthält etwa 10 g Alkohol: ein kleines Bier (0,25 l), ein kleines Glas Wein (0,1 l) oder ein Schnaps. Wenn du Getränke in deinem Ernährungstagebuch (fddb) notierst, übernimmt {brand} den Alkohol von dort an Tagen ohne Eintrag hier.",
      sie: "Ein Standardglas enthält etwa 10 g Alkohol: ein kleines Bier (0,25 l), ein kleines Glas Wein (0,1 l) oder ein Schnaps. Wenn Sie Getränke in Ihrem Ernährungstagebuch (fddb) notieren, übernimmt {brand} den Alkohol von dort an Tagen ohne Eintrag hier.",
    },
  },
  evenings: { de: "Abende und die Nächte danach" },
  evening: { de: "Abends" },
  alcohol: { de: "Alkohol" },
  hrv: { de: "HRV" },
  resting: { de: "Ruhepuls" },
  nightAfter: {
    de: {
      du: "Die Nacht ist die nach dem Abend. Auf der Analyse-Seite zeigt {brand}, ob sich deine Nächte nach Abenden mit Alkohol von den anderen unterscheiden; dass Alkohol am Abend den Puls in der Nacht erhöht und die HRV senkt, ist bekannt und steht dort deshalb als erwartbarer Zusammenhang.",
      sie: "Die Nacht ist die nach dem Abend. Auf der Analyse-Seite zeigt {brand}, ob sich Ihre Nächte nach Abenden mit Alkohol von den anderen unterscheiden; dass Alkohol am Abend den Puls in der Nacht erhöht und die HRV senkt, ist bekannt und steht dort deshalb als erwartbarer Zusammenhang.",
    },
  },
  counselling: {
    de: {
      du: "Wenn du mit jemandem über Alkohol sprechen möchtest: Dafür sind Beratungsstellen da, meist kostenlos, anonym und unverbindlich; eine in deiner Nähe findest du unter suchthilfeverzeichnis.de. Die Sucht & Drogen Hotline ist Tag und Nacht unter 01806 313031 erreichbar (20 Cent pro Anruf).",
      sie: "Wenn Sie mit jemandem über Alkohol sprechen möchten: Dafür sind Beratungsstellen da, meist kostenlos, anonym und unverbindlich; eine in Ihrer Nähe finden Sie unter suchthilfeverzeichnis.de. Die Sucht & Drogen Hotline ist Tag und Nacht unter 01806 313031 erreichbar (20 Cent pro Anruf).",
    },
  },
  scrollable: { de: "Verschiebbare Tabelle" },
  // smoke-free
  smokefree: { de: "Rauchfrei" },
  yourStop: {
    de: {
      du: "Dein Stopp: {day}. So haben sich deine Werte seitdem entwickelt.",
      sie: "Ihr Stopp: {day}. So haben sich Ihre Werte seitdem entwickelt.",
    },
  },
  means: {
    de: {
      du: "Mittelwerte seit dem Stopp / in den vier Wochen davor. Dein eigener Verlauf, ohne Bewertung.",
      sie: "Mittelwerte seit dem Stopp / in den vier Wochen davor. Ihr eigener Verlauf, ohne Bewertung.",
    },
  },
  valuesLater: { de: "Ruhepuls, HRV und Schlaf erscheinen hier, sobald es Werte von vor und seit dem Stopp gibt." },
  stopDate: {
    de: { du: "Dein Stopp-Datum", sie: "Ihr Stopp-Datum" },
  },
  stopDay: { de: "Tag des Stopps" },
  alsoPast: { de: "Er kann auch in der Vergangenheit liegen." },
  craving: { de: "Verlangen zu rauchen, von 0 (keins) bis 10 (sehr stark)" },
  smoked: { de: "Heute geraucht (optional)" },
  cravings: { de: "Verlangen der letzten zwei Wochen" },
  newStop: { de: "Ein neues Stopp-Datum" },
  saveNewStop: { de: "Neues Stopp-Datum speichern" },
});
