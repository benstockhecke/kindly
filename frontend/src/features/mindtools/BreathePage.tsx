// The breathing exercise: the breathing circle (ui/Breath.tsx) with what it is good for.
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Breath } from "../../ui/Breath";
import { messages } from "./messages";

const t = translator(messages);

export function BreathePage() {
  usePage(t("breatheSlowly"));
  return (
    <>
      <h1>{t("breatheSlowly")}</h1>
      <p className="lead-muted">{t("breatheLead")}</p>
      <Breath />
      <p className="muted">{t("breatheHint")}</p>
    </>
  );
}
