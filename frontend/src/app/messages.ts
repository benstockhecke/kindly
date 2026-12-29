// Texts of the shell itself.
import { defineMessages } from "./i18n";

export const messages = defineMessages({
  notFound: { de: "Diese Seite gibt es nicht." },
  toStart: { de: "Zur Startseite" },
  crashed: {
    de: {
      du: "Hier ist etwas schiefgegangen. Bitte lade die Seite neu.",
      sie: "Hier ist etwas schiefgegangen. Bitte laden Sie die Seite neu.",
    },
  },
  reload: { de: "Neu laden" },
  // the slider of the diary (ui/Slider.tsx)
  nothingChosen: { de: "noch nichts gewählt" },
  moveSlider: {
    de: {
      du: "Bewege den Regler: Hier erscheinen Beispiele zu jedem Schritt.",
      sie: "Bewegen Sie den Regler: Hier erscheinen Beispiele zu jedem Schritt.",
    },
  },
  notGiven: { de: "keine Angabe" },
  // the example of what a page looks like with values (ui/Example.tsx)
  exampleLabel: {
    de: { du: "Beispiel, nicht deine Werte", sie: "Beispiel, nicht Ihre Werte" },
  },
  exampleCaption: {
    de: {
      du: "So sieht es aus, wenn du Werte hast (ein Beispiel, nicht deine Daten)",
      sie: "So sieht es aus, wenn Sie Werte haben (ein Beispiel, nicht Ihre Daten)",
    },
  },
  exSleep: { de: "Schlaf" },
  exPulse: { de: "Ruhepuls" },
  exSteps: { de: "Schritte" },
  exWeight: { de: "Gewicht" },
  // the breathing circle (ui/Breath.tsx)
  breatheIn: { de: "einatmen" },
  breatheOut: { de: "ausatmen" },
  breathPause: { de: "Anhalten" },
  breathGoOn: { de: "Weiter" },
  breathStart: { de: "Starten" },
  // offline use (ADR-0163): an entry made without a network
  offlineQueued: {
    de: {
      du: "Ohne Verbindung gespeichert, verschlüsselt auf diesem Gerät. Es wird gesendet, sobald du wieder online bist und entsperrst.",
      sie: "Ohne Verbindung gespeichert, verschlüsselt auf diesem Gerät. Es wird gesendet, sobald Sie wieder online sind und entsperren.",
    },
  },
});
