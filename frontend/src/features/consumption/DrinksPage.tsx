// The drinks diary (Zielgruppen Z2, ADR-0124): what the person drank, in standard glasses, with the nights
// after next to it. Calm and without moral: no rating, no streak, no counter. The note on counselling appears
// only when the server sets it, and judges nothing.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { DRINKS_KEY, type Drinks, drinksQuery, saveDrinks } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function Glasses({
  diary,
  busy,
  onSave,
}: {
  diary: Drinks;
  busy: boolean;
  onSave: (glasses: Record<string, number>, none: boolean) => void;
}) {
  const [counts, setCounts] = useState<Record<string, string>>(() =>
    Object.fromEntries(diary.glasses.map((glass) => [glass.key, String(glass.count)])),
  );
  const glasses = () => Object.fromEntries(Object.entries(counts).map(([key, count]) => [key, Number(count) || 0]));
  return (
    <form
      className="drinks-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(glasses(), false);
      }}
    >
      <div className="drinks-grid">
        {diary.glasses.map((glass) => (
          <label key={glass.key} className="drinks-glass" htmlFor={`glass-${glass.key}`}>
            <strong>{glass.name}</strong> <small className="muted">{glass.size}</small>
            <input
              type="number"
              id={`glass-${glass.key}`}
              min={0}
              max={30}
              step={1}
              inputMode="numeric"
              value={counts[glass.key] ?? ""}
              onChange={(event) => setCounts((before) => ({ ...before, [glass.key]: event.target.value }))}
            />
          </label>
        ))}
      </div>
      <div className="actions">
        <button type="submit" disabled={busy}>
          {t("save")}
        </button>{" "}
        <button type="button" className="button-secondary" disabled={busy} onClick={() => onSave({}, true)}>
          {t("nothing")}
        </button>
      </div>
      {diary.none && <p className="muted small">{t("notedNothing")}</p>}
    </form>
  );
}

export function DrinksPage({ d }: { d: string }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery(drinksQuery(d));
  usePage(t("drinks"));
  const diary = query.data;
  const save = useMutation({
    mutationFn: (job: { glasses: Record<string, number>; none: boolean; day: string }) =>
      saveDrinks(job.day, job.glasses, job.none),
    onSuccess: async (_outcome, job) => {
      await client.invalidateQueries({ queryKey: DRINKS_KEY });
      await navigate({ to: "/consumption/alcohol/", search: { d: job.day } });
    },
  });
  const brand = { brand: boot().brand };
  return (
    <>
      <h1>{t("drinks")}</h1>
      <p className="lead-muted">{t("drinksLead")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!diary && query.isPending && <p className="muted">{t("loading")}</p>}
      {diary && (
        <>
          <section className="diary-card" aria-labelledby="drinks-day">
            <h2 id="drinks-day">{diary.title || t("today")}</h2>
            <p className="small">
              <Link to="/consumption/alcohol/" search={{ d: diary.previous }}>
                ← {t("dayBefore")}
              </Link>
              {diary.next && (
                <>
                  {" · "}
                  <Link to="/consumption/alcohol/" search={{ d: diary.next }}>
                    {t("dayAfter")} →
                  </Link>
                </>
              )}
            </p>
            <Said outcome={save.data} />
            {save.isError && (
              <p className="note" role="alert">
                {t("notSaved")}
              </p>
            )}
            <Glasses
              key={`${diary.day}-${diary.glasses.map((glass) => glass.count).join("-")}-${diary.none}`}
              diary={diary}
              busy={save.isPending}
              onSave={(glasses, none) => save.mutate({ glasses, none, day: diary.day })}
            />
          </section>
          <section className="diary-card" aria-labelledby="drinks-weeks">
            <h2 id="drinks-weeks">{t("lastWeeks")}</h2>
            <ul className="compact-list">
              {diary.weeks.map((week) => (
                <li key={week.span}>
                  {week.span}: {week.text || <span className="muted">{t("noEntries")}</span>}
                </li>
              ))}
            </ul>
            <p className="muted small">{t("standardGlass", brand)}</p>
          </section>
          <section className="diary-card" aria-labelledby="drinks-nights">
            <h2 id="drinks-nights">{t("evenings")}</h2>
            {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
            <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("evening")}</th>
                    <th scope="col" className="num">
                      {t("alcohol")}
                    </th>
                    <th scope="col" className="num">
                      {t("sleep")}
                    </th>
                    <th scope="col" className="num">
                      {t("hrv")}
                    </th>
                    <th scope="col" className="num">
                      {t("resting")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {diary.rows.map((row) => (
                    <tr key={row.day}>
                      <th scope="row">{row.day}</th>
                      <td className="num">
                        {row.grams}
                        {row.fddb && <span className="muted small"> fddb</span>}
                      </td>
                      <td className="num">{row.sleep}</td>
                      <td className="num">{row.hrv}</td>
                      <td className="num">{row.resting}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <p className="muted small">{t("nightAfter", brand)}</p>
          </section>
          {diary.experiment && (
            <section className="diary-card">
              <h2>{t("tryOut")}</h2>
              <p>{diary.experiment.text}</p>
              <a className="button-secondary button-small" href={diary.experiment.href}>
                {t("toTrials")}
              </a>
            </section>
          )}
          {diary.heavy && (
            <section className="callout" role="note">
              <p>{t("counselling")}</p>
            </section>
          )}
        </>
      )}
    </>
  );
}
