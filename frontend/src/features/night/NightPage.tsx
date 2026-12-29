// One night with the CPAP device and the watch (ADR-0161): figures, the rows on one time axis, a table. Paging to
// the night before or after changes only the content: the neighbours are fetched ahead, the old night stays on
// screen until the new one is there, and the arrow keys with Alt page too.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect } from "react";
import { hours, longDay, number, shiftDay, shortDay, today } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Night, nightQuery } from "./api";
import { messages } from "./messages";
import { NightChart } from "./NightChart";
import { NightTable } from "./NightTable";
import "./night.css";

// a way back is not "the current page" for assistive technology just because its address begins the same
const EXACT = { exact: true };

const t = translator(messages);
export const NIGHT_PATH = "/values/nights/$day/";

function Figures({ night }: { night: Night }) {
  const f = night.figures;
  if (!f) return null;
  const tiles = [
    f.mask_minutes !== null && { label: t("figureMask"), value: hours(f.mask_minutes), note: t("figureMaskNote") },
    f.sleep_minutes !== null && { label: t("figureSleep"), value: hours(f.sleep_minutes), note: t("figureSleepNote") },
    f.events !== null && { label: t("figureEvents"), value: String(f.events), note: t("figureEventsNote") },
    f.large_leak_minutes !== null && {
      label: t("figureLeak"),
      value: String(f.large_leak_minutes),
      note: t("figureLeakNote"),
    },
    f.lowest_spo2 !== null && {
      label: t("figureSpo2"),
      value: `${number(f.lowest_spo2)} %`,
      note: t("figureSpo2Note"),
    },
  ].filter((tile) => tile !== false);
  return (
    <ul className="night-figures">
      {tiles.map((tile) => (
        <li key={tile.label}>
          <span className="night-figure-label">{tile.label}</span>
          <span className="night-figure-value">{tile.value}</span>
          <span className="night-figure-note">{tile.note}</span>
        </li>
      ))}
    </ul>
  );
}

export function NightPage({ day }: { day: string }) {
  const client = useQueryClient();
  const before = shiftDay(day, -1);
  const after = shiftDay(day, 1);
  const hasAfter = after <= today();
  const query = useQuery({ ...nightQuery(day), placeholderData: (previous) => previous });
  const title = t("title", { day: longDay(day) });
  usePage(title);

  useEffect(() => {
    void client.prefetchQuery(nightQuery(before));
    if (hasAfter) void client.prefetchQuery(nightQuery(after));
  }, [client, before, after, hasAfter]);

  const night = query.data;
  return (
    <>
      <p className="back-link">
        <Link to="/values/nights/" activeOptions={EXACT}>
          ← {t("back")}
        </Link>
      </p>
      <div className="night-head">
        <h1>{title}</h1>
        <nav className="night-step" aria-label={t("otherNights")}>
          <Link className="button-secondary button-small" to={NIGHT_PATH} params={{ day: before }} rel="prev">
            ← {shortDay(before)}
          </Link>
          {hasAfter && (
            <Link className="button-secondary button-small" to={NIGHT_PATH} params={{ day: after }} rel="next">
              {shortDay(after)} →
            </Link>
          )}
        </nav>
      </div>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!night && query.isPending && <p className="muted">{t("loading")}</p>}
      {night && (
        <div className={night.day === day ? undefined : "night-stale"} aria-busy={night.day !== day}>
          {night.empty ? (
            <p>{t("empty")}</p>
          ) : (
            <>
              <Figures night={night} />
              <NightChart night={night} />
              {night.phases && <p className="small">{t("phases", night.phases)}</p>}
              <NightTable night={night} />
            </>
          )}
        </div>
      )}
    </>
  );
}
