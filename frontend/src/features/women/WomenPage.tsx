// Women's health (ADR-0053): the cycle and pregnancy page, its content following the phase of life, and the
// menopause page with three tabs (ADR-0062, ADR-0067). What is said about the cycle is an estimate from the
// person's entries: no method of contraception and no statement about fertile days, which the page says.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Icon } from "../../ui/Icon";
import { type Outcome, Said } from "../../ui/Said";
import {
  intoCalendar,
  remindMonthly,
  type Search,
  type SettingsIn,
  saveDay,
  saveSettings,
  suggestStrength,
  type Which,
  WOMEN_KEY,
  type Women,
  womenQuery,
} from "./api";
import { DayForm } from "./DayForm";
import { BodyTab, InsightTab } from "./Menopause";
import { MonthCalendar } from "./MonthCalendar";
import { messages } from "./messages";

const t = translator(messages);
type Run = (job: () => Promise<Outcome>) => void;

function Phase({ page, busy, run }: { page: Women; busy: boolean; run: Run }) {
  const [values, setValues] = useState<SettingsIn>({
    phase: page.phase,
    due: page.due ?? "",
    lmp: "",
    birth: page.birth ?? "",
  });
  const set = (key: keyof SettingsIn, value: string) => setValues((before) => ({ ...before, [key]: value }));
  const open = (page.phase === "pregnant" && !page.due) || (page.phase === "postpartum" && !page.birth);
  const date = (key: "due" | "lmp" | "birth", label: string) => (
    <p>
      <label htmlFor={`w-${key}`}>{label}</label>
      <input type="date" id={`w-${key}`} value={values[key]} onChange={(event) => set(key, event.target.value)} />
    </p>
  );
  return (
    <details className="phase-choice" open={open || undefined}>
      <summary>
        {t("phaseOfLife")}: <strong>{page.phases.find((phase) => phase.key === page.phase)?.label}</strong>{" "}
        <span className="muted small">({t("change")})</span>
      </summary>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          run(() => saveSettings(values));
        }}
      >
        <p>
          {page.phases.map((phase) => (
            <label key={phase.key} className="inline-label">
              <input
                type="radio"
                name="w-phase"
                checked={values.phase === phase.key}
                onChange={() => set("phase", phase.key)}
              />{" "}
              {phase.label}{" "}
            </label>
          ))}
        </p>
        <div className="entry-grid">
          {date("due", t("due"))}
          {date("lmp", t("lmp"))}
          {date("birth", t("birth"))}
        </div>
        <button type="submit" disabled={busy}>
          {t("save")}
        </button>
      </form>
    </details>
  );
}

function Pregnancy({ page, busy, run }: { page: Women; busy: boolean; run: Run }) {
  const info = page.pregnancy;
  return (
    <section className="diary-card">
      {info ? (
        <>
          <h2>{info.title}</h2>
          <p>{info.left}</p>
          <h3>{t("usualAppointments")}</h3>
          <ul className="plan-suggest-list">
            {info.checkups.map((checkup) => (
              <li key={checkup.label} className={checkup.past ? "muted" : undefined}>
                <strong>{checkup.label}</strong>{" "}
                <span className="small">
                  {checkup.span}
                  {checkup.now && (
                    <>
                      {" · "}
                      <strong>{t("now")}</strong>
                    </>
                  )}
                </span>
                {!checkup.past && (
                  <button
                    type="button"
                    className="link-button"
                    aria-label={t("intoCalendarNamed", { label: checkup.label })}
                    disabled={busy}
                    onClick={() => run(() => intoCalendar(checkup.day, checkup.label))}
                  >
                    {t("intoCalendar")}
                  </button>
                )}
              </li>
            ))}
          </ul>
          <p className="muted small">{t("prenatal")}</p>
          <p>
            <a href="/values/own/?open=body#area-body">{t("enterWeight")}</a> ·{" "}
            <a href="/values/own/?open=vitals#area-vitals">{t("enterPressure")}</a> ·{" "}
            <a href="/medications/">{t("medications")}</a>
          </p>
        </>
      ) : (
        <p className="muted">{t("enterDue")}</p>
      )}
    </section>
  );
}

