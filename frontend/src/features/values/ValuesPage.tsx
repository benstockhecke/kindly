// "My values": all sources in one place, per day the value of the most reliable source. The values at a glance,
// then by area; the period of the small charts, an area and a search narrow what is shown. A tile leads to the
// value's history (a page of the server).
import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { today as todayText } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { chartPeriod, keepChartPeriod } from "../../app/storage";
import { Example } from "../../ui/Example";
import { type Values, type ValueTile, valuesQuery } from "./api";
import { messages } from "./messages";
import { Tile } from "./Tile";
import "./values.css";

const t = translator(messages);
const PERIODS: [days: number, name: "days30" | "days90" | "year"][] = [
  [30, "days30"],
  [90, "days90"],
  [365, "year"],
];

function Links({ links }: { links: Values["links"] }) {
  return (
    <div className="actions-row">
      <a className="button-secondary button-small" href={links.month}>
        {t("month")}
      </a>
      <a className="button-secondary button-small" href={links.own}>
        {t("enterValue")}
      </a>
      {/* hidden in the simple view by the site's stylesheet */}
      <details className="more-links" data-advanced>
        <summary className="button-secondary button-small">{t("more")}</summary>
        <div className="more-links-body">
          <a href={links.linking}>{t("linking")}</a>
          <a href={links.source_order}>{t("sourceOrder")}</a>
        </div>
      </details>
    </div>
  );
}

function Shown({ values }: { values: Values }) {
  const [period, setPeriod] = useState(() => chartPeriod(90));
  const [area, setArea] = useState("");
  const [search, setSearch] = useState("");
  // the person's day at 00:00 UTC, as the series' days are
  const today = useMemo(() => Date.parse(`${todayText()}T00:00:00Z`), []);
  const wanted = search.trim().toLowerCase();
  const visible = (tile: ValueTile) =>
    (!area || tile.area === area) && (!wanted || tile.name.toLowerCase().includes(wanted));
  const key = values.key.filter(visible);
  const areas = values.areas.map((a) => ({ ...a, tiles: a.tiles.filter(visible) })).filter((a) => a.tiles.length > 0);
  return (
    <>
      <div className="filters">
        {/* biome-ignore lint/a11y/useSemanticElements: a group of toggle buttons, not a form's fieldset */}
        <div className="chips" role="group" aria-label={t("period")}>
          {PERIODS.map(([days, name]) => (
            <button
              key={days}
              type="button"
              className="chip"
              aria-pressed={period === days}
              onClick={() => {
                setPeriod(days);
                keepChartPeriod(days);
              }}
            >
              {t(name)}
            </button>
          ))}
        </div>
        {/* biome-ignore lint/a11y/useSemanticElements: a group of toggle buttons, not a form's fieldset */}
        <div className="chips" role="group" aria-label={t("areas")}>
          <button type="button" className="chip" aria-pressed={area === ""} onClick={() => setArea("")}>
            {t("all")}
          </button>
          {values.chips.map((chip) => (
            <button
              key={chip.key}
              type="button"
              className="chip"
              title={chip.description}
              aria-pressed={area === chip.key}
              onClick={() => setArea(chip.key)}
            >
              {chip.name}
            </button>
          ))}
        </div>
        <p className="filter-hint" data-advanced>
          {t("chartsHint")}
        </p>
        <input
          type="search"
          className="filter-search"
          placeholder={t("find")}
          aria-label={t("find")}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      {key.length > 0 && (
        <section className="key-values" aria-label={t("atAGlance")}>
          {key.map((tile) => (
            <Tile key={tile.code} tile={tile} period={period} today={today} big />
          ))}
        </section>
      )}
      {areas.map((a) => (
        <section key={a.key} className="area">
          <h2>{a.name}</h2>
          <div className="tiles">
            {a.tiles.map((tile) => (
              <Tile key={tile.code} tile={tile} period={period} today={today} />
            ))}
          </div>
        </section>
      ))}
      {key.length === 0 && areas.length === 0 && <p className="empty-filter">{t("noMatch")}</p>}
    </>
  );
}

export function ValuesPage() {
  const query = useQuery(valuesQuery());
  usePage(t("title"));
  const values = query.data;
  const any = values && (values.key.length > 0 || values.areas.length > 0);
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted phone-hide">{t("lead")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!values && query.isPending && <p className="muted">{t("loading")}</p>}
      {values && <Links links={values.links} />}
      {values && any && <Shown values={values} />}
      {values && !any && (
        <div className="empty-state">
          <p>{t("noValues")}</p>
          <Example />
          <p>
            <a className="button" href={values.links.sources}>
              {t("connect")}
            </a>{" "}
            <a className="button button-secondary" href={values.links.entry}>
              {t("enterValue")}
            </a>
          </p>
        </div>
      )}
    </>
  );
}
