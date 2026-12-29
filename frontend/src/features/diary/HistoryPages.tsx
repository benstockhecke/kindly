// The course of the diary: a month like the calendar of "My values" (per day mood, energy, the highest
// tension, and what was written), one day with every entry, and the weekly card to take to therapy.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { DIARY_KEY, dayQuery, deleteEntry, monthQuery, weekQuery } from "./api";
import { messages } from "./messages";
import { EntryItem, State } from "./parts";

const t = translator(messages);

export function MonthPage({ m }: { m: string }) {
  const query = useQuery(monthQuery(m));
  usePage(t("title"));
  const month = query.data;
  const value = (label: string, found: number | null | undefined) =>
    found !== null &&
    found !== undefined && (
      <div>
        <dt>{label}</dt>
        <dd>
          {found}
          <span className="muted small">/100</span>
        </dd>
      </div>
    );
  return (
    <>
      <h1>{t("title")}</h1>
      <State query={query} />
      {month && (
        <>
          <div className="month-bar">
            <h2 className="month-title">{month.title}</h2>
            <nav className="month-nav" aria-label={t("months")}>
              <Link
                className="button-secondary button-small"
                to="/mind/diary/history/"
                search={{ m: month.previous.month }}
              >
                ← {month.previous.name}
              </Link>
              {month.following && (
                <Link
                  className="button-secondary button-small"
                  to="/mind/diary/history/"
                  search={{ m: month.following.month }}
                >
                  {month.following.name} →
                </Link>
              )}
              {!month.this_month && (
                <Link className="button-small" to="/mind/diary/history/" search={{}}>
                  {t("thisMonth")}
                </Link>
              )}
            </nav>
          </div>
          <table className="month diary-month">
            <caption className="visually-hidden">{month.title}</caption>
            <thead>
              <tr>
                {month.weekdays.map((name) => (
                  <th key={name} scope="col">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {month.weeks.map((week) => (
                <tr key={week[0]?.day}>
                  {week.map((day) => (
                    <td
                      key={day.day}
                      className={`month-day${day.inside ? "" : " month-day--outside"}${day.today ? " month-day--today" : ""}`}
                    >
                      {day.future ? (
                        <span className="month-date">{day.label}</span>
                      ) : (
                        <Link className="diary-day-link" to="/mind/diary/day/$day/" params={{ day: day.day }}>
                          <span className="month-date">
                            {day.label}
                            {day.today && <span className="badge"> {t("today")}</span>}
                          </span>
                          {(day.mood ?? day.energy ?? day.tension ?? null) !== null && (
                            <dl className="month-values">
                              {value(t("mood"), day.mood)}
                              {value(t("energy"), day.energy)}
                              {value(t("tension"), day.tension)}
                            </dl>
                          )}
                          {day.marks && <span className="diary-day-marks">{day.marks}</span>}
                        </Link>
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted">{t("monthLegend")}</p>
        </>
      )}
    </>
  );
}

export function DayPage({ day }: { day: string }) {
  const client = useQueryClient();
  const query = useQuery(dayQuery(day));
  usePage(t("title"));
  const drop = useMutation({
    mutationFn: deleteEntry,
    onSuccess: () => client.invalidateQueries({ queryKey: DIARY_KEY }),
  });
  const found = query.data;
  return (
    <>
      <h1>{t("title")}</h1>
      <State query={query} />
      <Said outcome={drop.data} />
      {drop.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {found && (
        <>
          <div className="month-bar">
            <h2 className="month-title">{found.title}</h2>
            <nav className="month-nav">
              <Link
                className="button-secondary button-small"
                to="/mind/diary/day/$day/"
                params={{ day: found.previous.day }}
              >
                ← {found.previous.label}
              </Link>
              {found.following && (
                <Link
                  className="button-secondary button-small"
                  to="/mind/diary/day/$day/"
                  params={{ day: found.following.day }}
                >
                  {found.following.label} →
                </Link>
              )}
              <Link className="button-small" to="/mind/diary/history/" search={{ m: found.month }}>
                {t("month")}
              </Link>
            </nav>
          </div>
          {found.entries.length > 0 ? (
            <ul className="diary-entries">
              {found.entries.map((entry) => (
                <EntryItem key={entry.key} entry={entry} busy={drop.isPending} onDelete={drop.mutate} />
              ))}
            </ul>
          ) : (
            <p className="muted">{t("noEntries")}</p>
          )}
          {found.is_today && (
            <p>
              <a href="/mind/diary/">{t("addToday")}</a>
            </p>
          )}
        </>
      )}
    </>
  );
}

export function WeekPage({ w }: { w: number }) {
  const query = useQuery(weekQuery(w));
  const card = query.data;
  usePage(card?.title ?? t("title"));
  return (
    <>
      <h1>{card?.title ?? t("title")}</h1>
      <p className="lead-muted">{t("weekLead")}</p>
      <State query={query} />
      {card && (
        <>
          <p className="no-print">
            <Link to="/mind/diary/week/" search={{ w: card.offset - 1 }}>
              ← {t("previousWeek")}
            </Link>
            {card.offset < 0 && (
              <>
                {" · "}
                <Link to="/mind/diary/week/" search={card.offset + 1 === 0 ? {} : { w: card.offset + 1 }}>
                  {t("nextWeek")} →
                </Link>
              </>
            )}
          </p>
          <div className="week-summary">
            {card.mood !== null && card.mood !== undefined && (
              <span>
                {t("mood")} <strong>{card.mood}</strong>
              </span>
            )}
            {card.instability !== null && card.instability !== undefined && (
              <span title={t("swingsHint")}>
                {t("swings")} <strong>{card.instability}</strong>
              </span>
            )}
            <span>
              {t("moments")} <strong>{card.moments}</strong>
            </span>
          </div>
          {card.rows.length > 0 ? (
            // biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1)
            <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
              <table className="week-card">
                <thead>
                  <tr>
                    <th scope="col" />
                    {card.days.map((name) => (
                      <th key={name} scope="col">
                        {name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {card.rows.map((row) => (
                    <tr key={row.label} className={row.context ? "week-context" : undefined}>
                      <th scope="row">{row.label}</th>
                      {row.cells.map((cell, n) => (
                        <td key={card.days[n]}>{cell}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ) : (
            <p className="muted">{t("noEntriesWeek")}</p>
          )}
          <p className="muted">{t("weekShared")}</p>
        </>
      )}
    </>
  );
}
