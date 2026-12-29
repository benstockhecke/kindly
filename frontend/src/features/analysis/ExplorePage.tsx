// Exploring freely (ADR-0023): tick values, move sliders, the chart follows at once. Every change asks the server
// what the chosen view shows (nothing is stored); the page collects the choices and lets the site's chart library
// draw. The view can be kept as a tab of the workspace.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { exploreView, keepExploreView } from "../../app/storage";
import { chartLibrary } from "../../ui/charts";
import { Drawn } from "../../ui/Drawn";
import { ANALYSIS_KEY, addPeriod, chartData, deletePeriod, type Explore, exploreQuery, keepExploration } from "./api";
import { type Computed, type Named, type Settings, type Shown, today, toTime } from "./boards";
import { ExploreSettings } from "./ExploreSettings";
import { ExploreWindow } from "./ExploreWindow";
import {
  type Asked,
  clampWindow,
  configuration,
  ready,
  startView,
  switched,
  ticked,
  type View,
  zoomAround,
} from "./explore";
import { Loading, Tabs } from "./Frame";
import { messages } from "./messages";

const t = translator(messages);
const REST = 120; // ms: sliders send many events; ask once they rest
const WHEEL = 1.5;
const VIEWS = [
  ["line", "overTime"],
  ["scatter", "xAgainstY"],
  ["box", "boxplot"],
  ["hist", "distribution"],
  ["calendar", "calendar"],
  ["pattern", "patternsView"],
] as const;

interface Answer {
  config: Settings;
  data: Computed;
}
type Library = NonNullable<ReturnType<typeof chartLibrary>>;

function ValueList({ page, view, onChange }: { page: Explore; view: View; onChange: (change: Partial<View>) => void }) {
  const [term, setTerm] = useState("");
  const most = page.options.limits.values;
  const wanted = term.trim().toLowerCase();
  const shown = page.options.values.filter(
    (value) => !wanted || value.name.toLowerCase().includes(wanted) || value.area.toLowerCase().includes(wanted),
  );
  const areas = [...new Set(shown.map((value) => value.area))];
  const chosenAreas = new Set(
    page.options.values.filter((value) => view.codes.includes(value.code)).map((value) => value.area),
  );
  const tick = (code: string, on: boolean) => onChange(ticked(view, code, on, most));
  return (
    <aside className="explore-values" aria-labelledby="explore-values-heading">
      <h2 id="explore-values-heading" className="explore-heading">
        {t("values")} <span className="explore-count">{t("chosen", { n: view.codes.length, m: most })}</span>
      </h2>
      <label htmlFor="id_value_search" className="visually-hidden">
        {t("searchValues")}
      </label>
      <input
        id="id_value_search"
        type="search"
        placeholder={t("search")}
        autoComplete="off"
        value={term}
        onChange={(event) => setTerm(event.target.value)}
      />
      <div className="explore-list">
        {areas.map((area) => (
          // each area folds; open: unfolded by the person, holding a ticked value, or while searching
          <details
            key={area}
            className="explore-group"
            open={Boolean(wanted) || chosenAreas.has(area) || view.open.includes(area)}
            onToggle={(event) => {
              const open = event.currentTarget.open;
              if (wanted || open === view.open.includes(area) || (open && chosenAreas.has(area))) return;
              onChange({ open: open ? [...view.open, area] : view.open.filter((other) => other !== area) });
            }}
          >
            <summary className="explore-area">{area}</summary>
            {shown
              .filter((value) => value.area === area)
              .map((value) => {
                const slot = view.codes.indexOf(value.code);
                return (
                  <label
                    key={value.code}
                    className={slot >= 0 ? "explore-value explore-value--on" : "explore-value"}
                    title={value.about || undefined}
                  >
                    <input
                      type="checkbox"
                      checked={slot >= 0}
                      disabled={slot < 0 && view.codes.length >= most}
                      onChange={(event) => tick(value.code, event.target.checked)}
                    />
                    <span
                      className={slot >= 0 ? `series-key series-key--${slot + 1}` : "series-key series-key--off"}
                      aria-hidden="true"
                    />
                    <span className="explore-name">{value.name}</span>
                  </label>
                );
              })}
          </details>
        ))}
      </div>
    </aside>
  );
}

