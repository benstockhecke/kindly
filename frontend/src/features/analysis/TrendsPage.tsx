// The trends tab (ADR-0026): the striking trends of the day and the trends the person watches. Every card shows
// one value with its moving average and trend line over a period the person chooses; the server computes
// (analysis/boards.py), the site's chart library draws, and the sentence under the name is built from the numbers
// of that chart, so that it always says what the chart shows.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useCallback, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { chartKit, type ValueMeta } from "../../ui/charts";
import { Drawn } from "../../ui/Drawn";
import { ANALYSIS_KEY, chartData, saveSize, saveTrends, type Trends, trendsQuery, type Watched } from "./api";
import { Html, Loading, Tabs } from "./Frame";
import { messages } from "./messages";

const t = translator(messages);
const DAY = 86_400_000;
const SHORT = 120; // days: up to here the moving average is a week, beyond it four weeks
const WEEK = 7;
const MONTH = 28;
const YEAR = 365;
const DEFAULT_DAYS = 90;

interface TrendNumbers {
  words: string;
  slope: number;
  change: number;
  low: number;
  high: number;
  p: number;
}
interface LineChart {
  series: { trend?: TrendNumbers | null }[];
  values: ValueMeta[];
}
interface Answer {
  data: { charts: { c1: LineChart }; periods: unknown[] };
}

const iso = (time: number) => new Date(time).toISOString().slice(0, 10);
const chip = (days: number) =>
  !days ? t("all") : days % YEAR === 0 ? `${days / YEAR} ${t("yearShort")}` : `${days} ${t("dayShort")}`;

function today(): number {
  const now = new Date();
  return Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
}

/** The configuration of one trend card: the value over the period, its moving average and Sen's line. */
export function trendConfig(code: string, days: number, firstDay: string, last: number) {
  const first = Date.parse(`${firstDay}T00:00:00Z`);
  const start = days ? Math.max(first, last - (days - 1) * DAY) : first;
  return {
    periods: [{ start: iso(start), end: iso(last) }],
    charts: [
      {
        id: "c1",
        type: "line",
        values: [{ f: code, t: "none" }],
        ma: [days && days <= SHORT ? WEEK : MONTH],
        trend: true,
        filter: "all",
        res: "day",
        width: 3,
      },
    ],
  };
}

/** The trend in a sentence: direction, period, change per 30 days and in all, its range and p. */
function sentence(chart: LineChart, days: number): string {
  const kit = chartKit();
  const period = days ? t("lastDays", { n: days }) : t("allData");
  const trend = chart.series[0]?.trend;
  const meta = chart.values[0];
  if (!kit || !meta) return period;
  const texts = kit.i18n();
  if (!trend) return `${period}: ${texts.trendFew ?? ""}`;
  const digits = meta.decimals + 1;
  const unit = kit.unitAfter(meta) ? ` ${meta.unit}` : "";
  // durations and times of day in minutes and hours ("−48 min", "+1 h 12 min"), other values as numbers
  const timed = Boolean(meta.clock || meta.duration);
  const signed = (value: number, decimals: number) =>
    timed ? kit.amount(value, meta, decimals, true) : (value > 0 ? "+" : "") + kit.number(value, decimals);
  const p = trend.p < 0.001 ? `< ${kit.number(0.001, 3)}` : `= ${kit.number(trend.p, trend.p < 0.01 ? 3 : 2)}`;
  return `${trend.words} ${period}: ${signed(trend.slope, digits)}${unit} ${texts.per30 ?? ""}, ${t("inAll")} ${signed(trend.change, meta.decimals)}${unit} (${texts.range95 ?? ""} ${signed(trend.low, digits)} … ${signed(trend.high, digits)}; p ${p})`;
}