export function WomenPage({ which, search }: { which: Which; search: Search }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const path = which === "menopause" ? "/women/menopause/" : "/women/";
  const query = useQuery(womenQuery(which, search));
  const title = which === "menopause" ? t("menopause") : t("cycleTitle");
  usePage(title);
  const [version, setVersion] = useState(0); // the forms start anew from what is stored
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: WOMEN_KEY });
      if (outcome.saved) setVersion((n) => n + 1); // refused: what was typed stays (request, 2026-12-13
    },
  });
  const run: Run = (job) => save.mutate(job);
  const busy = save.isPending;
  const page = query.data;
  const brand = { brand: boot().brand };
  const calendar = page?.calendar && <MonthCalendar calendar={page.calendar} path={path} search={search} />;
  return (
    <>
      <h1>{title}</h1>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!page && query.isPending && <p className="muted">{t("loading")}</p>}
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {page && (
        <>
          {page.phase !== "menopause" && <Phase key={`p-${version}`} page={page} busy={busy} run={run} />}
          {page.tabs.length > 0 && (
            <nav className="hub-tabs hub-tabs--compact" aria-label={t("sections")}>
              {page.tabs.map((tab) => (
                <Link
                  key={tab.key}
                  to={path}
                  search={tab.key === "today" ? {} : { tab: tab.key as "insight" | "body" }}
                  aria-current={tab.key === page.tab ? "page" : undefined}
                  activeOptions={{ exact: true, includeSearch: true }}
                >
                  <Icon name={tab.icon} />
                  <span>{tab.label}</span>
                </Link>
              ))}
            </nav>
          )}
          {page.cycle && (
            <section className="diary-card">
              <h2>{t("yourCycle")}</h2>
              {page.cycle.known ? (
                page.cycle.lines.map((line, n) => (
                  <p key={line} className={n === 2 ? "muted small" : undefined}>
                    {line}
                  </p>
                ))
              ) : (
                <p className="muted">{t("enterPeriod", brand)}</p>
              )}
              <p className="muted small">{t("estimate")}</p>
            </section>
          )}
          {page.phase === "pregnant" && <Pregnancy page={page} busy={busy} run={run} />}
          {page.phase === "postpartum" && (
            <section className="diary-card">
              {page.after && (
                <>
                  <h2>{page.after.title}</h2>
                  {page.after.childbed && <p>{t("childbed")}</p>}
                </>
              )}
              <p>
                {t("lowMood")} <a href="/questionnaires/epds/">{t("fillEpds")}</a>
              </p>
            </section>
          )}
          {page.phase !== "pregnant" && page.tab === "today" && (
            <section className="diary-card" id="day">
              <h2>{page.day_title || t("today")}</h2>
              {page.phase === "menopause" && (
                <>
                  <p className="fact-line">{page.last_bleeding || <span className="muted">{t("noBleeding")}</span>}</p>
                  <details className="more-info">
                    <summary>{t("goodToKnow")}</summary>
                    <p className="muted small">{t("menopauseMark")}</p>
                  </details>
                </>
              )}
              <DayForm
                key={`d-${version}-${page.day}`}
                page={page}
                busy={busy}
                onSave={(body) =>
                  run(async () => {
                    const outcome = await saveDay(body);
                    if (outcome.saved) await navigate({ to: path, search: { ...search, d: body.day } });
                    return outcome;
                  })
                }
              />
            </section>
          )}
          {page.insight && <InsightTab insight={page.insight} />}
          {page.body && (
            <BodyTab
              body={page.body}
              busy={busy}
              onStrength={() => run(suggestStrength)}
              onRemind={(key, on) => run(() => remindMonthly(key, on))}
            />
          )}
          {calendar &&
            (page.phase === "menopause" ? (
              <details className="diary-card" id="calendar" open={page.calendar?.chosen || undefined}>
                <summary>
                  <span className="h2-like">{t("calendar")}</span>
                </summary>
                {calendar}
              </details>
            ) : (
              calendar
            ))}
          <p className="muted small">
            <a href="/questionnaires/">{t("questionnaires")}</a> · {t("shareOnly")}
          </p>
        </>
      )}
    </>
  );
}
