// Trainings: the training load (fitness, fatigue, form after Banister, with the server's sentence about it), then
// every training with its values per source. Trainings several sources recorded at the same time are shown as
// one; "Correct" joins two pieces or takes a recording out (ADR-0016).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { amount, dayAndClock, fixed } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type FixActions, FixBox, type FixTexts, fixable } from "../../ui/FixBox";
import {
  joinTrainings,
  separateRecording,
  TRAININGS_KEY,
  type TrainingLoad,
  type TrainingRow,
  trainingsQuery,
} from "./api";
import { messages } from "./messages";

const t = translator(messages);

const fixTexts = (): FixTexts => ({
  correct: t("correct"),
  twoPieces: t("twoPieces"),
  joinBefore: (values) => t("joinBefore", values),
  notThisOne: t("notThisTraining"),
  takeOut: (values) => t("takeOut", values),
});

function Load({ load }: { load: TrainingLoad }) {
  const facts: [string, number][] = [
    [t("fitness42"), load.fitness],
    [t("fatigue7"), load.fatigue],
    [t("form"), load.form],
  ];
  return (
    <section className="diary-card training-load">
      <h2>{t("load")}</h2>
      <dl className="week-facts">
        {facts.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{fixed(value, 1)}</dd>
          </div>
        ))}
      </dl>
      <p className="small">{load.words}</p>
      {load.chart && (
        <>
          <svg
            className="load-chart"
            viewBox={`0 0 ${load.chart.width} ${load.chart.height}`}
            preserveAspectRatio="none"
            role="img"
            aria-label={t("loadChart")}
          >
            <polyline className="load-ctl" points={load.chart.ctl} />
            <polyline className="load-atl" points={load.chart.atl} />
          </svg>
          <p className="muted small">
            <span className="legend-line load-legend-ctl" /> {t("fitness")}{" "}
            <span className="legend-line load-legend-atl" /> {t("fatigue")} · {t("days90")}
          </p>
        </>
      )}
      {/* hidden in the simple view by the site's stylesheet */}
      <p className="muted small" data-advanced>
        {t(load.by_minutes ? "byMinutes" : "byGarmin")} {t("banister")}
      </p>
    </section>
  );
}

function Training({ row, actions }: { row: TrainingRow; actions: FixActions }) {
  return (
    <section className="source">
      <h2>
        {row.start ? dayAndClock(row.start) : "–"}
        {row.linked && <span className="badge"> {t("severalSources")}</span>}
      </h2>
      {row.parts.map((part) => (
        <div key={`${part.source}-${part.activity}`}>
          <p>
            <strong>{part.source}</strong>
            {part.activity && ` · ${part.activity}`}
          </p>
          <ul>
            {part.values.length > 0 ? (
              part.values.map((value) => (
                <li key={value.name}>
                  {value.name}: {amount(value.value, value)}
                </li>
              ))
            ) : (
              <li>–</li>
            )}
          </ul>
        </div>
      ))}
      {fixable(row) && <FixBox row={row} actions={actions} texts={fixTexts()} />}
    </section>
  );
}

export function TrainingsPage() {
  const client = useQueryClient();
  const [notice, setNotice] = useState("");
  const query = useQuery(trainingsQuery());
  usePage(t("title"));
  const change = useMutation({
    mutationFn: (run: () => Promise<unknown>) => run(),
    onMutate: () => setNotice(""),
    onSettled: () => client.invalidateQueries({ queryKey: TRAININGS_KEY }),
  });
  const actions: FixActions = {
    busy: change.isPending,
    join: (groups) => change.mutate(() => joinTrainings(groups), { onSuccess: () => setNotice(t("joined")) }),
    separate: (record, members) =>
      change.mutate(() => separateRecording(record, members), { onSuccess: () => setNotice(t("separated")) }),
  };
  const list = query.data;
  return (
    <>
      <h1>{t("title")}</h1>
      <p>{t("intro")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!list && query.isPending && <p className="muted">{t("loading")}</p>}
      {list?.load && <Load load={list.load} />}
      {list && (
        <p className="linking-note">
          {t("linkingNote", list.method)} <a href="/values/links/settings/">{t("changeMethod")}</a>
        </p>
      )}
      <ul className="messages" aria-live="polite">
        {notice && <li className="message message-success">{notice}</li>}
        {change.isError && (
          <li className="message message-error" role="alert">
            {t("changeFailed")}
          </li>
        )}
      </ul>
      {list?.trainings.map((row) => (
        <Training key={row.records.join("-")} row={row} actions={actions} />
      ))}
      {list && list.trainings.length === 0 && <p>{t("none")}</p>}
    </>
  );
}
