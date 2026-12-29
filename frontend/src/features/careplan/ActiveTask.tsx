// What the person can do with a current task: tick it off today (or go where the value is entered or the
// questionnaire filled in), send a training plan to Hevy, keep last week's amount, start or stop the adapting
// (ADR-0136), link it with a task or habit app (ADR-0139), say how a session was (Z5), end it.
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { Act, CarePlan, PlanTask } from "./api";
import { messages } from "./messages";
import { TaskRow } from "./TaskRow";

const t = translator(messages);
const EFFORTS = Array.from({ length: 11 }, (_, n) => String(n));

function LinkElsewhere({ task, act, busy }: { task: PlanTask; act: Act; busy: boolean }) {
  const [source, setSource] = useState(task.link_to[0]?.source ?? "");
  const [title, setTitle] = useState(task.title);
  return (
    <details className="small">
      <summary>{t("otherApp")}</summary>
      <form
        className="plan-link"
        onSubmit={(event) => {
          event.preventDefault();
          act(task.uid, "link", { source, title });
        }}
      >
        <p>
          <label>
            {t("app")}{" "}
            <select value={source} onChange={(event) => setSource(event.target.value)}>
              {task.link_to.map((target) => (
                <option key={target.source} value={target.source}>
                  {target.label}
                </option>
              ))}
            </select>
          </label>
        </p>
        <p>
          <label>
            {t("titleThere")}
            <input
              type="text"
              maxLength={120}
              required
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </label>
        </p>
        <p className="muted small">{t("linkHint")}</p>
        <button type="submit" className="button-small" disabled={busy}>
          {t("setUpThere")}
        </button>
      </form>
    </details>
  );
}

function StartAdapting({ task, plan, act, busy }: { task: PlanTask; plan: CarePlan; act: Act; busy: boolean }) {
  const [low, setLow] = useState("80");
  const [high, setHigh] = useState("120");
  return (
    <details className="small">
      <summary>{t("letAdapt", { brand: boot().brand })}</summary>
      <form
        className="plan-adapt-on"
        onSubmit={(event) => {
          event.preventDefault();
          act(task.uid, "adapt_on", { adapt_low: low, adapt_high: high });
        }}
      >
        {task.adapt_fixed ? (
          <p>{t("adaptFixed", { low: task.adapt_fixed[0] ?? "", high: task.adapt_fixed[1] ?? "" })}</p>
        ) : (
          <>
            <p>{t("adaptHow")}</p>
            <div className="entry-grid">
              <p>
                <label>
                  {t("lowest")}
                  <input
                    type="number"
                    min={plan.adapt_bounds[0]}
                    max={100}
                    value={low}
                    onChange={(event) => setLow(event.target.value)}
                  />
                </label>
              </p>
              <p>
                <label>
                  {t("highest")}
                  <input
                    type="number"
                    min={100}
                    max={plan.adapt_bounds[1]}
                    value={high}
                    onChange={(event) => setHigh(event.target.value)}
                  />
                </label>
              </p>
            </div>
          </>
        )}
        <button type="submit" className="button-small" disabled={busy}>
          {t("startAdapting")}
        </button>
      </form>
    </details>
  );
}

function HowWasIt({ task, plan, act, busy }: { task: PlanTask; plan: CarePlan; act: Act; busy: boolean }) {
  const [effort, setEffort] = useState("");
  const [mood, setMood] = useState("");
  return (
    <form
      className="plan-feedback"
      onSubmit={(event) => {
        event.preventDefault();
        act(task.uid, "feedback", { day: task.ask ?? "", effort, mood });
      }}
    >
      <p className="small">
        <strong>{t("howWasIt")}</strong> {t("sessionOf", { day: task.ask_day })}
      </p>
      <label>
        {t("effort")}{" "}
        <select value={effort} onChange={(event) => setEffort(event.target.value)}>
          <option value="">–</option>
          {EFFORTS.map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t("moodAfter")}{" "}
        <select value={mood} onChange={(event) => setMood(event.target.value)}>
          <option value="">–</option>
          {plan.moods.map((choice) => (
            <option key={choice.key} value={choice.key}>
              {choice.label}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" className="button-small" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function ActiveTask({ task, plan, act, busy }: { task: PlanTask; plan: CarePlan; act: Act; busy: boolean }) {
  const does = (action: Parameters<Act>[1]) => () => act(task.uid, action);
  return (
    <li>
      <TaskRow task={task} />
      <form onSubmit={(event) => event.preventDefault()}>
        {task.href ? (
          <a className="button-small" href={task.href}>
            {task.kind === "measure" ? t("enterValue") : t("fillIn")}
          </a>
        ) : task.ticked ? (
          <span className="badge badge--ok">✓ {t("today")}</span>
        ) : (
          <button type="button" className="button-small" disabled={busy} onClick={does("tick")}>
            ✓ {t("doneToday")}
          </button>
        )}
        {task.hevy === "pending" && <span className="badge">{t("hevyPending")}</span>}
        {task.hevy === "done" && (
          <>
            <span className="badge badge--ok">{t("inHevy")}</span>
            {task.hevy_missing.length > 0 && (
              <span className="small">
                {" "}
                {t("hevyMissing")} {task.hevy_missing.join(", ")}
              </span>
            )}
          </>
        )}
        {(task.hevy === "none" || task.hevy === "failed") && (
          <>
            {task.hevy === "failed" && <span className="small">{t("hevyFailed")} </span>}
            <button type="button" className="button-secondary button-small" disabled={busy} onClick={does("hevy")}>
              {t("toHevy")}
            </button>
          </>
        )}
        {task.can_keep && (
          <button type="button" className="button-secondary button-small" disabled={busy} onClick={does("keep")}>
            {t("keep")}
          </button>
        )}
        {task.adapt_switch === "off" && (
          <button type="button" className="link-button" disabled={busy} onClick={does("adapt_off")}>
            {t("stopAdapting")}
          </button>
        )}
        <button type="button" className="link-button" disabled={busy} onClick={does("end")}>
          {t("end")}
        </button>
      </form>
      {task.links.length > 0 && (
        <p className="small">
          {task.links.map((link) => (
            <span key={link.source}>
              <span className={link.status === "done" ? "badge badge--ok" : "badge"}>
                {link.status === "pending"
                  ? t("linkPending", { name: link.label })
                  : link.status === "done"
                    ? `⇄ ${link.label}`
                    : t("linkFailed", { name: link.label })}
              </span>{" "}
              <button
                type="button"
                className="link-button"
                disabled={busy}
                onClick={() => act(task.uid, "unlink", { source: link.source })}
              >
                {t("endLink")}
              </button>{" "}
            </span>
          ))}
        </p>
      )}
      {task.link_to.length > 0 && <LinkElsewhere task={task} act={act} busy={busy} />}
      {task.adapt_switch === "on" && <StartAdapting task={task} plan={plan} act={act} busy={busy} />}
      {task.ask && <HowWasIt task={task} plan={plan} act={act} busy={busy} />}
    </li>
  );
}
