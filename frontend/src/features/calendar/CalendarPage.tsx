// The calendar (ADR-0045): the shape of a week, as a list, a week grid or one day. The address says which
// ("?view=", "?w=<weeks from now>", "?d=<day>"); the layout last chosen is remembered on this device.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { calendarView, keepCalendarView } from "../../app/storage";
import { type Outcome, Said } from "../../ui/Said";
import {
  actOnEntry,
  addDays,
  addEntry,
  CALENDAR_KEY,
  type EntryIn,
  editEntry,
  type Item,
  type ItemAction,
  moveEntry,
  type View,
  weekQuery,
} from "./api";
import { DayItem } from "./DayItem";
import { type Draft, EntryForm } from "./EntryForm";
import { LoadRules } from "./LoadRules";
import { messages } from "./messages";
import { WeekGrid } from "./WeekGrid";

const t = translator(messages);
const VIEWS: View[] = ["day", "week", "list"];
const NAMES = { day: "day", week: "week", list: "list" } as const;
export interface CalendarSearch {
  view?: View;
  w?: number;
  d?: string;
}

export function CalendarPage({ search }: { search: CalendarSearch }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const stored = calendarView();
  const view: View = search.view ?? (VIEWS.includes(stored as View) ? (stored as View) : "list");
  useEffect(() => {
    if (search.view) keepCalendarView(search.view);
  }, [search.view]);
  const query = useQuery(weekQuery(search.w ?? 0, search.d));
  usePage(t("title"));
  const week = query.data;
  const [draft, setDraft] = useState<(Draft & { n: number }) | null>(null); // n: the form starts anew
  const form = useRef<HTMLDetailsElement>(null);
  const run = useMutation({
    mutationFn: (job: { send: () => Promise<Outcome>; day?: string }) => job.send(),
    onSuccess: async (outcome, job) => {
      await client.invalidateQueries({ queryKey: CALENDAR_KEY });
      if (!outcome.saved || !job.day) return;
      setDraft(null);
      await navigate({ to: "/calendar/", search: { view, d: job.day } }); // the week (or day) that was changed
    },
  });
  const busy = run.isPending;
  const act = (uid: string, action: ItemAction) => run.mutate({ send: () => actOnEntry(uid, action) });
  const open = (next: Draft) => {
    setDraft((before) => ({ ...next, n: (before?.n ?? 0) + 1 }));
    if (form.current) form.current.open = true;
    form.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  };
  const save = (body: EntryIn, editing: Item | null) => {
    const uid = editing?.uid;
    run.mutate({ send: () => (uid ? editEntry(uid, body) : addEntry(body)), day: body.day });
  };

  const offset = week?.offset ?? 0;
  const chosen = week ? (search.d ?? (offset === 0 ? week.today : (week.days[0]?.day ?? week.today))) : "";
  const chosenDay = week?.days.find((day) => day.day === chosen);
  const formDay = week ? (view === "day" ? chosen : offset === 0 ? week.today : (week.days[0]?.day ?? week.today)) : "";
  const edit = (item: Item) => open({ editing: item, day: formDay, start: "", end: "" });
  const shown = week ? (view === "day" ? (chosenDay ? [chosenDay] : []) : week.days) : [];
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!week && query.isPending && <p className="muted">{t("loading")}</p>}
      {week && (
        <>
          {week.suggested > 0 && (
            <p className="callout" role="status">
              {week.suggested === 1 ? t("oneSuggestion") : t("suggestions", { n: week.suggested })}
            </p>
          )}
          <div className="month-bar">
            <h2 className="month-title">{view === "day" ? (chosenDay?.long ?? "") : week.title}</h2>
            <nav className="cal-views" aria-label={t("view")}>
              {VIEWS.map((name) => (
                <Link
                  key={name}
                  to="/calendar/"
                  search={name === "day" ? { view: name, d: chosen } : { view: name, w: offset }}
                  aria-current={name === view ? "page" : undefined}
                >
                  {t(NAMES[name])}
                </Link>
              ))}
            </nav>
            <nav className="month-nav" aria-label={t("weeks")}>
              {view === "day" ? (
                <>
                  <Link
                    className="button-secondary button-small"
                    to="/calendar/"
                    search={{ view, d: addDays(chosen, -1) }}
                    aria-label={t("previousDay")}
                  >
                    <span aria-hidden="true">←</span>
                  </Link>
                  <Link
                    className="button-secondary button-small"
                    to="/calendar/"
                    search={{ view, d: addDays(chosen, 1) }}
                    aria-label={t("nextDay")}
                  >
                    <span aria-hidden="true">→</span>
                  </Link>
                  {chosen !== week.today && (
                    <Link className="button-small" to="/calendar/" search={{ view, d: week.today }}>
                      {t("today")}
                    </Link>
                  )}
                </>
              ) : (
                <>
                  <Link className="button-secondary button-small" to="/calendar/" search={{ view, w: offset - 1 }}>
                    <span aria-hidden="true">←</span> {t("previousWeek")}
                  </Link>
                  <Link className="button-secondary button-small" to="/calendar/" search={{ view, w: offset + 1 }}>
                    {t("nextWeek")} <span aria-hidden="true">→</span>
                  </Link>
                  {offset !== 0 && (
                    <Link className="button-small" to="/calendar/" search={{ view }}>
                      {t("thisWeek")}
                    </Link>
                  )}
                </>
              )}
            </nav>
          </div>
          {view === "day" && (
            <nav className="cal-strip" aria-label={t("daysOfWeek")}>
              <span className="muted cal-strip-week">{week.week}</span>
              {week.days.map((day) => (
                <Link
                  key={day.day}
                  to="/calendar/"
                  search={{ view, d: day.day }}
                  className={
                    [day.day === chosen ? "is-chosen" : "", day.today ? "is-today" : ""].join(" ").trim() || undefined
                  }
                >
                  <span>{day.short}</span>
                  <strong>{day.number}</strong>
                  {day.items.length > 0 && <i aria-hidden="true" />}
                </Link>
              ))}
            </nav>
          )}
          <details className="diary-card" id="plan-form" ref={form}>
            <summary>
              <span className="h2-like">{draft?.editing ? t("changeEntry") : t("addEntry")}</span>
            </summary>
            <Said outcome={run.data} />
            {run.isError && (
              <p className="note" role="alert">
                {t("notSaved")}
              </p>
            )}
            <EntryForm
              key={`${draft?.n ?? 0}-${formDay}`}
              week={week}
              draft={draft ?? { editing: null, day: formDay, start: "", end: "" }}
              busy={busy}
              onSave={save}
              onCancel={() => setDraft(null)}
            />
          </details>
          {view !== "list" && (
            <>
              <p className="muted small cal-hint">{t("gridHint")}</p>
              <WeekGrid
                week={week}
                days={shown}
                actions={{
                  edit,
                  startAt: (day, start, end) => !draft?.editing && open({ editing: null, day, start, end }),
                  move: (uid, fromDay, day, start) => run.mutate({ send: () => moveEntry(uid, fromDay, day, start) }),
                }}
              />
            </>
          )}
          {view === "day" && chosenDay && chosenDay.items.length > 0 && (
            <section className="cal-day-list">
              <h3>{t("entriesOfDay")}</h3>
              <ul>
                {chosenDay.items.map((item, n) => (
                  // biome-ignore lint/suspicious/noArrayIndexKey: appointments of other calendars have no id
                  <DayItem key={`${item.uid ?? item.title}-${n}`} item={item} busy={busy} act={act} edit={edit} />
                ))}
              </ul>
            </section>
          )}
          {view === "list" && (
            <div className="plan-week">
              {week.days.map((day) => (
                <section key={day.day} className={day.today ? "plan-day plan-day--today" : "plan-day"}>
                  <h3>
                    {day.weekday} <span className="muted">{day.label}</span>
                  </h3>
                  <ul>
                    {day.items.map((item, n) => (
                      // biome-ignore lint/suspicious/noArrayIndexKey: appointments of other calendars have no id
                      <DayItem key={`${item.uid ?? item.title}-${n}`} item={item} busy={busy} act={act} edit={edit} />
                    ))}
                    {day.items.length === 0 && <li className="muted plan-empty">–</li>}
                  </ul>
                </section>
              ))}
            </div>
          )}
          <LoadRules />
          {week.writers.length > 0 && (
            <section className="cal-elsewhere">
              <h2>{t("otherCalendar")}</h2>
              {week.writers.map((writer) => (
                <p key={writer.name}>
                  {writer.connected ? (
                    <>
                      {t("appearsIn", { name: writer.name, brand: boot().brand })}{" "}
                      <a href={writer.url}>{t("settings")}</a>
                    </>
                  ) : (
                    <a href={writer.url}>{t("showIn", { name: writer.name })}</a>
                  )}
                </p>
              ))}
              <p className="muted">
                <small>{t("oneAtATime")}</small>
              </p>
            </section>
          )}
        </>
      )}
    </>
  );
}
