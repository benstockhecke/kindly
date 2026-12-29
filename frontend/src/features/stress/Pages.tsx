// Stress and mindfulness (ADR-0066): "My stress" (a check-in, the last four weeks in the server's words: as
// felt, as the watch measures it, where it came from, what helps), the list of short exercises, and one
// exercise with a quiet timer. Stopping is always fine; nothing is counted against the person.
import { type UseQueryResult, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useId, useRef, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Breath } from "../../ui/Breath";
import { Said } from "../../ui/Said";
import { Slider } from "../../ui/Slider";
import {
  checkIn,
  type Exercise,
  exerciseQuery,
  exercisesQuery,
  practised,
  STRESS_KEY,
  type Stress,
  stressQuery,
} from "./api";
import { messages } from "./messages";

const t = translator(messages);
const EXACT = { exact: true }; // a way back is not "the current page"
const LEVELS = Array.from({ length: 11 }, (_, n) => n);

function State({ query }: { query: UseQueryResult<unknown> }) {
  if (query.isError)
    return (
      <p className="callout callout--problem" role="alert">
        {t("failed")}{" "}
        <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
          {t("retry")}
        </button>
      </p>
    );
  return query.isPending && !query.data ? <p className="muted">{t("loading")}</p> : null;
}

function CheckIn({ page }: { page: Stress }) {
  const client = useQueryClient();
  const id = useId();
  const [value, setValue] = useState<number | null>(null);
  const [context, setContext] = useState<string[]>([]);
  const save = useMutation({
    mutationFn: () => checkIn(page.scale.key, value ?? 0, context),
    onSuccess: (outcome) => {
      if (!outcome.saved) return;
      setValue(null);
      setContext([]);
      return client.invalidateQueries({ queryKey: STRESS_KEY });
    },
  });
  return (
    <section className="diary-card" id="checkin">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (value !== null) save.mutate();
        }}
      >
        <div className="scale-row">
          <Slider id={`${id}-stress`} scale={page.scale} value={value} onChange={setValue} />
        </div>
        <details className="more-entry">
          <summary>{t("whereFrom")}</summary>
          <div className="tag-choices">
            {page.sources.map((source) => (
              <label key={source.key} className="tag-choice">
                <input
                  type="checkbox"
                  checked={context.includes(source.key)}
                  onChange={(event) =>
                    setContext((before) =>
                      event.target.checked ? [...before, source.key] : before.filter((key) => key !== source.key),
                    )
                  }
                />{" "}
                {source.label}
              </label>
            ))}
          </div>
        </details>
        <Said outcome={save.data} />
        {save.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <button type="submit" disabled={save.isPending || value === null}>
          {t("save")}
        </button>
      </form>
    </section>
  );
}

export function StressPage() {
  const query = useQuery(stressQuery());
  usePage(t("myStress"));
  const page = query.data;
  return (
    <>
      <h1>{t("myStress")}</h1>
      <State query={query} />
      {page && (
        <>
          <CheckIn page={page} />
          {page.exercises.length > 0 && (
            <section className="diary-card">
              <h2>{t("calmDown")}</h2>
              <p className="preset-line">
                {page.exercises.map((exercise) => (
                  <span key={exercise.key}>
                    <Link className="chip" to="/mind/stress/exercises/$key/" params={{ key: exercise.key }}>
                      {exercise.title} · {t("minutesShort", { n: exercise.minutes })}
                    </Link>{" "}
                  </span>
                ))}
                <Link to="/mind/stress/exercises/">{t("allExercises")}</Link>
              </p>
            </section>
          )}
          <section className="diary-card">
            <h2>{t("fourWeeks")}</h2>
            {page.empty ? (
              <p className="muted">{t("nothingYet")}</p>
            ) : (
              <>
                <ul className="compact-list">
                  {page.felt && <li>{page.felt}</li>}
                  {page.body && <li>{page.body}</li>}
                </ul>
                {page.felt && page.body && (
                  <details className="more-info">
                    <summary>{t("whyDiffer")}</summary>
                    <p className="muted small">{t("differ")}</p>
                  </details>
                )}
                {page.high.length > 0 && (
                  <>
                    <h3>{t("whenHigh")}</h3>
                    <ul className="compact-list">
                      {page.high.map((source) => (
                        <li key={source.label}>
                          {source.label} <span className="muted small">({source.count})</span>
                        </li>
                      ))}
                    </ul>
                    <p className="muted small">{page.high_note}</p>
                  </>
                )}
                {page.helps.length > 0 && (
                  <>
                    <h3>{t("whatHelps")}</h3>
                    <ul className="compact-list">
                      {page.helps.map((help) => (
                        <li key={help.key}>
                          <Link to="/mind/stress/exercises/$key/" params={{ key: help.key }}>
                            {help.title}
                          </Link>
                          : {help.text}
                        </li>
                      ))}
                    </ul>
                    <p className="muted small">{t("ownRatings")}</p>
                  </>
                )}
              </>
            )}
          </section>
          {page.presets.length > 0 && (
            <section className="diary-card">
              <h2>{t("findOut")}</h2>
              <p className="muted small">{t("tryChange", { brand: boot().brand })}</p>
              <p className="preset-line">
                {page.presets.map((preset) => (
                  <span key={preset.key}>
                    <a className="chip" href={preset.href}>
                      {preset.label}
                    </a>{" "}
                  </span>
                ))}
              </p>
            </section>
          )}
        </>
      )}
    </>
  );
}

