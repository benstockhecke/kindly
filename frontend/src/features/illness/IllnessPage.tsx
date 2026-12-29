// Acute illness (ADR-0164): the phase of being ill, the symptoms of a day in four groups, the temperature, the
// course of the phase and when to see a doctor. No diagnosis: the hints are fixed thresholds, said by the server.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import {
  changePhase,
  ILLNESS_KEY,
  type Illness,
  illnessQuery,
  type PhaseChange,
  removeEntry,
  saveSymptoms,
  saveTemperature,
} from "./api";
import { messages } from "./messages";
import { Records } from "./Records";
import { SymptomForm } from "./SymptomForm";

const t = translator(messages);

function Phase({ page, busy, onChange }: { page: Illness; busy: boolean; onChange: (body: PhaseChange) => void }) {
  const [asking, setAsking] = useState(false);
  const phase = page.phase;
  if (!phase)
    return (
      <p>
        {t("notIll")}{" "}
        <button type="button" disabled={busy} onClick={() => onChange({ action: "start", day: page.day })}>
          {t("startIll")}
        </button>
      </p>
    );
  return (
    <>
      <p className="phase-line">
        <strong>{phase.title}</strong>{" "}
        {phase.open ? (
          <button type="button" disabled={busy} onClick={() => onChange({ action: "end", day: page.today })}>
            {t("endIll")}
          </button>
        ) : (
          <button
            type="button"
            className="button-secondary"
            disabled={busy}
            onClick={() => onChange({ action: "reopen" })}
          >
            {t("goesOn")}
          </button>
        )}
      </p>
      <p className="muted small">{t("phaseHint")}</p>
      {asking ? (
        <p role="alert">
          {t("reallyRemove")}{" "}
          <button
            type="button"
            className="danger button-small"
            disabled={busy}
            onClick={() => {
              setAsking(false);
              onChange({ action: "remove", start: phase.start });
            }}
          >
            {t("yesRemove")}
          </button>{" "}
          <button type="button" className="button-secondary button-small" onClick={() => setAsking(false)}>
            {t("cancel")}
          </button>
        </p>
      ) : (
        <p>
          <button type="button" className="link-button" onClick={() => setAsking(true)}>
            {t("removePhase")}
          </button>
        </p>
      )}
    </>
  );
}

export interface TemperatureChange {
  day: string;
  value: string;
  time: string;
  replace: string;
}

