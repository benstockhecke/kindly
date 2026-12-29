// A tab of the analysis workspace (ADR-0021): periods and chart cards. Every change is sent to the server, which
// checks it, stores it and answers with what the charts show; all computing (averages, deviations, filters, trend
// lines, tables) happens there. With more than one period each period has its colour in every chart, otherwise
// each value; never by rank.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useCallback, useEffect, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { chartLibrary } from "../../ui/charts";
import { Drawn } from "../../ui/Drawn";
import { ANALYSIS_KEY, type Board, boardCharts, boardQuery, deleteBoard, renameBoard, saveBoard } from "./api";
import { autoTitle, type ChartSettings, type Computed, type Period, type Settings, type Shown } from "./boards";
import { ChartEditor } from "./ChartEditor";
import { ANALYSES, Loading, Tabs } from "./Frame";
import { messages } from "./messages";
import { PeriodEditor } from "./PeriodEditor";

const t = translator(messages);
const NEW = -1;
const CLOSED = -2;

function Card(props: {
  chart: ChartSettings;
  shown: Shown | undefined;
  data: Computed | null;
  board: Board;
  first: boolean;
  last: boolean;
  onEdit: () => void;
  onMove: (step: number) => void;
}) {
  const { chart, shown, data } = props;
  const title = chart.title || autoTitle(chart, props.board.options);
  const sub = [
    shown && chart.type === "scatter" ? `${shown.y?.name ?? ""} ${shown.when ?? ""}` : "",
    shown && chart.filter !== "all" ? (shown.filter ?? "") : "",
  ].filter(Boolean);
  const draw = useCallback(
    (library: Parameters<Parameters<typeof Drawn>[0]["draw"]>[0], holder: HTMLElement) => {
      if (shown && data) library.draw(holder, shown, data.periods);
    },
    [shown, data],
  );
  const button = (text: string, label: string, onClick: () => void) => (
    <button type="button" className="icon-button" aria-label={`${label}: ${title}`} title={label} onClick={onClick}>
      {text}
    </button>
  );
  return (
    <article className={`board-card board-card--w${chart.width ?? 1}`}>
      <header className="board-card-head">
        <div className="board-card-titles">
          <h2 className="board-card-title">{title}</h2>
          {sub.length > 0 && <p className="board-card-sub">{sub.join(" · ")}</p>}
        </div>
        <div className="board-card-actions">
          {button("✎", t("editChart"), props.onEdit)}
          {!props.first && button("←", t("toFront"), () => props.onMove(-1))}
          {!props.last && button("→", t("toBack"), () => props.onMove(1))}
          {shown && data && <CsvButton chart={chart} shown={shown} data={data} title={title} />}
        </div>
      </header>
      {shown ? (
        <Drawn className="board-card-body" draw={draw} />
      ) : (
        <div className="board-card-body">
          <p className="note">…</p>
        </div>
      )}
    </article>
  );
}

function CsvButton({
  chart,
  shown,
  data,
  title,
}: {
  chart: ChartSettings;
  shown: Shown;
  data: Computed;
  title: string;
}) {
  const download = () => chartLibrary()?.csv(chart, shown, data.periods, title);
  return (
    <button
      type="button"
      className="icon-button"
      aria-label={`${t("csv")}: ${title}`}
      title={t("csv")}
      onClick={download}
    >
      ⤓
    </button>
  );
}

function TabMenu({ board, onRenamed, onFailed }: { board: Board; onRenamed: () => void; onFailed: () => void }) {
  const [name, setName] = useState(board.name);
  const rename = (event: FormEvent) => {
    event.preventDefault();
    renameBoard(board.id, name).then(onRenamed, onFailed);
  };
  const remove = () => deleteBoard(board.id).then(() => window.location.assign(ANALYSES), onFailed);
  return (
    <details className="menu">
      <summary className="button-secondary" aria-label={t("tabSettings")}>
        ⋯
      </summary>
      <div className="menu-body">
        <form className="menu-form" onSubmit={rename}>
          <label htmlFor="id_tab_name">{t("tabName")}</label>
          <input
            id="id_tab_name"
            type="text"
            maxLength={60}
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <button type="submit">{t("rename")}</button>
        </form>
        <div className="menu-form">
          <button type="button" className="link-button danger" onClick={() => void remove()}>
            {t("deleteTab")}
          </button>
        </div>
      </div>
    </details>
  );
}

