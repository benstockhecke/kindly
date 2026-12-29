// Self-experiments (ADR-0055, under "Insights"): a change tried for some days, and whether the person's values
// differ from the days before. What the comparison says are the server's words; the page adds what it cannot
// rule out.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { dropTrial, GOALS_KEY, trialsQuery } from "./api";
import { messages } from "./messages";
import { NewTrial } from "./NewTrial";
import { NotSaved, State, TrialWhen } from "./parts";

const t = translator(messages);

export function TrialsPage({ preset }: { preset: string }) {
  const client = useQueryClient();
  const query = useQuery(trialsQuery(preset));
  usePage(t("trials"));
  const drop = useMutation({
    mutationFn: (uid: string): Promise<Outcome> => dropTrial(uid),
    onSuccess: () => client.invalidateQueries({ queryKey: GOALS_KEY }),
  });
  const data = query.data;
  const [started, setStarted] = useState<Outcome>();
  // a link from elsewhere names one experiment or the form ("#exp-…", "#new-experiment"): go there once it is shown
  const arrived = useRef(false);
  useEffect(() => {
    if (!data || arrived.current) return;
    arrived.current = true;
    const target = window.location.hash ? document.getElementById(window.location.hash.slice(1)) : null;
    target?.scrollIntoView?.();
  }, [data]);
  return (
    <>
      <h1 id="experiments">{t("trials")}</h1>
      <p className="lead-muted">{t("trialsLead")}</p>
      <State query={query} />
      <Said outcome={started} />
      <Said outcome={drop.data} />
      <NotSaved failed={drop.isError} />
      {data?.experiments.map((trial) => (
        <article key={trial.uid} className="diary-card" id={`exp-${trial.uid}`}>
          <h2 className="h2-like">{trial.title}</h2>
          <TrialWhen trial={trial} />
          {!trial.upcoming && (
            <>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("value")}</th>
                    <th scope="col" className="num">
                      {t("before")}
                    </th>
                    <th scope="col" className="num">
                      {t("during")}
                    </th>
                    <th scope="col">{t("result")}</th>
                  </tr>
                </thead>
                <tbody>
                  {trial.results.map((row) => (
                    <tr key={row.name}>
                      <td>{row.name}</td>
                      {row.measured ? (
                        <>
                          <td className="num">
                            {row.before} <span className="muted small">({row.n_before})</span>
                          </td>
                          <td className="num">
                            {row.during} <span className="muted small">({row.n_during})</span>
                          </td>
                          <td>{row.clear ? <strong>{row.verdict}</strong> : row.verdict}</td>
                        </>
                      ) : (
                        <td colSpan={3} className="muted">
                          {row.verdict}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="muted small" data-advanced>
                {t("method")}
              </p>
            </>
          )}
          <button
            type="button"
            className="link-button"
            disabled={drop.isPending}
            onClick={() => drop.mutate(trial.uid)}
          >
            {t("delete")}
          </button>
        </article>
      ))}
      {/* the form starts anew with every preset */}
      {data && (
        <NewTrial key={`${data.preset?.key ?? ""}-${data.experiments.length}`} data={data} onSaved={setStarted} />
      )}
    </>
  );
}
