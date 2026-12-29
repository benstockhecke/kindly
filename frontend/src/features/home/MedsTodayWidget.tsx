// Medications today (request, 2026-12-15: the planned intakes of today, ticked off with one tap; none taken when needed.
// One taken by itself (the medication counts as taken unless the person says otherwise) offers only "forgotten".
// The answers go to the medications' API; what they mean the server decides (meds/views.py: act).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { translator } from "../../app/i18n";
import { answerIntake, type BodyOf, START_KEY } from "./api";
import { medsMessages as messages } from "./medsMessages";

const t = translator(messages);

export function MedsTodayWidget({ body }: { body: BodyOf<"meds_today"> }) {
  const client = useQueryClient();
  const answer = useMutation({
    mutationFn: (job: { uid: string; action: "taken" | "skipped" | "open"; slot: string }) =>
      answerIntake(job.uid, job.action, job.slot, body.today),
    onSettled: () => client.invalidateQueries({ queryKey: START_KEY }),
  });
  if (body.lines.length === 0) {
    return (
      <p className="muted">
        {t("medsNone")} <a href={body.href}>{t("medsPage")}</a>
      </p>
    );
  }
  const busy = answer.isPending;
  return (
    <>
      <ul className="meds-today">
        {body.lines.map((line) => {
          const what = `${line.slot} ${line.label}`;
          const send = (action: "taken" | "skipped" | "open") =>
            answer.mutate({ uid: line.uid, action, slot: line.slot });
          return (
            <li
              key={`${line.uid}-${line.slot}`}
              className={line.later && line.state === "open" ? "meds-today-line muted" : "meds-today-line"}
            >
              <span className="plan-time">{line.slot}</span>
              <span className="meds-today-what">
                <strong>{line.label}</strong>
                {line.dose && <span className="muted small"> · {line.dose}</span>}
                {line.supplement && <span className="muted small"> · {t("medsSupplement")}</span>}
              </span>
              {line.state === "open" && (
                <>
                  <button
                    type="button"
                    className="button-small meds-today-tick"
                    aria-label={t("medsTookNamed", { what })}
                    disabled={busy}
                    onClick={() => send("taken")}
                  >
                    ✓
                  </button>
                  <button
                    type="button"
                    className="link-button"
                    aria-label={t("medsSkipNamed", { what })}
                    disabled={busy}
                    onClick={() => send("skipped")}
                  >
                    {t("medsSkip")}
                  </button>
                </>
              )}
              {line.state === "taken" && (
                <span className="badge badge--ok">{line.assumed ? t("medsAssumed") : t("medsTaken")}</span>
              )}
              {line.state === "skipped" && <span className="badge">{t("medsNotTaken")}</span>}
              {line.assumed ? (
                <button
                  type="button"
                  className="link-button"
                  aria-label={t("medsForgotNamed", { what })}
                  disabled={busy}
                  onClick={() => send("skipped")}
                >
                  {t("medsForgot")}
                </button>
              ) : (
                line.state !== "open" && (
                  <button
                    type="button"
                    className="link-button"
                    aria-label={t("medsUndoNamed", { what })}
                    disabled={busy}
                    onClick={() => send("open")}
                  >
                    {t("medsUndo")}
                  </button>
                )
              )}
            </li>
          );
        })}
      </ul>
      {answer.isError && (
        <p className="note" role="alert">
          {t("doneFailed")}
        </p>
      )}
      <p className="today-actions">
        <a className="button-secondary button-small" href={body.href}>
          {t("medsPage")}
        </a>
      </p>
    </>
  );
}
