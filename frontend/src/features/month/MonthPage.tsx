// A month as a calendar (ADR-0028): per day the chosen values, every value named in its cell (no abbreviations,
// no colours), per week the average per day. The months change without loading a page; which values are shown is
// kept in the account.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { monthAndYear, monthShort, weekdayName } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { chooseValues, MONTH_KEY, type Month, type MonthWeek, monthQuery } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const MONTH = /^\d{4}-\d{2}$/;
const days = (n: number) => t(n === 1 ? "oneDay" : "days", { n });

interface Cell {
  name: string;
  full: string;
  value: string;
  unit: string;
  count?: number;
}

function Values({ values, counted = false }: { values: Cell[]; counted?: boolean }) {
  return (
    <dl className="month-values">
      {values.map((v) => (
        <div key={v.full} title={v.full}>
          <dt>{v.name}</dt>
          <dd>
            {v.value}
            {v.unit && <span className="tile-unit"> {v.unit}</span>}
            {counted && v.count !== undefined && <span className="month-cover">{days(v.count)}</span>}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function Week({ week }: { week: MonthWeek }) {
  return (
    <tr>
      {week.days.map((d) => (
        <td
          key={d.day}
          className={`month-day${d.inside ? "" : " month-day--outside"}${d.today ? " month-day--today" : ""}`}
        >
          <span className="month-date">
            {Number(d.day.slice(8))}.{!d.inside && ` ${monthShort(d.day)}`}
            {d.today && <span className="badge"> {t("today")}</span>}
          </span>
          {d.values.length > 0 ? (
            <Values values={d.values} />
          ) : (
            !d.future && !d.today && <span className="muted month-none">{t("noValues")}</span>
          )}
        </td>
      ))}
      <td className="month-week">
        <span className="month-date">
          {t("weekNumber", { n: week.number })}
          {week.cover !== null && <span className="month-cover month-cover--inline"> · {days(week.cover)}</span>}
        </span>
        {/* how many days each average rests on: said once when the same for all, else per value */}
        <Values values={week.average} counted={week.cover === null} />
      </td>
    </tr>
  );
}

function Choose({ month, onChosen }: { month: Month; onChosen: () => void }) {
  const [codes, setCodes] = useState(() => month.available.filter((v) => v.checked).map((v) => v.code));
  const save = useMutation({ mutationFn: () => chooseValues(codes), onSuccess: onChosen });
  return (
    <details className="menu month-pick">
      <summary className="button-secondary button-small">{t("chooseValues")}</summary>
      <form
        className="menu-body month-pick-form"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <p className="muted">{t("upTo", { n: month.max_values, brand: boot().brand })}</p>
        {month.available.map((v) => (
          <label key={v.code} className="check">
            <input
              type="checkbox"
              checked={codes.includes(v.code)}
              onChange={(event) =>
                setCodes((before) => (event.target.checked ? [...before, v.code] : before.filter((c) => c !== v.code)))
              }
            />{" "}
            {v.name}
          </label>
        ))}
        {month.available.length === 0 && <p>{t("none")}</p>}
        {save.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <button type="submit" disabled={save.isPending}>
          {t("show")}
        </button>
      </form>
    </details>
  );
}

/** The month a link asks for (?m=2026-11, as the page's addresses were), else this month. */
function firstMonth(): string {
  const asked = new URLSearchParams(window.location.search).get("m") ?? "";
  return MONTH.test(asked) ? asked : "";
}

export function MonthPage() {
  const client = useQueryClient();
  const [month, setMonth] = useState(firstMonth);
  const query = useQuery({ ...monthQuery(month), placeholderData: (previous) => previous });
  const found = query.data;
  const title = found ? monthAndYear(found.first) : t("month");
  usePage(`${title} · ${t("myValues")}`);
  const to = (day: string) => day.slice(0, 7);
  return (
    <>
      <p className="back-link">
        <a href={found?.back ?? "/values/"}>← {t("myValues")}</a>
      </p>
      <h1>{title}</h1>
      <p className="lead-muted">{t("lead")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!found && query.isPending && <p className="muted">{t("loading")}</p>}
      {found && (
        <>
          <div className="month-bar">
            <nav className="month-nav" aria-label={t("months")}>
              <button
                type="button"
                className="button-secondary button-small"
                onClick={() => setMonth(to(found.previous))}
              >
                ← {monthAndYear(found.previous)}
              </button>
              {found.following && (
                <button
                  type="button"
                  className="button-secondary button-small"
                  onClick={() => found.following && setMonth(to(found.following))}
                >
                  {monthAndYear(found.following)} →
                </button>
              )}
              {!found.this_month && (
                <button type="button" className="button-small" onClick={() => setMonth("")}>
                  {t("thisMonth")}
                </button>
              )}
            </nav>
            <Choose
              key={found.available.map((v) => `${v.code}${v.checked ? "+" : ""}`).join()}
              month={found}
              onChosen={() => client.invalidateQueries({ queryKey: MONTH_KEY })}
            />
          </div>
          {found.missing.length > 0 && (
            <p className="muted">
              {t("noneOf")} {found.missing.join(", ")}
            </p>
          )}
          {found.shown ? (
            <table className="month">
              <caption className="visually-hidden">{title}</caption>
              <thead>
                <tr>
                  {found.weekdays.map((day) => (
                    <th key={day} scope="col">
                      {weekdayName(day)}
                    </th>
                  ))}
                  <th scope="col" className="month-week-head">
                    {t("week")}
                    <span className="th-sub">{t("averagePerDay")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {found.weeks.map((week) => (
                  <Week key={week.days[0]?.day} week={week} />
                ))}
              </tbody>
            </table>
          ) : (
            found.missing.length === 0 && <p>{t("none")}</p>
          )}
        </>
      )}
    </>
  );
}