export function ExercisesPage() {
  const query = useQuery(exercisesQuery());
  usePage(t("exercises"));
  return (
    <>
      <p className="back-link">
        <Link to="/mind/stress/" activeOptions={EXACT}>
          ← {t("myStress")}
        </Link>
      </p>
      <h1>{t("shortExercises")}</h1>
      <p className="lead-muted">{t("exercisesLead", { brand: boot().brand })}</p>
      <State query={query} />
      <div className="calm-list">
        {query.data?.map((exercise) => (
          <Link
            key={exercise.key}
            className="calm-card"
            to="/mind/stress/exercises/$key/"
            params={{ key: exercise.key }}
          >
            <strong>{exercise.title}</strong> <span className="muted small">{exercise.length}</span>
            <br />
            <span className="small">{exercise.summary}</span>
          </Link>
        ))}
      </div>
      <p className="muted small">{t("ifRestless")}</p>
    </>
  );
}

/** A quiet timer: counts down the chosen minutes, no sound, no pressure. */
function Timer({
  minutes,
  choices,
  onMinutes,
}: {
  minutes: number;
  choices: number[];
  onMinutes: (minutes: number) => void;
}) {
  const id = useId();
  const [left, setLeft] = useState<number | null>(null); // seconds; null: not started
  const [running, setRunning] = useState(false);
  const timer = useRef<number | null>(null);
  const stop = () => {
    if (timer.current !== null) window.clearInterval(timer.current);
    timer.current = null;
    setRunning(false);
  };
  // the clock stops when the page is left
  useEffect(
    () => () => {
      if (timer.current !== null) window.clearInterval(timer.current);
    },
    [],
  );
  const start = () => {
    setLeft(minutes * 60);
    setRunning(true);
    timer.current = window.setInterval(() => {
      setLeft((before) => {
        const next = (before ?? 1) - 1;
        if (next <= 0) stop();
        return Math.max(0, next);
      });
    }, 1000);
  };
  return (
    <div className="calm-timer">
      <label htmlFor={id}>{t("minutes")}</label>{" "}
      <select id={id} value={minutes} onChange={(event) => onMinutes(Number(event.target.value))}>
        {choices.map((choice) => (
          <option key={choice} value={choice}>
            {choice}
          </option>
        ))}
      </select>{" "}
      <button
        type="button"
        className="button-secondary"
        aria-label={running ? t("stopTimer") : undefined}
        onClick={running ? stop : start}
      >
        {running ? "■" : t("start")}
      </button>{" "}
      <output className="calm-clock" aria-live="off">
        {left !== null && `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`}
      </output>
      {left === 0 && (
        <p className="muted small" role="status">
          {t("timeUp")}
        </p>
      )}
    </div>
  );
}

function Tension({
  legend,
  name,
  value,
  onChange,
}: {
  legend: string;
  name: string;
  value: number | null;
  onChange: (value: number) => void;
}) {
  return (
    <fieldset className="segmented segmented--wrap">
      <legend>{legend}</legend>
      {LEVELS.map((n) => (
        <label key={n}>
          <input type="radio" name={name} checked={value === n} onChange={() => onChange(n)} />
          <span>{n}</span>
        </label>
      ))}
    </fieldset>
  );
}

function Practice({ exercise }: { exercise: Exercise }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const id = useId();
  const [before, setBefore] = useState<number | null>(null);
  const [after, setAfter] = useState<number | null>(null);
  const [minutes, setMinutes] = useState(exercise.minutes);
  const save = useMutation({
    mutationFn: () => practised(exercise.key, minutes, before, after),
    onSuccess: async (outcome) => {
      if (!outcome.saved) return;
      await client.invalidateQueries({ queryKey: STRESS_KEY });
      await navigate({ to: "/mind/stress/" });
    },
  });
  return (
    <form
      className="calm-form"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <Tension legend={t("howTense")} name={`${id}-before`} value={before} onChange={setBefore} />
      <p className="muted small calm-anchors">
        <span>{t("calm")}</span>
        <span>{t("veryTense")}</span>
      </p>
      <ol className="calm-steps">
        {exercise.steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      {exercise.breath && <Breath />}
      <Timer minutes={minutes} choices={exercise.choices} onMinutes={setMinutes} />
      <Tension legend={t("andNow")} name={`${id}-after`} value={after} onChange={setAfter} />
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      <p className="calm-actions">
        <button type="submit" disabled={save.isPending}>
          {t("done")}
        </button>{" "}
        <Link to="/mind/stress/" activeOptions={EXACT}>
          {t("stopWithout")}
        </Link>
      </p>
    </form>
  );
}

export function ExercisePage({ name }: { name: string }) {
  const query = useQuery(exerciseQuery(name));
  const exercise = query.data;
  usePage(exercise?.title ?? t("exercises"));
  return (
    <>
      <p className="back-link">
        <Link to="/mind/stress/exercises/" activeOptions={EXACT}>
          ← {t("exercises")}
        </Link>
      </p>
      <State query={query} />
      {exercise && (
        <>
          <h1>{exercise.title}</h1>
          <p className="lead-muted">{exercise.summary}</p>
          <Practice key={exercise.key} exercise={exercise} />
          <p className="muted small">
            {exercise.origin} {t("stoppingFine")}
          </p>
        </>
      )}
    </>
  );
}