/** The title and the line under it of the chart, from what the server computed. */
function heading(main: Shown, data: Computed, filtered: boolean): [string, string] {
  const filter = filtered ? ` · ${main.filter ?? ""}` : "";
  const periods = data.periods.map((period) => period.label).join(" · ");
  const names = (main.values ?? []).map((value) => value.name).join(" · ");
  if (main.type === "pattern") return [main.value?.label ?? "", (data.periods[0]?.label ?? "") + filter];
  if (main.type === "calendar") return [main.value?.label ?? "", periods + filter];
  if (main.type === "scatter")
    return [`${main.y?.name ?? ""} ↔ ${main.x?.name ?? ""}`, `${main.y?.name ?? ""} ${main.when ?? ""}${filter}`];
  return [names, periods + filter];
}

function Exploring({ page, asked }: { page: Explore; asked: Asked }) {
  const client = useQueryClient();
  const first = toTime(page.first_day);
  const last = today();
  const [view, setView] = useState<View>(() => startView(exploreView(), page.options, asked, first, last));
  const [named, setNamed] = useState<Named[]>(page.named);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState("");
  const [name, setName] = useState("");
  const [status, setStatus] = useState("");
  const change = useCallback((next: Partial<View>) => setView((before) => ({ ...before, ...next })), []);
  const enough = ready(view);
  const asking = enough ? JSON.stringify(configuration(view, named)) : "";

  useEffect(() => keepExploreView(JSON.stringify(view)), [view]);
  useEffect(() => {
    if (!asking) {
      setAnswer(null);
      return;
    }
    const abort = new AbortController();
    const timer = setTimeout(() => {
      setBusy(true);
      chartData(JSON.parse(asking), abort.signal)
        .then((found) => {
          setAnswer(found as Answer);
          setFailed("");
        })
        .catch(() => !abort.signal.aborted && setFailed(t("notDone")))
        .finally(() => !abort.signal.aborted && setBusy(false));
    }, REST);
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [asking]);

  // the chart's own zooming changes the window; the handlers read the latest view without drawing the chart again
  const latest = useRef(view);
  latest.current = view;
  const main = answer?.data.charts.c1;
  const table = answer?.data.charts.c2;
  const draw = useCallback(
    (library: Library, holder: HTMLElement) => {
      if (!answer || !main) return;
      const periods = answer.data.periods;
      const zoom = (start: string, end: string) =>
        change({ window: clampWindow(toTime(start), toTime(end), first, last) });
      const wheel = (at: string, out: boolean) =>
        change({ window: zoomAround(latest.current.window, toTime(at), out ? WHEEL : 1 / WHEEL, first, last) });
      if (main.type === "pattern") library.pattern(holder, main, periods, { big: true });
      else if (main.type === "scatter") library.scatter(holder, main, periods, { big: true });
      else if (main.type === "line") {
        library.line(holder, main, periods, { big: true, onZoom: zoom, onWheel: wheel });
        library.describe(holder, main, periods, true);
      } else library.draw(holder, main, periods, { big: true });
    },
    [answer, main, change, first, last],
  );
  const drawTable = useCallback(
    (library: Library, holder: HTMLElement) => {
      if (answer && table) library.table(holder, table, answer.data.periods);
    },
    [answer, table],
  );
  const [title, sub] = main && answer && enough ? heading(main, answer.data, view.filter !== "all") : ["", ""];
  const hint = !enough
    ? view.view === "scatter"
      ? t("pickTwo")
      : t("pick")
    : view.view === "scatter" && view.codes.length > 2
      ? t("pickTwo")
      : "";
  const keepPeriod = async (periodName: string) => {
    try {
      const kept = await addPeriod({ name: periodName, ...view.window });
      setNamed(kept.named);
      setFailed(kept.error);
      return !kept.error;
    } catch {
      setFailed(t("notSaved"));
      return false;
    }
  };
  const save = (event: FormEvent) => {
    event.preventDefault();
    keepExploration(configuration(view, named), name).then(
      (kept) => {
        if (!kept.href) return setStatus(kept.error || t("notSaved"));
        void client.invalidateQueries({ queryKey: ANALYSIS_KEY });
        window.location.assign(kept.href);
      },
      () => setStatus(t("notSaved")),
    );
  };
  return (
    <>
      <Tabs tabs={page.tabs} current="explore" onFailed={() => setFailed(t("notDone"))} />
      <div className="explore">
        <ValueList page={page} view={view} onChange={change} />
        <section className="explore-main" aria-label={t("chart")}>
          <div className="explore-controls">
            <fieldset className="segmented segmented--inline">
              <legend className="visually-hidden">{t("kind")}</legend>
              {VIEWS.map(([key, text]) => (
                <label key={key}>
                  <input
                    type="radio"
                    name="view"
                    checked={view.view === key}
                    onChange={() => change(switched(view, key))}
                  />
                  <span>{t(text)}</span>
                </label>
              ))}
            </fieldset>
            <ExploreWindow
              window={view.window}
              first={first}
              last={last}
              named={named}
              onWindow={(window) => change({ window })}
              onKeep={keepPeriod}
              onDelete={(period) =>
                period.id != null &&
                deletePeriod(period.id).then(
                  (kept) => setNamed(kept.named),
                  () => setFailed(t("notSaved")),
                )
              }
            />
            <ExploreSettings page={page} view={view} named={named} onChange={change} />
          </div>
          <p className="explore-hint">
            <span>{hint}</span> {view.view === "line" && <span className="explore-tip">{t("zoomTip")}</span>}
          </p>
          {failed && (
            <p className="note" role="alert">
              {failed}
            </p>
          )}
          <article className="board-card explore-chart">
            <header className="board-card-head">
              <div className="board-card-titles">
                <h2 className="board-card-title">{title}</h2>
                <p className="board-card-sub">{sub}</p>
              </div>
              <div className="board-card-actions">
                <button
                  type="button"
                  className="icon-button"
                  aria-label={t("csv")}
                  title={t("csv")}
                  onClick={() =>
                    answer && main && chartLibrary()?.csv(answer.config.charts[0], main, answer.data.periods, title)
                  }
                >
                  ⤓
                </button>
              </div>
            </header>
            <Drawn
              className={main?.type === "calendar" ? "board-card-body is-compact" : "board-card-body"}
              draw={draw}
              busy={busy}
            />
          </article>
          {table && enough && (
            <article className="board-card explore-table">
              <Drawn className="board-card-body" draw={drawTable} />
            </article>
          )}
          <form className="explore-save" onSubmit={save}>
            <label htmlFor="id_save_name">{t("keepAsTab")}</label>
            <input
              id="id_save_name"
              type="text"
              maxLength={60}
              placeholder={t("tabName")}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
            <button type="submit" disabled={!enough}>
              {t("saveAsTab")}
            </button>
            <span className="board-status" role="status">
              {status}
            </span>
          </form>
        </section>
      </div>
    </>
  );
}

export function ExplorePage({ asked, onStarted }: { asked: Asked; onStarted: () => void }) {
  const query = useQuery(exploreQuery());
  const page = query.data;
  usePage(`${t("explore")} · ${t("analyses")}`);
  // what a card asked for is taken once; the address then is the plain one again
  const [wanted] = useState(asked);
  // biome-ignore lint/correctness/useExhaustiveDependencies: once, when the page has started with what was asked
  useEffect(() => {
    if (page && (wanted.pattern || wanted.trend)) onStarted();
  }, [page]);
  return (
    <>
      <div className="page-head">
        <h1>{t("analyses")}</h1>
        <p className="lead-small phone-hide">{t("lead")}</p>
      </div>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {page && <Exploring page={page} asked={wanted} />}
    </>
  );
}