function TrendCard(props: {
  code: string;
  name: string;
  days: number;
  text: string; // until the chart's own numbers are there
  page: Trends;
  action: "watch" | "watched" | "unwatch";
  onDays?: (days: number) => void;
  onAction: (days: number) => void;
  failed: boolean;
}) {
  const { code, name, page } = props;
  const [days, setDays] = useState(props.days);
  const query = useQuery({
    queryKey: [...ANALYSIS_KEY, "trend", code, days, page.first_day],
    queryFn: ({ signal }) => chartData(trendConfig(code, days, page.first_day, today()), signal) as Promise<Answer>,
    placeholderData: (before) => before,
    staleTime: 5 * 60 * 1000,
  });
  const answer = query.data;
  const draw = useCallback(
    (library: Parameters<Parameters<typeof Drawn>[0]["draw"]>[0], holder: HTMLElement) => {
      if (!answer) return;
      const chart = answer.data.charts.c1;
      library.line(holder, chart, answer.data.periods, { quiet: true, noStats: true });
      library.describe(holder, chart, answer.data.periods, true);
    },
    [answer],
  );
  const text = props.failed
    ? t("notSaved")
    : answer && !query.isPlaceholderData
      ? sentence(answer.data.charts.c1, days)
      : props.text;
  return (
    <article className="board-card trend-box">
      <header className="board-card-head">
        <div className="board-card-titles">
          <h3 className="board-card-title">{name}</h3>
          <p className="board-card-sub trend-text">{text}</p>
        </div>
        <div className="board-card-actions">
          {props.action === "watched" && <span className="trend-badge">{t("watched")}</span>}
          {props.action === "watch" && (
            <button type="button" className="button-secondary button-small" onClick={() => props.onAction(days)}>
              {t("watch")}
            </button>
          )}
          {props.action === "unwatch" && (
            <button
              type="button"
              className="icon-button"
              aria-label={`${t("stopWatching")}: ${name}`}
              title={t("stopWatching")}
              onClick={() => props.onAction(days)}
            >
              ×
            </button>
          )}
        </div>
      </header>
      {/* biome-ignore lint/a11y/useSemanticElements: a row of chips, not a form group with a legend */}
      <div className="chips trend-periods" role="group" aria-label={`${t("period")}: ${name}`}>
        {page.periods.map((option) => (
          <button
            key={option}
            type="button"
            className="chip"
            aria-pressed={option === days}
            onClick={() => {
              setDays(option);
              props.onDays?.(option);
            }}
          >
            {chip(option)}
          </button>
        ))}
      </div>
      {query.isError ? (
        <div className="board-card-body">{t("noValues")}</div>
      ) : (
        <Drawn className="board-card-body" draw={draw} busy={query.isFetching} />
      )}
    </article>
  );
}

