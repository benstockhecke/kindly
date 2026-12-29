// The recovery plan (Zielgruppen Z10, ADR-0132), for the person and their counselling: a short entry a day (the
// craving and whether they used, one tap each) and their plan for risky moments in their own words. Described
// as it was: no forecast, no rating; a slip is part of many ways.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { noteToday, planQuery, RECOVERY_KEY, recoveryQuery, savePlan } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const EXACT = { exact: true }; // a way back is not "the current page"

function Failed({ retry }: { retry: () => void }) {
  return (
    <p className="callout callout--problem" role="alert">
      {t("failed")}{" "}
      <button type="button" className="button-secondary button-small" onClick={retry}>
        {t("retry")}
      </button>
    </p>
  );
}

export function RecoveryPage() {
  const client = useQueryClient();
  const query = useQuery(recoveryQuery());
  usePage(t("title"));
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: () => client.invalidateQueries({ queryKey: RECOVERY_KEY }),
  });
  const found = query.data;
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead")}</p>
      {query.isError && <Failed retry={() => void query.refetch()} />}
      {!found && query.isPending && <p className="muted">{t("loading")}</p>}
      {found && (
        <>
          <section className="diary-card" aria-labelledby="rec-today">
            <h2 id="rec-today">{t("today")}</h2>
            <Said outcome={save.data} />
            {save.isError && (
              <p className="note" role="alert">
                {t("notSaved")}
              </p>
            )}
            <fieldset className="choice-row">
              <legend>{t("cravingToday")}</legend>
              {found.cravings.map((choice) => (
                <button
                  key={choice.value}
                  type="button"
                  className="chip"
                  disabled={save.isPending}
                  onClick={() => save.mutate(() => noteToday({ craving: choice.value }))}
                >
                  {choice.label}
                </button>
              ))}
            </fieldset>
            <fieldset className="choice-row">
              <legend>{t("usedToday")}</legend>
              <button
                type="button"
                className="button-secondary button-small"
                disabled={save.isPending}
                onClick={() => save.mutate(() => noteToday({ used: false }))}
              >
                {t("no")}
              </button>{" "}
              <button
                type="button"
                className="button-secondary button-small"
                disabled={save.isPending}
                onClick={() => save.mutate(() => noteToday({ used: true }))}
              >
                {t("yes")}
              </button>
            </fieldset>
            <p className="muted small">{t("drinksElsewhere")}</p>
          </section>
          <section className="diary-card" aria-labelledby="rec-plan">
            <h2 id="rec-plan">{t("myPlan")}</h2>
            <p>{found.has_plan ? t("planSaved") : t("planLike")}</p>
            <Link className="button-small" to="/recovery/plan/">
              {found.has_plan ? t("openPlan") : t("writePlan")}
            </Link>
          </section>
          <section className="diary-card" aria-labelledby="rec-days">
            <h2 id="rec-days">{t("twoWeeks")}</h2>
            <ul className="compact-list">
              {found.course.map((row) => (
                <li key={row.day}>
                  {row.day}: {row.text}
                </li>
              ))}
            </ul>
            <p className="muted small">{t("asItWas")}</p>
          </section>
        </>
      )}
    </>
  );
}

function PlanForm({
  sections,
  busy,
  onSave,
}: {
  sections: { key: string; label: string; value: string }[];
  busy: boolean;
  onSave: (values: Record<string, string>) => void;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(sections.map((section) => [section.key, section.value])),
  );
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      {sections.map((section) => (
        <p key={section.key}>
          <label htmlFor={`plan-${section.key}`}>{section.label}</label>
          <textarea
            id={`plan-${section.key}`}
            rows={4}
            maxLength={3000}
            value={values[section.key] ?? ""}
            onChange={(event) => setValues((before) => ({ ...before, [section.key]: event.target.value }))}
          />
        </p>
      ))}
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function RecoveryPlanPage() {
  const client = useQueryClient();
  const query = useQuery(planQuery());
  usePage(t("myPlan"));
  const save = useMutation({
    mutationFn: savePlan,
    onSuccess: () => client.invalidateQueries({ queryKey: RECOVERY_KEY }),
  });
  return (
    <>
      <p className="back-link">
        <Link to="/recovery/" activeOptions={EXACT}>
          ← {t("title")}
        </Link>
      </p>
      <h1>{t("myPlan")}</h1>
      <p className="lead-muted">{t("ownWords", { brand: boot().brand })}</p>
      {query.isError && <Failed retry={() => void query.refetch()} />}
      {!query.data && query.isPending && <p className="muted">{t("loading")}</p>}
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {query.data && <PlanForm sections={query.data} busy={save.isPending} onSave={save.mutate} />}
      {/* always there, whatever loads */}
      <p className="muted small">{t("emergency")}</p>
    </>
  );
}
