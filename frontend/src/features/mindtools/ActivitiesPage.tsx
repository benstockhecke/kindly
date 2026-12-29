// Activities (ADR-0042, "drive and mood"): plan small, doable things, and afterwards note how much pleasure and
// sense of achievement they brought. Not doing something is okay too; nothing is counted or judged.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import {
  ACTIVITIES_KEY,
  type ActivitiesData,
  type Activity,
  activitiesQuery,
  actOnActivity,
  planActivity,
} from "./api";
import { messages } from "./messages";
import { NotSaved, State } from "./State";

const t = translator(messages);
const LEVELS = Array.from({ length: 11 }, (_, n) => n);
type Run = (job: () => Promise<Outcome>) => void;

function Due({ activity, busy, run }: { activity: Activity; busy: boolean; run: Run }) {
  const [pleasure, setPleasure] = useState(5);
  const [mastery, setMastery] = useState(5);
  const level = (label: string, value: number, set: (value: number) => void) => (
    <label>
      {label}{" "}
      <select value={value} onChange={(event) => set(Number(event.target.value))}>
        {LEVELS.map((n) => (
          <option key={n} value={n}>
            {n}
          </option>
        ))}
      </select>
    </label>
  );
  return (
    <div className="activity">
      <p>
        <strong>{activity.title}</strong> <span className="muted">{activity.when}</span>
      </p>
      <form className="activity-done" onSubmit={(event) => event.preventDefault()}>
        {level(t("pleasure"), pleasure, setPleasure)} {level(t("mastery"), mastery, setMastery)}{" "}
        <button
          type="button"
          disabled={busy}
          onClick={() => run(() => actOnActivity(activity.key, "done", pleasure, mastery))}
        >
          {t("done")}
        </button>{" "}
        <button
          type="button"
          className="button-secondary"
          disabled={busy}
          onClick={() => run(() => actOnActivity(activity.key, "skipped", null, null))}
        >
          {t("didNotHappen")}
        </button>{" "}
        <button
          type="button"
          className="link-button"
          disabled={busy}
          onClick={() => run(() => actOnActivity(activity.key, "remove", null, null))}
        >
          {t("remove")}
        </button>
      </form>
    </div>
  );
}

function PlanForm({ page, busy, run }: { page: ActivitiesData; busy: boolean; run: Run }) {
  const [title, setTitle] = useState("");
  const [day, setDay] = useState(page.today);
  const [area, setArea] = useState("");
  return (
    <section className="diary-card">
      <h2>{t("planSomething")}</h2>
      <form
        className="plan-form"
        onSubmit={(event) => {
          event.preventDefault();
          run(async () => {
            const outcome = await planActivity(title, day, area);
            if (outcome.saved) setTitle(""); // refused: the title stays (request, 2026-12-13
            return outcome;
          });
        }}
      >
        <input
          type="text"
          maxLength={200}
          required
          placeholder={t("activityExample")}
          aria-label={t("activity")}
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />{" "}
        <input type="date" aria-label={t("day")} value={day} onChange={(event) => setDay(event.target.value)} />{" "}
        <select aria-label={t("lifeArea")} value={area} onChange={(event) => setArea(event.target.value)}>
          <option value="">{t("lifeAreaOptional")}</option>
          {page.areas.map((choice) => (
            <option key={choice.key} value={choice.key}>
              {choice.label}
            </option>
          ))}
        </select>{" "}
        <button type="submit" disabled={busy}>
          {t("plan")}
        </button>
      </form>
    </section>
  );
}

export function ActivitiesPage() {
  const client = useQueryClient();
  const query = useQuery(activitiesQuery());
  usePage(t("activities"));
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: () => client.invalidateQueries({ queryKey: ACTIVITIES_KEY }),
  });
  const run: Run = (job) => save.mutate(job);
  const page = query.data;
  return (
    <>
      <h1>{t("activities")}</h1>
      <p className="lead-muted">{t("activitiesLead")}</p>
      <State query={query} />
      <Said outcome={save.data} />
      <NotSaved failed={save.isError} />
      {page && (
        <>
          <PlanForm page={page} busy={save.isPending} run={run} />
          <section>
            <h2>{t("due")}</h2>
            {page.open.map((activity) => (
              <Due key={activity.key} activity={activity} busy={save.isPending} run={run} />
            ))}
            {page.open.length === 0 && <p className="muted">{t("nothingDue")}</p>}
          </section>
          {page.coming.length > 0 && (
            <section>
              <h2>{t("comingUp")}</h2>
              <ul>
                {page.coming.map((activity) => (
                  <li key={activity.key}>
                    {activity.title} <span className="muted">{activity.when}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {page.finished.length > 0 && (
            <section>
              <h2>{t("lastDays")}</h2>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("day")}</th>
                    <th scope="col">{t("activity")}</th>
                    <th scope="col">{t("pleasure")}</th>
                    <th scope="col">{t("mastery")}</th>
                  </tr>
                </thead>
                <tbody>
                  {page.finished.map((activity) => (
                    <tr key={activity.key}>
                      <td>{activity.day}</td>
                      <td>
                        {activity.title}
                        {activity.skipped && <span className="muted"> ({t("notHappened")})</span>}
                      </td>
                      <td>{activity.pleasure ?? "–"}</td>
                      <td>{activity.mastery ?? "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </>
      )}
    </>
  );
}
