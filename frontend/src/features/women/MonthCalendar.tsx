// The calendar of bleeding: a month with period, spotting, expected days and days with other entries. Accessible
// (ADR-0086): weekday heads, and the state of each day in words, not by colour alone.
import { Link } from "@tanstack/react-router";
import { translator } from "../../app/i18n";
import type { Calendar, Search } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function MonthCalendar({
  calendar,
  path,
  search,
}: {
  calendar: Calendar;
  path: "/women/" | "/women/menopause/";
  search: Search;
}) {
  const jump = search.tab ? { hash: "calendar" } : {}; // on the menopause page the calendar is folded below
  const month = (m: string): Search => ({ ...(search.tab ? { tab: search.tab } : {}), m });
  return (
    <>
      <div className="month-bar">
        <h2 className="month-title">{calendar.title}</h2>
        <nav className="month-nav">
          <Link className="button-secondary button-small" to={path} search={month(calendar.previous.month)} {...jump}>
            ← {calendar.previous.name}
          </Link>
          <Link className="button-secondary button-small" to={path} search={month(calendar.following.month)} {...jump}>
            {calendar.following.name} →
          </Link>
        </nav>
      </div>
      <table className="month women-month">
        <caption className="visually-hidden">
          {t("calendar")} {calendar.title}
        </caption>
        <thead>
          <tr>
            {calendar.weekdays.map((weekday) => (
              <th key={weekday.long} scope="col">
                <abbr title={weekday.long}>{weekday.short}</abbr>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {calendar.weeks.map((week) => (
            <tr key={week[0]?.day}>
              {week.map((day) => {
                const state = [
                  day.state === "period" ? t("period") : day.state === "spotting" ? t("spotting") : "",
                  day.predicted ? t("expected") : "",
                  day.marks ? t("withEntries") : "",
                ]
                  .filter(Boolean)
                  .join(" ");
                const classes = [
                  "month-day",
                  day.inside ? "" : "month-day--outside",
                  day.today ? "month-day--today" : "",
                  day.state ? `is-${day.state}` : "",
                  day.predicted ? "is-predicted" : "",
                ];
                return (
                  <td
                    key={day.day}
                    className={classes.filter(Boolean).join(" ")}
                    aria-current={day.today ? "date" : undefined}
                  >
                    {day.future ? (
                      <span className="month-date">{day.label}</span>
                    ) : (
                      <Link
                        to={path}
                        search={{ ...(search.tab ? { tab: search.tab } : {}), d: day.day, m: calendar.month }}
                        hash="day"
                      >
                        <span className="month-date">{day.label}</span>
                        {day.marks && (
                          <span className="muted small" aria-hidden="true">
                            {" "}
                            •
                          </span>
                        )}
                      </Link>
                    )}
                    {state && <span className="visually-hidden"> {state}</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small calendar-legend">
        <span>
          <span className="legend-box is-period" aria-hidden="true" /> {t("period")}
        </span>{" "}
        <span>
          <span className="legend-box is-spotting" aria-hidden="true" /> {t("spotting")}
        </span>{" "}
        <span>
          <span className="legend-box is-predicted" aria-hidden="true" /> {t("expected")}
        </span>{" "}
        <span>
          <span aria-hidden="true">•</span> {t("withEntries")}
        </span>
      </p>
    </>
  );
}
