// Today (ADR-0047): the calendar of the day and what is due, with a tick for an open reminder; below, the entry
// of the day of the person's topics and the ways to calendar, diary and plan.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { translator } from "../../app/i18n";
import { type BodyOf, markDone, START_KEY } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function TodayWidget({ body }: { body: BodyOf<"today"> }) {
  const client = useQueryClient();
  const done = useMutation({
    mutationFn: markDone,
    onSettled: () => client.invalidateQueries({ queryKey: START_KEY }),
  });
  return (
    <>
      {body.lines.length > 0 ? (
        <ul className="today-list">
          {body.lines.map((line) => (
            <li key={`${line.time}-${line.title}-${line.done?.uid ?? ""}`} className={line.later ? "muted" : undefined}>
              <span className="plan-time">{line.time}</span>
              {line.href ? (
                <a href={line.href}>{line.title}</a>
              ) : (
                <span>
                  {line.title}
                  {line.status === "suggested" && <span className="muted small"> ({t("suggested")})</span>}
                  {line.status === "done" && " ✓"}
                </span>
              )}
              {line.done && (
                <button
                  type="button"
                  className="link-button today-done"
                  aria-label={`${t("markDone")}: ${line.title}`}
                  disabled={done.isPending}
                  onClick={() => line.done && done.mutate(line.done)}
                >
                  ✓
                </button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">{t("todayNothing")}</p>
      )}
      {done.isError && (
        <p className="note" role="alert">
          {t("doneFailed")}
        </p>
      )}
      <div className="today-actions">
        {body.daily.map((link) => (
          <a key={link.href} className="button-small" href={link.href}>
            {link.label}
          </a>
        ))}
        <a className="button-secondary button-small" href={body.calendar}>
          {t("calendar")}
        </a>
        <a className="button-secondary button-small" href={body.diary}>
          {t("diary")}
        </a>
        <a className="button-secondary button-small" href={body.plan}>
          {t("myPlan")}
        </a>
      </div>
    </>
  );
}
