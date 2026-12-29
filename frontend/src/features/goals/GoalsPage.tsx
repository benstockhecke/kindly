// Goals (ADR-0055, under "Plan"): a target for a value. Where it stands, the trend and what the chosen day needs
// come as the server's words: no share of the way, no verdict (ADR-0110). Self-experiments are goals too and are
// listed here, marked; they are kept and evaluated on their own page.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { dropGoal, GOALS_KEY, type GoalsData, goalsQuery, setGoal } from "./api";
import { messages } from "./messages";
import { ConceptOptions, NotSaved, State, TrialWhen } from "./parts";

const t = translator(messages);
const TRIALS = "/goals/experiments/"; // another frame: its tabs come from the server

function NewGoal({ data }: { data: GoalsData }) {
  const client = useQueryClient();
  const id = useId();
  const [concept, setConcept] = useState(data.choices.groups[0]?.items[0]?.code ?? "");
  const [target, setTarget] = useState("");
  const [by, setBy] = useState("");
  const save = useMutation({
    mutationFn: () => setGoal(concept, target, by),
    onSuccess: (outcome) => {
      if (!outcome.saved) return;
      setTarget("");
      setBy("");
      return client.invalidateQueries({ queryKey: GOALS_KEY });
    },
  });
  return (
    <details className="diary-card" open={data.goals.length + data.experiments.length === 0 || undefined}>
      <summary>
        <span className="h2-like">{t("newGoal")}</span>
      </summary>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <div className="entry-grid">
          <p>
            <label htmlFor={`${id}-c`}>{t("value")}</label>
            <select id={`${id}-c`} value={concept} onChange={(event) => setConcept(event.target.value)}>
              <ConceptOptions choices={data.choices} />
            </select>
          </p>
          <p>
            <label htmlFor={`${id}-t`}>{t("target")}</label>
            <input
              type="text"
              inputMode="decimal"
              id={`${id}-t`}
              required
              value={target}
              onChange={(event) => setTarget(event.target.value)}
            />
          </p>
          <p>
            <label htmlFor={`${id}-d`}>{t("by")}</label>
            <input type="date" id={`${id}-d`} value={by} onChange={(event) => setBy(event.target.value)} />
          </p>
        </div>
        <Said outcome={save.data} />
        <NotSaved failed={save.isError} />
        <button type="submit" disabled={save.isPending}>
          {t("setGoal")}
        </button>
      </form>
      <p className="muted small">
        {t("wantToTry")} <a href={`${TRIALS}#new-experiment`}>{t("startTrial")}</a>
      </p>
    </details>
  );
}

export function GoalsPage() {
  const client = useQueryClient();
  const query = useQuery(goalsQuery());
  usePage(t("goals"));
  const drop = useMutation({
    mutationFn: (id: number): Promise<Outcome> => dropGoal(id),
    onSuccess: () => client.invalidateQueries({ queryKey: GOALS_KEY }),
  });
  const data = query.data;
  return (
    <>
      <h1>{t("goals")}</h1>
      <p className="lead-muted">{t("goalsLead", { brand: boot().brand })}</p>
      <State query={query} />
      <NotSaved failed={drop.isError} />
      {data?.goals.map((goal) => (
        <article key={goal.id} className="diary-card">
          <h2 className="h2-like">{goal.name}</h2>
          {goal.values ? (
            <>
              <p>
                {goal.summary} <a href={goal.href}>{t("seeCourse")}</a>
              </p>
              {goal.trend && <p className="small">{goal.trend}</p>}
              {goal.needed && (
                <p className="small">
                  {goal.needed}
                  {goal.warning && <strong> {goal.warning}</strong>}
                </p>
              )}
            </>
          ) : (
            <p className="muted">{goal.summary}</p>
          )}
          <button type="button" className="link-button" disabled={drop.isPending} onClick={() => drop.mutate(goal.id)}>
            {t("removeGoal")}
          </button>
        </article>
      ))}
      {data?.experiments.map((trial) => (
        <article key={trial.uid} className="diary-card">
          <p className="small">
            <span className="badge">{t("trial")}</span>
          </p>
          <h2 className="h2-like">{trial.title}</h2>
          <TrialWhen trial={trial} />
          <p className="small">
            {t("watching")} {trial.watched.join(", ")} · <a href={`${TRIALS}#exp-${trial.uid}`}>{t("resultsSoFar")}</a>
          </p>
        </article>
      ))}
      {data && data.experiments_done.length > 0 && (
        <details className="diary-card">
          <summary>
            <span className="h2-like">{t("finished")}</span>
          </summary>
          <ul className="plain-list">
            {data.experiments_done.map((trial) => (
              <li key={trial.uid}>
                <span className="badge">{t("trial")}</span> <a href={`${TRIALS}#exp-${trial.uid}`}>{trial.title}</a>{" "}
                <span className="muted small">{trial.when}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {data && <NewGoal data={data} />}
    </>
  );
}
