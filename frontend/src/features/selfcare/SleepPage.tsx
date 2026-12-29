// The sleep diary (ADR-0068): a night in a few estimates, the last two weeks (how much of the time in bed the
// person sleeps, how regular they get up; the server's words), and the habits guides to healthy sleep
// recommend. Estimates are enough; nobody should look at the clock at night for it.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { SELFCARE_KEY, type SleepData, type SleepIn, saveSleep, sleepQuery } from "./api";
import { messages } from "./messages";
import { Choice, NotSaved, Presets, State } from "./parts";

const t = translator(messages);
const STEPS = ["step1", "step2", "step3", "step4", "step5"] as const;

function NightForm({ page, busy, onSave }: { page: SleepData; busy: boolean; onSave: (body: SleepIn) => void }) {
  const [values, setValues] = useState<SleepIn>({
    day: page.day,
    bed: page.bed,
    wake: page.wake,
    up: page.up,
    latency: page.latency ?? null,
    awake: page.awake ?? null,
    quality: page.quality ?? null,
  });
  const set = <K extends keyof SleepIn>(key: K, value: SleepIn[K]) =>
    setValues((before) => ({ ...before, [key]: value }));
  const time = (key: "bed" | "wake" | "up", label: string) => (
    <p>
      <label htmlFor={`s-${key}`}>{label}</label>
      <input type="time" id={`s-${key}`} value={values[key]} onChange={(event) => set(key, event.target.value)} />
    </p>
  );
  const minutes = (key: "latency" | "awake", label: string) => (
    <p>
      <label htmlFor={`s-${key}`}>{label}</label>
      <input
        type="number"
        id={`s-${key}`}
        min={0}
        max={600}
        inputMode="numeric"
        value={values[key] ?? ""}
        onChange={(event) => set(key, event.target.value === "" ? null : Number(event.target.value))}
      />
    </p>
  );
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      <div className="time-grid">
        {time("bed", t("bed"))}
        {minutes("latency", t("latency"))}
        {minutes("awake", t("awake"))}
        {time("wake", t("wake"))}
        {time("up", t("up"))}
      </div>
      <Choice
        legend={t("howSlept")}
        name="s-quality"
        options={page.qualities}
        value={values.quality ?? null}
        onChange={(n) => set("quality", n)}
      />
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
      <p className="muted small">{t("estimates")}</p>
    </form>
  );
}

export function SleepPage({ d }: { d: string }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery(sleepQuery(d));
  usePage(t("sleep"));
  const save = useMutation({
    mutationFn: saveSleep,
    onSuccess: async (_outcome, body) => {
      await client.invalidateQueries({ queryKey: SELFCARE_KEY });
      await navigate({ to: "/selfcare/sleep-diary/", search: { d: body.day } });
    },
  });
  const page = query.data;
  return (
    <>
      <h1>{t("sleep")}</h1>
      <State query={query} />
      {page && (
        <>
          <section className="diary-card" id="night">
            <h2>{page.title || t("lastNight")}</h2>
            <Said outcome={save.data} />
            <NotSaved failed={save.isError} />
            <NightForm
              key={`${page.day}-${page.bed}-${page.up}-${page.quality}`}
              page={page}
              busy={save.isPending}
              onSave={save.mutate}
            />
          </section>
          <section className="diary-card">
            <h2>{t("twoWeeks")}</h2>
            {page.efficiency !== null && page.efficiency !== undefined ? (
              <>
                <p>
                  <span className="bp-average">{page.efficiency} %</span> {t("ofTimeInBed")}{" "}
                  <span className="muted small">· {page.asleep}</span>
                </p>
                {page.regular && <p className="small">{page.regular}</p>}
                <details className="more-info">
                  <summary>{t("whatNumbers")}</summary>
                  <p className="muted small">{t("efficiency")}</p>
                </details>
                <details>
                  <summary className="small">{page.entered}</summary>
                  <ul className="plain-list small">
                    {page.rows.map((row) => (
                      <li key={row.day}>
                        <Link to="/selfcare/sleep-diary/" search={{ d: row.day }} hash="night">
                          {row.label}
                        </Link>
                        {row.text && `: ${row.text}`}
                      </li>
                    ))}
                  </ul>
                </details>
              </>
            ) : (
              <p className="muted">{t("enterNights")}</p>
            )}
          </section>
          <details className="diary-card">
            <summary>
              <span className="h2-like">{t("stepsThatHelp")}</span>
            </summary>
            <ol className="small">
              {STEPS.map((step) => (
                <li key={step}>{t(step)}</li>
              ))}
            </ol>
            {page.steps_note && <p className="small">{page.steps_note}</p>}
            <p className="muted small">{t("habits")}</p>
          </details>
          <Presets presets={page.presets} />
        </>
      )}
    </>
  );
}
