// One value: what it is, a summary in numbers as people read them, its large chart and every day as a table with
// the source that counts and what the other sources say. The chart is drawn by the site's script for it
// (static/js/values.js: window.kindlyValueChart) into the markup of this page, with the person's own axis.
import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { boot } from "../../app/boot";
import { numericDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type ValueHistory, valueQuery } from "./api";
import { Mark } from "./Mark";
import { messages } from "./messages";

const t = translator(messages);
const RANGES: [days: number, name: "days30" | "days90" | "year" | "everything"][] = [
  [30, "days30"],
  [90, "days90"],
  [365, "year"],
  [0, "everything"],
];

function Chart({ value }: { value: ValueHistory }) {
  const chart = value.chart as { sparse?: boolean; reference?: unknown };
  useEffect(() => {
    // the site's script finds the markup below by its data attributes and draws into it
    (window as unknown as { kindlyValueChart?: (data: unknown) => void }).kindlyValueChart?.(value.chart);
  }, [value.chart]);
  return (
    <>
      <div className="filters" data-chart-controls hidden>
        {/* biome-ignore lint/a11y/useSemanticElements: a group of toggle buttons, not a form's fieldset */}
        <div className="chips" role="group" aria-label={t("period")}>
          {RANGES.map(([days, name]) => (
            <button key={days} type="button" className="chip" data-range={days} aria-pressed={days === 365}>
              {t(name)}
            </button>
          ))}
        </div>
        <p className="chart-legend">
          {chart.sparse ? (
            <>
              <span className="legend-dot" /> {t("measured")}
            </>
          ) : (
            <>
              <span className="legend-line legend-line--context" /> {t("dailyValue")}{" "}
              <span className="legend-line legend-line--mean" /> {t("mean7")}
            </>
          )}
          {Boolean(chart.reference) && (
            <>
              {" "}
              <span className="legend-band" /> {t("labRange")}
            </>
          )}
        </p>
      </div>
      <div className="chart" data-chart data-label={value.name} />
    </>
  );
}

function Shown({ value }: { value: ValueHistory }) {
  const s = value.summary;
  return (
    <>
      {value.about && <p className="lead">{value.about}</p>}
      <p className="lead-muted">
        {t(s.count === 1 ? "summaryOne" : "summaryMany", {
          n: s.count,
          first: numericDay(s.first),
          last: numericDay(s.last),
          low: s.low,
          high: s.high,
        })}
        {value.unit && ` ${t("unit")}: ${value.unit}.`}
      </p>
      {s.recent && (
        <p className="lead">
          <strong>{t("recent", s.recent)}</strong>
        </p>
      )}
      <Chart value={value} />
      <details className="value-table">
        <summary>{t("asTable")}</summary>
        <p className="secondary-link">{t("severalSources", { brand: boot().brand })}</p>
        <table>
          <thead>
            <tr>
              <th scope="col">{t("colDay")}</th>
              <th scope="col">{t("colValue")}</th>
              <th scope="col">{t("colSource")}</th>
              <th scope="col">{t("colOthers")}</th>
            </tr>
          </thead>
          <tbody>
            {value.rows.map((row) => (
              <tr key={row.day}>
                <td className="nowrap">{numericDay(row.day)}</td>
                <td className="num">
                  {row.value} {value.unit}
                </td>
                <td>{row.mark && <Mark mark={row.mark} />}</td>
                <td>
                  {row.others.length > 0 ? row.others.map((other) => `${other.label}: ${other.value}`).join("; ") : "–"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}

export function ValuePage({ code }: { code: string }) {
  const query = useQuery(valueQuery(code));
  const value = query.data;
  usePage(value?.name ?? t("title"));
  return (
    <>
      <p className="back-link">
        <a href={value?.back ?? "/values/"}>← {t("title")}</a>
      </p>
      {/* the code only as a tooltip, not as text (DR-09) */}
      <h1 title={code}>{value?.name ?? t("title")}</h1>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("valueFailed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!value && query.isPending && <p className="muted">{t("valueLoading")}</p>}
      {value && <Shown key={value.code} value={value} />}
    </>
  );
}