function Temperature({
  page,
  busy,
  onSave,
  changing = null,
}: {
  page: Illness;
  busy: boolean;
  onSave: (value: string, time: string) => void;
  changing?: TemperatureChange | null;
}) {
  const id = useId();
  const [value, setValue] = useState(changing?.value ?? "");
  const [time, setTime] = useState(changing?.time ?? "");
  return (
    <>
      <form
        className="entry-grid"
        onSubmit={(event) => {
          event.preventDefault();
          onSave(value, time);
        }}
      >
        <p>
          <label htmlFor={`${id}-t`}>{t("degrees")}</label>
          <input
            type="text"
            inputMode="decimal"
            id={`${id}-t`}
            placeholder="37,8"
            required
            value={value}
            onChange={(event) => setValue(event.target.value)}
          />
        </p>
        <p>
          <label htmlFor={`${id}-time`}>{t("time")}</label>
          <input type="time" id={`${id}-time`} value={time} onChange={(event) => setTime(event.target.value)} />
        </p>
        <p>
          <button type="submit" disabled={busy}>
            {t("saveTemperature")}
          </button>
        </p>
      </form>
      {page.temperatures.length > 0 && (
        <ul className="compact-list" aria-label={t("measured")}>
          {page.temperatures.map((item, n) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: two measurements can read the same
            <li key={`${item.text}-${n}`}>
              {item.text} {item.fever && <span className="badge badge--warn">{t("fever")}</span>}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function Course({ page }: { page: Illness }) {
  return (
    <>
      {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
      <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
        <table>
          <thead>
            <tr>
              <th scope="col">{t("day")}</th>
              {page.groups.map((group) => (
                <th key={group.key} scope="col" className="num">
                  {group.label}
                </th>
              ))}
              <th scope="col" className="num">
                {t("temperature")}
              </th>
            </tr>
          </thead>
          <tbody>
            {page.course.map((row) => (
              <tr key={row.day}>
                <th scope="row">{row.day}</th>
                {page.groups.map((group) => {
                  const found = row.groups.find((g) => g.key === group.key);
                  return (
                    <td key={group.key} className="num">
                      {found ? found.level : "–"}
                    </td>
                  );
                })}
                <td className="num">{row.temperature || "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <p className="muted small">{t("scale")}</p>
    </>
  );
}

export function IllnessPage({ d, e = "" }: { d: string; e?: string }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery(illnessQuery(d, e));
  const [changingTemperature, setChangingTemperature] = useState<TemperatureChange | null>(null);
  usePage(t("title"));
  const [version, setVersion] = useState(0); // the forms start anew after saving
  const save = useMutation({
    mutationFn: (send: () => Promise<Outcome>) => send(),
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: ILLNESS_KEY });
      if (outcome.saved) setVersion((n) => n + 1);
    },
  });
  const page = query.data;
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
      {!page && query.isPending && <p className="muted">{t("loading")}</p>}
      {page && (
        <>
          {page.warnings.length > 0 && (
            <div className="callout callout--problem" role="alert">
              <ul className="compact-list">
                {page.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
              <p className="small">{t("emergency")}</p>
            </div>
          )}
          <Said outcome={save.data} />
          {save.isError && (
            <p className="note" role="alert">
              {t("notSaved")}
            </p>
          )}
          <section className="diary-card" aria-labelledby="ill-phase">
            <h2 id="ill-phase" className="visually-hidden">
              {t("phaseHeading")}
            </h2>
            <Phase page={page} busy={save.isPending} onChange={(body) => save.mutate(() => changePhase(body))} />
          </section>
          <section className="diary-card" aria-labelledby="ill-day">
            <h2 id="ill-day">{page.day_title ? t("howOn", { day: page.day_title }) : t("howToday")}</h2>
            <p>
              <label htmlFor="ill-day-pick">{t("day")}</label>{" "}
              <input
                type="date"
                id="ill-day-pick"
                max={page.today}
                value={page.day}
                onChange={(event) =>
                  event.target.value && void navigate({ to: "/ill/", search: { d: event.target.value } })
                }
              />
            </p>
            <SymptomForm
              key={`${version}-${page.day}-${page.editing}`}
              page={page}
              busy={save.isPending}
              onSave={(body) =>
                save.mutate(async () => {
                  const outcome = await saveSymptoms(body);
                  if (outcome.saved && page.editing) await navigate({ to: "/ill/", search: { d: page.day } });
                  return outcome;
                })
              }
              onStop={() => void navigate({ to: "/ill/", search: { d: page.day } })}
            />
          </section>
          <section className="diary-card" aria-labelledby="ill-temperature">
            <h2 id="ill-temperature">{t("temperature")}</h2>
            <Temperature
              key={`${version}-${page.day}-${changingTemperature?.replace ?? ""}`}
              page={page}
              busy={save.isPending}
              changing={changingTemperature}
              onSave={(temperature, time) =>
                save.mutate(async () => {
                  const day = changingTemperature?.day ?? page.day;
                  const replace = changingTemperature?.replace ?? "";
                  const outcome = await saveTemperature({ day, temperature, time, replace });
                  if (outcome.saved) setChangingTemperature(null);
                  return outcome;
                })
              }
            />
          </section>
          {page.course.length > 0 && (
            <section className="diary-card" aria-labelledby="ill-course">
              <h2 id="ill-course">{t("course")}</h2>
              <Course page={page} />
              {page.records.length > 0 && (
                <>
                  <h3>{t("entries")}</h3>
                  <Records
                    records={page.records}
                    busy={save.isPending}
                    onDelete={(record) => save.mutate(() => removeEntry(record))}
                    onChange={(record) => {
                      if (record.kind === "temperature") {
                        setChangingTemperature({
                          day: record.day,
                          value: record.value,
                          time: record.at,
                          replace: record.id,
                        });
                        document.getElementById("ill-temperature")?.scrollIntoView?.();
                      } else {
                        void navigate({ to: "/ill/", search: { d: record.day, e: record.id } });
                        document.getElementById("ill-day")?.scrollIntoView?.();
                      }
                    }}
                  />
                </>
              )}
            </section>
          )}
          {page.past.length > 0 && (
            <section className="diary-card" aria-labelledby="ill-past">
              <h2 id="ill-past">{t("past")}</h2>
              <ul className="compact-list">
                {page.past.map((text) => (
                  <li key={text}>{text}</li>
                ))}
              </ul>
            </section>
          )}
          <p className="muted small">
            {t("noAdvice")} {t("emergency")}
          </p>
        </>
      )}
    </>
  );
}
