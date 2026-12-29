// "My plan" (ADR-0051): small, regular things, the person's own or suggested by a professional; the person
// decides what they take. Suggestions to decide, what is current with what can be done, adding, what ended.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { ActiveTask } from "./ActiveTask";
import { type Add, AddForms } from "./AddForms";
import { type Act, actOnTask, addTask, PLAN_KEY, planQuery } from "./api";
import { messages } from "./messages";
import { TaskRow } from "./TaskRow";

const t = translator(messages);

export function PlanPage() {
  const client = useQueryClient();
  const query = useQuery(planQuery());
  usePage(t("title"));
  const [forms, setForms] = useState(0); // the forms start anew after a task was added
  const run = useMutation({
    mutationFn: (job: { added: boolean; send: () => Promise<Outcome> }) => job.send(),
    onSuccess: (outcome, job) => {
      if (job.added && outcome.saved) setForms((n) => n + 1);
      return client.invalidateQueries({ queryKey: PLAN_KEY });
    },
  });
  const act: Act = (uid, action, body) => run.mutate({ added: false, send: () => actOnTask(uid, action, body) });
  const add: Add = (body) => run.mutate({ added: true, send: () => addTask(body) });
  const plan = query.data;
  const busy = run.isPending;
  return (
    <>
      <p className="back-link">
        <a href="/calendar/">← {t("calendar")}</a>
      </p>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead", { brand: boot().brand })}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!plan && query.isPending && <p className="muted">{t("loading")}</p>}
      <Said outcome={run.data} />
      {run.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {plan && (
        <>
          {plan.suggested.length > 0 && (
            <section>
              <h2>{t("suggestions")}</h2>
              <ul className="plan-suggest-list">
                {plan.suggested.map((task) => (
                  <li key={task.uid}>
                    <TaskRow task={task} />
                    <form onSubmit={(event) => event.preventDefault()}>
                      <button
                        type="button"
                        className="button-small"
                        disabled={busy}
                        onClick={() => act(task.uid, "accept")}
                      >
                        {t("accept")}
                      </button>
                      <button
                        type="button"
                        className="link-button"
                        disabled={busy}
                        onClick={() => act(task.uid, "decline")}
                      >
                        {t("decline")}
                      </button>
                    </form>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section>
            <h2>{t("current")}</h2>
            {plan.active.length > 0 ? (
              <ul className="plan-suggest-list">
                {plan.active.map((task) => (
                  <ActiveTask
                    key={`${task.uid}-${task.ask}-${task.links.length}`}
                    task={task}
                    plan={plan}
                    act={act}
                    busy={busy}
                  />
                ))}
              </ul>
            ) : (
              <p className="muted">{t("nothing")}</p>
            )}
          </section>
          <h2>{t("addToPlan")}</h2>
          <AddForms key={forms} plan={plan} add={add} busy={busy} />
          {plan.ended.length > 0 && (
            <details data-advanced>
              <summary>{t("ended")}</summary>
              <ul className="plan-suggest-list">
                {plan.ended.map((task) => (
                  <li key={task.uid}>
                    <TaskRow task={task} />
                    <form onSubmit={(event) => event.preventDefault()}>
                      <button
                        type="button"
                        className="link-button"
                        disabled={busy}
                        onClick={() => act(task.uid, "delete")}
                      >
                        {t("delete")}
                      </button>
                    </form>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </>
      )}
    </>
  );
}
