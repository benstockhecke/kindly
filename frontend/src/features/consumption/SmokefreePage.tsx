// "Smoke-free" (Zielgruppen Z8, ADR-0130): the stop date, how the person's own values developed since, and
// today's craving in one tap. No counter of days, no pressure: one calm sentence about the course.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { noteSmoking, SMOKE_KEY, saveStop, smokeQuery } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const CRAVINGS = Array.from({ length: 11 }, (_, n) => n);

export function SmokefreePage() {
  const client = useQueryClient();
  const query = useQuery(smokeQuery());
  usePage(t("smokefree"));
  const [stop, setStop] = useState("");
  const [cigarettes, setCigarettes] = useState("");
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: () => client.invalidateQueries({ queryKey: SMOKE_KEY }),
  });
  const found = query.data;
  const smoked = () => (cigarettes === "" ? null : Number(cigarettes));
  return (
    <>
      <h1>{t("smokefree")}</h1>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!found && query.isPending && <p className="muted">{t("loading")}</p>}
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {found && (
        <>
          {found.stop ? (
            <>
              <p className="lead">{t("yourStop", { day: found.stop })}</p>
              {found.values.length > 0 ? (
                <>
                  <ul className="compact-list">
                    {found.values.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                  <p className="muted small">{t("means")}</p>
                </>
              ) : (
                <p className="muted">{t("valuesLater")}</p>
              )}
            </>
          ) : (
            <section className="diary-card">
              <h2>{t("stopDate")}</h2>
              <form
                className="inline-form"
                onSubmit={(event) => {
                  event.preventDefault();
                  save.mutate(() => saveStop(stop || found.today));
                }}
              >
                <label htmlFor="stop-day">{t("stopDay")}</label>{" "}
                <input
                  type="date"
                  id="stop-day"
                  max={found.today}
                  value={stop || found.today}
                  onChange={(event) => setStop(event.target.value)}
                />{" "}
                <button type="submit" disabled={save.isPending}>
                  {t("save")}
                </button>
              </form>
              <p className="muted small">{t("alsoPast")}</p>
            </section>
          )}
          <section className="diary-card" aria-labelledby="craving-today">
            <h2 id="craving-today">{t("today")}</h2>
            <fieldset className="choice-row">
              <legend>{t("craving")}</legend>
              {CRAVINGS.map((n) => (
                <button
                  key={n}
                  type="button"
                  className="chip"
                  disabled={save.isPending}
                  onClick={() => save.mutate(() => noteSmoking(n, smoked()))}
                >
                  {n}
                </button>
              ))}
            </fieldset>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                save.mutate(() => noteSmoking(null, smoked()));
              }}
            >
              <p>
                <label htmlFor="cig">{t("smoked")}</label>{" "}
                <input
                  type="number"
                  id="cig"
                  min={0}
                  max={100}
                  inputMode="numeric"
                  value={cigarettes}
                  onChange={(event) => setCigarettes(event.target.value)}
                />{" "}
                <button type="submit" className="button-secondary button-small" disabled={save.isPending}>
                  {t("save")}
                </button>
              </p>
            </form>
            {found.cravings && (
              <p className="small">
                {t("cravings")}: {found.cravings}
              </p>
            )}
          </section>
          {found.experiment && (
            <section className="diary-card">
              <h2>{t("tryOut")}</h2>
              <p>{found.experiment.text}</p>
              <a className="button-secondary button-small" href={found.experiment.href}>
                {t("toTrials")}
              </a>
            </section>
          )}
          {found.stop && (
            <form
              className="inline-form small"
              onSubmit={(event) => {
                event.preventDefault();
                if (stop) save.mutate(() => saveStop(stop));
              }}
            >
              <label htmlFor="stop-again">{t("newStop")}</label>{" "}
              <input
                type="date"
                id="stop-again"
                max={found.today}
                value={stop}
                onChange={(event) => setStop(event.target.value)}
              />{" "}
              <button type="submit" className="link-button" aria-label={t("saveNewStop")} disabled={save.isPending}>
                {t("save")}
              </button>
            </form>
          )}
        </>
      )}
    </>
  );
}
