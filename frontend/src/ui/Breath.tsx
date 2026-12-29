// The breathing circle: it grows and shrinks at about six breaths a minute. It never starts by itself (DR-22)
// and stops at any time (B08; WCAG 2.2.2); with "reduce motion" only the words change (the stylesheet does that).
import { useState } from "react";
import { translator } from "../app/i18n";
import { messages } from "../app/messages";

const t = translator(messages);

export function Breath() {
  const [state, setState] = useState<"new" | "running" | "paused">("new");
  const running = state === "running";
  return (
    <>
      <div className={running ? "breath" : "breath is-paused"} aria-hidden="true">
        <div className="breath-circle" />
        <p className="breath-in">{t("breatheIn")}</p>
        <p className="breath-out">{t("breatheOut")}</p>
      </div>
      <p>
        <button type="button" aria-pressed={!running} onClick={() => setState(running ? "paused" : "running")}>
          {state === "new" ? t("breathStart") : running ? t("breathPause") : t("breathGoOn")}
        </button>
      </p>
    </>
  );
}
