// The glucose course (Zielgruppen Z11, ADR-0133): the sensor's values of the last two weeks next to sleep,
// training and meals, and the person's own target range. A display of the person's own values: no advice on
// insulin, no warnings, no forecasts; kindly suggests no range and only counts the share of values inside it.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { type Course, courseQuery, GLUCOSE_KEY, saveRange } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function RangeForm({ course }: { course: Course }) {
  const client = useQueryClient();
  const [low, setLow] = useState(course.low);
  const [high, setHigh] = useState(course.high);
  const save = useMutation({
    mutationFn: () => saveRange(low, high),
    onSuccess: () => client.invalidateQueries({ queryKey: GLUCOSE_KEY }),
  });
  return (
    <>
      <form
        className="inline-form"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <label htmlFor="g-low">{t("from")}</label>{" "}
        <input
          type="text"
          inputMode="decimal"
          id="g-low"
          size={4}
          value={low}
          onChange={(event) => setLow(event.target.value)}
        />{" "}
        <label htmlFor="g-high">{t("to")}</label>{" "}
        <input
          type="text"
          inputMode="decimal"
          id="g-high"
          size={4}
          value={high}
          onChange={(event) => setHigh(event.target.value)}
        />{" "}
        <button type="submit" className="button-secondary button-small" disabled={save.isPending}>
          {t("save")}
        </button>
      </form>
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
    </>
  );
}

export function GlucosePage() {
  const query = useQuery(courseQuery());
  usePage(t("title"));
  const course = query.data;
  const has = (column: "sleep" | "training" | "energy") => course?.shown.includes(column) ?? false;
  const ranged = Boolean(course?.low);
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!course && query.isPending && <p className="muted">{t("loading")}</p>}
      {course && (
        <>
          <section className="diary-card" aria-labelledby="glucose-days">
            <h2 id="glucose-days">{t("twoWeeks")}</h2>
            {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
            <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("day")}</th>
                    <th scope="col" className="num">
                      {t("mean")}
                    </th>
                    <th scope="col" className="num">
                      {t("lowHigh")}
                    </th>
                    {ranged && (
                      <th scope="col" className="num">
                        {t("inRange")}
                      </th>
                    )}
                    {has("sleep") && (
                      <th scope="col" className="num">
                        {t("sleep")}
                      </th>
                    )}
                    {has("training") && (
                      <th scope="col" className="num">
                        {t("training")}
                      </th>
                    )}
                    {has("energy") && (
                      <th scope="col" className="num">
                        {t("energy")}
                      </th>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {course.rows.map((row) => (
                    <tr key={row.day}>
                      <th scope="row">{row.day}</th>
                      <td className="num">{row.mean}</td>
                      <td className="num">{row.range}</td>
                      {ranged && <td className="num">{row.inside}</td>}
                      {has("sleep") && <td className="num">{row.sleep}</td>}
                      {has("training") && <td className="num">{row.training}</td>}
                      {has("energy") && <td className="num">{row.energy}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </section>
          <section className="diary-card" aria-labelledby="glucose-target">
            <h2 id="glucose-target">{t("ownRange")}</h2>
            <p className="small">{t("rangeHint", { brand: boot().brand })}</p>
            <RangeForm key={`${course.low}-${course.high}`} course={course} />
          </section>
          <p className="small">
            <a href="/sources/">{t("connect")}</a>
          </p>
        </>
      )}
    </>
  );
}
