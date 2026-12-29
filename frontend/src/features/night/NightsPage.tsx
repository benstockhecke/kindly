// The list of nights (DR-08): one line per night and source with a time bar from 18:00 to 12:00, the values the
// sources gave, and "Correct" where a night can be joined or a recording taken out. The day leads to the night's
// course without loading a page.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { amount, clock, minutesText, shortDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { joinNights, NIGHTS_KEY, type NightPart, type NightRow, nightsQuery, separateRecording } from "./api";
import { BAR_MIDNIGHT, BAR_MINUTES, bar } from "./bars";
import { messages } from "./messages";
import { type FixActions, NightsFix } from "./NightsFix";
import "./night.css";

const t = translator(messages);
export const NIGHTS_PATH = "/values/nights/";
const NIGHT_PATH = "/values/nights/$day/";
const FIRST = 14;
const MORE = 30;

function Part({ part }: { part: NightPart }) {
  const times = part.intervals.map((i) => `${clock(i.start)}–${clock(i.end)}`).join(", ");
  const bars = part.intervals.map((i) => bar(i.start, i.end)).filter((found) => found !== null);
  return (
    <>
      <td>{part.source}</td>
      <td className="nights-bar">
        <svg viewBox={`0 0 ${BAR_MINUTES} 12`} preserveAspectRatio="none" role="img" aria-label={times}>
          <line x1={BAR_MIDNIGHT} x2={BAR_MIDNIGHT} y1="0" y2="12" className="nights-midnight" />
          {bars.map(([x, width]) => (
            <rect key={x} x={x} width={width} y="1" height="10" rx="3" />
          ))}
        </svg>
        <span className="nights-times">{times}</span>
      </td>
      <td className="num">{part.minutes === null ? "–" : minutesText(part.minutes)}</td>
      <td className="nights-values">{part.values.map((v) => `${v.name} ${amount(v.value, v)}`).join(" · ")}</td>
    </>
  );
}

function Night({ row, actions }: { row: NightRow; actions: FixActions }) {
  const [first, ...others] = row.parts;
  return (
    <tbody className="night">
      <tr>
        <th scope="rowgroup" rowSpan={row.parts.length}>
          <Link to={NIGHT_PATH} params={{ day: row.day }} title={t("page")}>
            {shortDay(row.day)}
          </Link>
          {!row.main && <span className="badge">{t("nap")}</span>}
        </th>
        {first && <Part part={first} />}
      </tr>
      {others.map((part) => (
        <tr key={part.source}>
          <Part part={part} />
        </tr>
      ))}
      {(row.join_with || row.members.length > 1) && (
        <tr className="nights-fix">
          <td colSpan={5}>
            <NightsFix row={row} actions={actions} />
          </td>
        </tr>
      )}
    </tbody>
  );
}

export function NightsPage() {
  const client = useQueryClient();
  const [limit, setLimit] = useState(FIRST);
  const [notice, setNotice] = useState("");
  const query = useQuery({ ...nightsQuery(limit), placeholderData: (previous) => previous });
  usePage(t("nightsTitle"));

  const change = useMutation({
    mutationFn: (run: () => Promise<unknown>) => run(),
    onMutate: () => setNotice(""),
    onSettled: () => client.invalidateQueries({ queryKey: NIGHTS_KEY }),
  });
  const actions: FixActions = {
    busy: change.isPending,
    join: (groups) => change.mutate(() => joinNights(groups), { onSuccess: () => setNotice(t("joined")) }),
    separate: (record, members) =>
      change.mutate(() => separateRecording(record, members), { onSuccess: () => setNotice(t("separated")) }),
  };

  const list = query.data;
  return (
    <>
      <h1>{t("nightsTitle")}</h1>
      {list && <p>{t(list.has_cpap ? "nightsIntroCpap" : "nightsIntro", { days: list.days })}</p>}
      {list && (
        <p className="linking-note">
          {t("linkingNote", list.method)} <a href="/values/links/settings/">{t("changeMethod")}</a>
        </p>
      )}
      <ul className="messages" role="status" aria-live="polite">
        {notice && <li className="message message-success">{notice}</li>}
        {change.isError && (
          <li className="message message-error" role="alert">
            {t("changeFailed")}
          </li>
        )}
      </ul>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("nightsFailed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!list && query.isPending && <p className="muted">{t("nightsLoading")}</p>}
      {list && list.nights.length === 0 && <p>{t("nightsNone")}</p>}
      {list && list.nights.length > 0 && (
        <section
          className="table-scroll"
          // biome-ignore lint/a11y/noNoninteractiveTabindex: a wide table scrolls by keyboard
          tabIndex={0}
          aria-label={t("nightsTitle")}
        >
          <table className="nights-table">
            <thead>
              <tr>
                <th scope="col">{t("colNight")}</th>
                <th scope="col">{t("colSource")}</th>
                <th scope="col" className="nights-bar">
                  <span className="nights-scale" aria-hidden="true">
                    <span>18</span>
                    <span>0</span>
                    <span>6</span>
                    <span>12</span>
                  </span>
                  <span className="visually-hidden">{t("colTime")}</span>
                </th>
                <th scope="col" className="num">
                  {t("colDuration")}
                </th>
                <th scope="col">{t("colValues")}</th>
              </tr>
            </thead>
            {list.nights.map((row) => (
              <Night key={row.records.join("-")} row={row} actions={actions} />
            ))}
          </table>
        </section>
      )}
      {list && list.total > list.nights.length && (
        <p>
          <button type="button" className="button-secondary" onClick={() => setLimit(list.nights.length + MORE)}>
            {t("nightsMore")}
          </button>
        </p>
      )}
    </>
  );
}
