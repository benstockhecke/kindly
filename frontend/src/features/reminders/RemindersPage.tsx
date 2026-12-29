// The reminders (ADR-0048): what is due today with "done" and "not today", the person's reminders (own ones, and
// those a medication, a task or a questionnaire brought: changed there), and a new one. kindly reminds under
// "Today" and, if wanted, by an email that never says what it is about.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { changeReminder, type Due, REMINDERS_KEY, type Reminders, remindersQuery, settle } from "./api";
import { messages } from "./messages";
import { NewReminder } from "./NewReminder";
import "./reminders.css";

const t = translator(messages);

function Today({
  today,
  busy,
  onSettle,
}: {
  today: Due[];
  busy: boolean;
  onSettle: (due: Due, state: "done" | "dismissed") => void;
}) {
  return (
    <section>
      <h2>{t("today")}</h2>
      <ul className="today-list">
        {today.map((due) => (
          <li key={`${due.uid}-${due.time}`}>
            <span className="plan-time">{due.time}</span>
            <a href={due.url}>{due.title}</a>
            {due.state === "done" && <span className="badge badge--ok">{t("done")}</span>}
            {due.state === "dismissed" && <span className="badge">{t("putAside")}</span>}
            {due.state === "open" && (
              <span className="reminder-actions">
                <button
                  type="button"
                  className="link-button"
                  aria-label={t("doneNamed", due)}
                  disabled={busy}
                  onClick={() => onSettle(due, "done")}
                >
                  ✓ {t("done")}
                </button>
                <button
                  type="button"
                  className="link-button"
                  aria-label={t("notTodayNamed", due)}
                  disabled={busy}
                  onClick={() => onSettle(due, "dismissed")}
                >
                  {t("notToday")}
                </button>
              </span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function Rows({
  found,
  busy,
  onChange,
}: {
  found: Reminders;
  busy: boolean;
  onChange: (uid: string, action: "toggle" | "email" | "delete") => void;
}) {
  if (found.rows.length === 0) return <p className="muted">{t("none")}</p>;
  return (
    <ul className="plan-suggest-list">
      {found.rows.map((row) => {
        const button = (action: "toggle" | "email" | "delete", text: string) => (
          <button
            type="button"
            className="link-button"
            aria-label={t("of", { title: row.title, action: text })}
            disabled={busy}
            onClick={() => onChange(row.uid, action)}
          >
            {text}
          </button>
        );
        return (
          <li key={row.uid} className={row.active ? undefined : "muted"}>
            <strong>{row.title}</strong>{" "}
            <span className="muted">
              {row.times.join(", ")} · {row.days}
              {row.by_email && ` · ${t("alsoEmail")}`}
              {!row.active && ` · ${t("paused")}`}
            </span>{" "}
            <span className="reminder-actions">
              {button("toggle", t(row.active ? "pause" : "resume"))}
              {button("email", t(row.by_email ? "noEmail" : "alsoEmail"))}
              {row.own ? (
                button("delete", t("delete"))
              ) : (
                <a className="link-button" href={row.url}>
                  {t("changeThere")}
                </a>
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function RemindersPage() {
  const client = useQueryClient();
  const query = useQuery(remindersQuery());
  usePage(t("title"));
  const change = useMutation({
    mutationFn: (run: () => Promise<{ said: { level: string; text: string; html: boolean }[] } | unknown>) => run(),
    onSettled: () => client.invalidateQueries({ queryKey: REMINDERS_KEY }),
  });
  const found = query.data;
  const said = change.data as Parameters<typeof Said>[0]["outcome"];
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead", { brand: boot().brand })}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!found && query.isPending && <p className="muted">{t("loading")}</p>}
      {said && "said" in said && <Said outcome={said} />}
      {change.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {found && found.today.length > 0 && (
        <Today
          today={found.today}
          busy={change.isPending}
          onSettle={(due, state) => change.mutate(() => settle(due, state))}
        />
      )}
      {found && (
        <>
          <section>
            <h2>{t("yours")}</h2>
            <Rows
              found={found}
              busy={change.isPending}
              onChange={(uid, action) => change.mutate(() => changeReminder(uid, action))}
            />
          </section>
          <NewReminder found={found} />
        </>
      )}
    </>
  );
}