function AddTrend({ page, onAdd, failed }: { page: Trends; onAdd: (item: Watched) => void; failed: boolean }) {
  const [code, setCode] = useState("");
  const [days, setDays] = useState(DEFAULT_DAYS);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (code) onAdd({ code, days });
    setCode("");
  };
  return (
    <form className="trend-add" onSubmit={submit}>
      <label htmlFor="id_trend_value">{t("value")}</label>
      <select id="id_trend_value" required value={code} onChange={(event) => setCode(event.target.value)}>
        <option value="">–</option>
        {page.options.map((area) => (
          <optgroup key={area.area} label={area.area}>
            {area.values.map((value) => (
              <option key={value.code} value={value.code}>
                {value.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      <label htmlFor="id_trend_days">{t("period")}</label>
      <select id="id_trend_days" value={days} onChange={(event) => setDays(Number(event.target.value))}>
        {page.periods.map((option) => (
          <option key={option} value={option}>
            {option ? t("nDays", { n: option }) : t("all")}
          </option>
        ))}
      </select>
      <button type="submit">{t("watchTrend")}</button>
      <span className="board-status" role="status">
        {failed ? t("notSaved") : ""}
      </span>
    </form>
  );
}

export function TrendsPage() {
  const client = useQueryClient();
  const query = useQuery(trendsQuery());
  const [failed, setFailed] = useState(false);
  usePage(`${t("trendsTitle")} · ${t("analyses")}`);
  const page = query.data;
  const again = () => client.invalidateQueries({ queryKey: [...ANALYSIS_KEY, "trends"] });
  const store = useMutation({
    mutationFn: saveTrends,
    onSuccess: again,
    onError: () => setFailed(true),
    onMutate: () => setFailed(false),
  });
  const size = useMutation({
    mutationFn: saveSize,
    onSuccess: again,
    onError: () => setFailed(true),
    onMutate: () => setFailed(false),
  });
  const mine: Watched[] = page?.mine.map(({ code, days }) => ({ code, days })) ?? [];
  const without = (code: string) => mine.filter((item) => item.code !== code);
  return (
    <>
      <div className="page-head">
        <h1>{t("analyses")}</h1>
        <p className="lead-small">{t("lead")}</p>
      </div>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {page && (
        <>
          <Tabs tabs={page.tabs} current="trends" onFailed={() => setFailed(true)} />
          <section className="analysis-section" aria-labelledby="found-heading">
            <div className="section-head">
              <h2 id="found-heading">{t("striking")}</h2>
              <Html as="p" className="run-meta" html={page.as_of} />
            </div>
            <p className="note">{t("strikingNote", { brand: boot().brand })}</p>
            <div className="trend-size">
              <fieldset className="segmented segmented--inline" disabled={size.isPending}>
                <legend>{t("strikingFrom")}</legend>
                {page.sizes.map((option) => (
                  <label key={option.value}>
                    <input
                      type="radio"
                      name="size"
                      checked={option.value === page.size}
                      onChange={() => size.mutate(option.value)}
                    />
                    <span>{option.label}</span>
                  </label>
                ))}
              </fieldset>
              <details className="numbers">
                <summary>{t("whyHalf")}</summary>
                <p>
                  {t("whyHalfText")}{" "}
                  <a href="https://doi.org/10.1097/01.MLR.0000062554.74615.4C" rel="noopener">
                    Norman 2003
                  </a>{" "}
                  ·{" "}
                  <a href="https://doi.org/10.1007/s00421-012-2354-4" rel="noopener">
                    Plews 2012
                  </a>
                </p>
              </details>
            </div>
            {page.state === "cards" && (
              <div className="trend-grid">
                {page.cards.map((card) => (
                  <TrendCard
                    key={`${card.code}-${card.days}`}
                    code={card.code}
                    name={card.name}
                    days={card.days}
                    text={card.text}
                    page={page}
                    action={card.watched ? "watched" : "watch"}
                    onAction={(days) => store.mutate([...without(card.code), { code: card.code, days }])}
                    failed={false}
                  />
                ))}
              </div>
            )}
            {page.state === "nothing" && <p>{t("noStriking")}</p>}
            {page.state === "first" && <p>{t("trendsFirst", { brand: boot().brand })}</p>}
            {page.state === "empty" && <p>{t("noData")}</p>}
            {page.flat && (
              <details className="numbers">
                <summary>{page.flat.summary}</summary>
                <p>{page.flat.names}</p>
              </details>
            )}
          </section>
          <section className="analysis-section" aria-labelledby="mine-heading">
            <h2 id="mine-heading">{t("mine")}</h2>
            <p className="note">{t("mineNote")}</p>
            {page.mine.length > 0 && (
              <div className="trend-grid">
                {page.mine.map((item) => (
                  <TrendCard
                    key={item.code}
                    code={item.code}
                    name={item.name}
                    days={item.days}
                    text="…"
                    page={page}
                    action="unwatch"
                    onDays={(days) =>
                      store.mutate(mine.map((other) => (other.code === item.code ? { ...other, days } : other)))
                    }
                    onAction={() => store.mutate(without(item.code))}
                    failed={failed}
                  />
                ))}
              </div>
            )}
            {page.can_add && (
              <AddTrend page={page} failed={failed} onAdd={(item) => store.mutate([...without(item.code), item])} />
            )}
          </section>
          <p className="note">{t("trendLine")}</p>
        </>
      )}
    </>
  );
}
