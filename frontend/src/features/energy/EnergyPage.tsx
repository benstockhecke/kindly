// "Energy and strain" (Zielgruppen Z7, ADR-0129): one tap for the energy right now (it goes into the diary),
// large targets, nothing required; the last two weeks and the days after big strain, described as they were.
// kindly suggests no heart rate limit and makes no forecast.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { ENERGY_KEY, noteEnergy, type Pacing, pacingQuery, saveLimit } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function Limit({ pacing, busy, onSave }: { pacing: Pacing; busy: boolean; onSave: (limit: number) => void }) {
  const [limit, setLimit] = useState(pacing.limit ? String(pacing.limit) : "");
  return (
    <form
      className="inline-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(Number(limit) || 0);
      }}
    >
      <label htmlFor="hr-limit">{t("limit")}</label>{" "}
      <input
        type="number"
        id="hr-limit"
        min={60}
        max={200}
        inputMode="numeric"
        value={limit}
        onChange={(event) => setLimit(event.target.value)}
      />{" "}
      <button type="submit" className="button-secondary button-small" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function EnergyPage() {
  const client = useQueryClient();
  const query = useQuery(pacingQuery());
  usePage(t("title"));
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: () => client.invalidateQueries({ queryKey: ENERGY_KEY }),
  });
  const pacing = query.data;
  return (
    <>
      <h1>{t("title")}</h1>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!pacing && query.isPending && <p className="muted">{t("loading")}</p>}
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {pacing && (
        <>
          <section className="diary-card" aria-labelledby="energy-now">
            <h2 id="energy-now">{t("howMuch")}</h2>
            <div className="energy-levels">
              {pacing.levels.map((level) => (
                <button
                  key={level.value}
                  type="button"
                  className="button-secondary"
                  disabled={save.isPending}
                  onClick={() => save.mutate(() => noteEnergy(level.value))}
                >
                  {level.label}
                </button>
              ))}
            </div>
            <p className="muted small">{t("oneTap")}</p>
          </section>
          {pacing.hint && (
            <section className="callout" role="note">
              <p>{t("hint")}</p>
            </section>
          )}
          <section className="diary-card" aria-labelledby="energy-days">
            <h2 id="energy-days">{t("twoWeeks")}</h2>
            {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
            <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("day")}</th>
                    <th scope="col" className="num">
                      {t("steps")}
                    </th>
                    {pacing.limit && (
                      <th scope="col" className="num">
                        {t("above", { n: pacing.limit })}
                      </th>
                    )}
                    <th scope="col" className="num">
                      {t("energy")}
                    </th>
                    <th scope="col" className="num">
                      {t("mood")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {pacing.rows.map((row) => (
                    <tr key={row.day}>
                      <th scope="row">{row.day}</th>
                      <td className="num">{row.steps}</td>
                      {pacing.limit && <td className="num">{row.above}</td>}
                      <td className="num">{row.energy}</td>
                      <td className="num">{row.mood}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </section>
          {pacing.after.length > 0 && (
            <section className="diary-card" aria-labelledby="energy-after">
              <h2 id="energy-after">{t("afterStrain")}</h2>
              <ul className="compact-list">
                {pacing.after.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
              <p className="muted small">{t("asItWas")}</p>
            </section>
          )}
          <section className="diary-card" aria-labelledby="energy-limit">
            <h2 id="energy-limit">{t("ownLimit")}</h2>
            <p className="small">{t("limitHint", { brand: boot().brand })}</p>
            <Limit
              key={pacing.limit ?? 0}
              pacing={pacing}
              busy={save.isPending}
              onSave={(limit) => save.mutate(() => saveLimit(limit))}
            />
          </section>
        </>
      )}
    </>
  );
}