function Workspace({ board }: { board: Board }) {
  const client = useQueryClient();
  const [config, setConfig] = useState<Settings>(board.config as Settings);
  const [data, setData] = useState<Computed | null>(null);
  const [status, setStatus] = useState("");
  const [editing, setEditing] = useState(CLOSED); // the chart in the editor
  const [period, setPeriod] = useState(CLOSED); // the period in the editor
  const [failed, setFailed] = useState(false);
  const failedSaving = useCallback(() => setStatus(t("notSaved")), []);

  useEffect(() => {
    let current = true;
    boardCharts(board.id).then((answer) => current && setData(answer as Computed), failedSaving);
    return () => {
      current = false;
    };
  }, [board.id, failedSaving]);

  const save = (next: Settings) => {
    setConfig(next);
    setEditing(CLOSED);
    setPeriod(CLOSED);
    setStatus(t("saving"));
    saveBoard(board.id, next).then((answer) => {
      setConfig(answer.config as Settings);
      setData(answer.data as Computed);
      setStatus("");
    }, failedSaving);
  };
  const charts = config.charts;
  const withChart = (chart: ChartSettings) =>
    editing >= 0 ? charts.map((other, n) => (n === editing ? chart : other)) : [...charts, chart];
  const move = (from: number, step: number) => {
    const to = from + step;
    const moved = charts[from];
    if (!moved || to < 0 || to >= charts.length) return;
    const rest = charts.filter((_chart, n) => n !== from);
    save({ ...config, charts: [...rest.slice(0, to), moved, ...rest.slice(to)] });
  };
  const label = (n: number) => {
    const shown = data?.periods[n]?.label;
    const stored = config.periods[n];
    return (
      shown ??
      (stored?.preset ? board.options.presets[stored.preset] : stored?.name || `${stored?.start} – ${stored?.end}`)
    );
  };
  const canAdd = charts.length < board.options.limits.charts;
  return (
    <>
      <Tabs tabs={board.tabs} current={String(board.id)} onFailed={() => setFailed(true)} />
      {failed && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      <div className="board-toolbar">
        {/* biome-ignore lint/a11y/useSemanticElements: a row of chips, not a form group with a legend */}
        <div className="board-periods" role="group" aria-label={t("periods")}>
          {config.periods.map((_period, n) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: periods have no id; their place is their colour
            <button key={n} type="button" className="period-chip" title={t("period")} onClick={() => setPeriod(n)}>
              <span className={`series-key series-key--${n + 1}`} aria-hidden="true" />
              {label(n)}
            </button>
          ))}
          {config.periods.length < board.options.limits.periods && (
            <button type="button" className="period-chip period-chip--add" onClick={() => setPeriod(NEW)}>
              + {t("period")}
            </button>
          )}
        </div>
        <div className="board-actions">
          {canAdd && (
            <button type="button" className="button-secondary" onClick={() => setEditing(NEW)}>
              + {t("chart")}
            </button>
          )}
          <TabMenu
            board={board}
            onRenamed={() => void client.invalidateQueries({ queryKey: ANALYSIS_KEY })}
            onFailed={() => setFailed(true)}
          />
        </div>
      </div>
      <p className="explore-hint">{t("hoverHint")}</p>
      <p className="board-status" role="status">
        {status}
      </p>
      <div className="board-grid" aria-live="polite">
        {charts.map((chart, n) => (
          <Card
            key={chart.id}
            chart={chart}
            shown={data?.charts[chart.id]}
            data={data}
            board={board}
            first={n === 0}
            last={n === charts.length - 1}
            onEdit={() => setEditing(n)}
            onMove={(step) => move(n, step)}
          />
        ))}
      </div>
      {charts.length === 0 && (
        <div className="board-empty">
          <p>{t("noCharts")}</p>
          <button type="button" onClick={() => setEditing(NEW)}>
            + {t("addAChart")}
          </button>
        </div>
      )}
      {editing !== CLOSED && (
        <ChartEditor
          chart={charts[editing] ?? null}
          charts={charts}
          choices={board.options}
          onSave={(chart) => save({ ...config, charts: withChart(chart) })}
          onDelete={() => save({ ...config, charts: charts.filter((_chart, n) => n !== editing) })}
          onClose={() => setEditing(CLOSED)}
        />
      )}
      {period !== CLOSED && (
        <PeriodEditor
          period={config.periods[period] ?? null}
          shown={period >= 0 ? data?.periods[period] : undefined}
          choices={board.options}
          named={board.named}
          removable={period >= 0 && config.periods.length > 1}
          onSave={(next: Period) =>
            save({
              ...config,
              periods:
                period >= 0
                  ? config.periods.map((other, n) => (n === period ? next : other))
                  : [...config.periods, next],
            })
          }
          onDelete={() => save({ ...config, periods: config.periods.filter((_period, n) => n !== period) })}
          onClose={() => setPeriod(CLOSED)}
        />
      )}
    </>
  );
}

export function BoardPage({ pk }: { pk: number }) {
  const query = useQuery(boardQuery(pk));
  const board = query.data;
  usePage(board ? `${board.name} · ${t("analyses")}` : t("analyses"));
  return (
    <>
      <div className="page-head">
        <h1>{t("analyses")}</h1>
        <p className="lead-small">{t("lead")}</p>
      </div>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {board && <Workspace key={board.id} board={board} />}
    </>
  );
}
