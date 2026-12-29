// The texts of "Energy and strain". Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Energie und Belastung" },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  howMuch: {
    de: { du: "Wie viel Energie hast du gerade?", sie: "Wie viel Energie haben Sie gerade?" },
  },
  oneTap: {
    de: {
      du: "Ein Tippen reicht. Es landet in deinem Tagebuch.",
      sie: "Ein Tippen reicht. Es landet in Ihrem Tagebuch.",
    },
  },
  hint: {
    de: {
      du: "Gestern war ein Tag mit großer Belastung. Nach solchen Tagen war deine Energie oft niedriger. Vielleicht tut dir heute weniger gut.",
      sie: "Gestern war ein Tag mit großer Belastung. Nach solchen Tagen war Ihre Energie oft niedriger. Vielleicht tut Ihnen heute weniger gut.",
    },
  },
  twoWeeks: { de: "Die letzten zwei Wochen" },
  day: { de: "Tag" },
  steps: { de: "Schritte" },
  above: { de: "Minuten über {n}/min" },
  energy: { de: "Energie" },
  mood: { de: "Stimmung" },
  afterStrain: { de: "Die Tage nach großer Belastung" },
  asItWas: { de: "Beschrieben, wie es war, keine Vorhersage." },
  ownLimit: {
    de: { du: "Deine eigene Pulsgrenze", sie: "Ihre eigene Pulsgrenze" },
  },
  limitHint: {
    de: {
      du: "Wenn du oder deine Ärztin eine Grenze für deinen Puls festgelegt habt, trag sie hier ein; die Tabelle zeigt dann die Minuten darüber, aus dem Puls über den Tag von deiner Uhr. {brand} schlägt keine Grenze vor.",
      sie: "Wenn Sie oder Ihre Ärztin eine Grenze für Ihren Puls festgelegt haben, tragen Sie sie hier ein; die Tabelle zeigt dann die Minuten darüber, aus dem Puls über den Tag von Ihrer Uhr. {brand} schlägt keine Grenze vor.",
    },
  },
  limit: { de: "Grenze (Schläge pro Minute)" },
  save: { de: "Speichern" },
  scrollable: { de: "Verschiebbare Tabelle" },
});
