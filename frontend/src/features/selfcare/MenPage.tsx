// Men's health (ADR-0068): a short entry a day (getting up at night, complaints when passing water; desire and
// erection only when that module is on, and only for the person), and the last four weeks in words. No rating;
// what can be worth mentioning at a check-up is said plainly.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { type MenData, type MenIn, menQuery, SELFCARE_KEY, saveMen } from "./api";
import { messages } from "./messages";
import { Choice, NotSaved, Presets, State } from "./parts";

const t = translator(messages);
const NIGHTS = [0, 1, 2, 3, 4].map((n) => ({ value: n, label: n === 4 ? "4+" : `${n}×` }));

function DayForm({ page, busy, onSave }: { page: MenData; busy: boolean; onSave: (body: MenIn) => void }) {
  const [values, setValues] = useState<MenIn>({
    day: page.day,
    nocturia: page.nocturia ?? null,
    desire: page.desire ?? null,
    erection: page.erection ?? null,
    complaints: page.chosen,
  });
  const set = <K extends keyof MenIn>(key: K, value: MenIn[K]) => setValues((before) => ({ ...before, [key]: value }));
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      {page.prostate && (
        <>
          <Choice
            legend={t("upAtNight")}
            name="m-nocturia"
            options={NIGHTS}
            value={values.nocturia ?? null}
            onChange={(n) => set("nocturia", n)}
          />
          <fieldset className="trigger-pick">
            <legend>{t("passingWater")}</legend>
            <div className="tag-choices">
              {page.complaints.map((complaint) => (
                <label key={complaint.key} className="tag-choice">
                  <input
                    type="checkbox"
                    checked={values.complaints.includes(complaint.key)}
                    onChange={(event) =>
                      set(
                        "complaints",
                        event.target.checked
                          ? [...values.complaints, complaint.key]
                          : values.complaints.filter((key) => key !== complaint.key),
                      )
                    }
                  />{" "}
                  {complaint.label}
                </label>
              ))}
            </div>
          </fieldset>
        </>
      )}
      {page.sexuality && (
        <details
          className="more-entry"
          open={page.erection !== null || page.desire !== null || !page.prostate || undefined}
        >
          <summary>{t("desireErection")}</summary>
          <Choice
            legend={t("desire")}
            name="m-desire"
            options={page.levels}
            value={values.desire ?? null}
            onChange={(n) => set("desire", n)}
          />
          <Choice
            legend={t("erection")}
            name="m-erection"
            options={page.levels}
            value={values.erection ?? null}
            onChange={(n) => set("erection", n)}
          />
        </details>
      )}
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function MenPage({ d }: { d: string }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery(menQuery(d));
  usePage(t("men"));
  const save = useMutation({
    mutationFn: saveMen,
    onSuccess: async (_outcome, body) => {
      await client.invalidateQueries({ queryKey: SELFCARE_KEY });
      await navigate({ to: "/selfcare/men/", search: { d: body.day } });
    },
  });
  const page = query.data;
  return (
    <>
      <h1>{t("men")}</h1>
      <State query={query} />
      {page && (
        <>
          <section className="diary-card" id="day">
            <h2>{page.title || t("today")}</h2>
            <Said outcome={save.data} />
            <NotSaved failed={save.isError} />
            <DayForm
              key={`${page.day}-${page.nocturia}-${page.desire}-${page.erection}-${page.chosen.join()}`}
              page={page}
              busy={save.isPending}
              onSave={save.mutate}
            />
          </section>
          <section className="diary-card">
            <h2>{t("fourWeeks")}</h2>
            {page.entered ? (
              <>
                <ul className="plain-list">
                  {page.nights && <li>{page.nights}</li>}
                  {page.often && <li>{page.often}</li>}
                </ul>
                <p className="muted small">{page.entered}</p>
              </>
            ) : (
              <p className="muted">{t("nothingYet")}</p>
            )}
            <details className="more-info">
              <summary>{t("goodToKnow")}</summary>
              <p className="muted small">
                {t("menKnow")}
                {page.checkups && (
                  <>
                    {" "}
                    <a href="/selfcare/checkups/">{t("checkups")}</a>
                  </>
                )}
              </p>
            </details>
          </section>
          <Presets presets={page.presets} />
        </>
      )}
    </>
  );
}
