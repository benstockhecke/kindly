// Check-ups and vaccinations (ADR-0068): what the statutory health insurance pays for at the person's age, each
// with when it was last done and when it is due (the server's words). kindly does not judge the person's
// health, which the page says with where the list comes from.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { actOnCheckup, type Checkup, type CheckupsData, checkupsQuery, SELFCARE_KEY, saveBirthYear } from "./api";
import { messages } from "./messages";
import { NotSaved, State } from "./parts";

const t = translator(messages);
type Run = (job: () => Promise<Outcome>) => void;

function Row({ row, today, busy, run }: { row: Checkup; today: string; busy: boolean; run: Run }) {
  const [done, setDone] = useState(today);
  const [remind, setRemind] = useState(today);
  return (
    <li className={`checkup is-${row.state}`}>
      <div className="checkup-main">
        <strong>{row.title}</strong>
        {row.who && <span className="badge"> {row.who === "women" ? t("forWomen") : t("forMen")}</span>}{" "}
        <span className="muted small">{row.text}</span>{" "}
        <span className="small checkup-state">
          {row.state === "due" && <strong>{t("due")}</strong>}
          {row.state === "due" && row.said && " · "}
          {row.said}
        </span>
      </div>
      <details className="checkup-actions">
        <summary className="small">{t("noteOrPlan")}</summary>
        <form
          className="inline-form"
          onSubmit={(event) => {
            event.preventDefault();
            run(() => actOnCheckup(row.key, "done", done));
          }}
        >
          <label className="small">
            {t("doneOn")}{" "}
            <input type="date" max={today} value={done} onChange={(event) => setDone(event.target.value)} />
          </label>{" "}
          <button type="submit" className="button-small" disabled={busy}>
            {t("enter")}
          </button>
        </form>
        {row.plannable && (
          <form
            className="inline-form"
            onSubmit={(event) => {
              event.preventDefault();
              run(() => actOnCheckup(row.key, "calendar", remind));
            }}
          >
            <label className="small">
              {t("remindOn")}{" "}
              <input type="date" min={today} value={remind} onChange={(event) => setRemind(event.target.value)} />
            </label>{" "}
            <button type="submit" className="button-secondary button-small" disabled={busy}>
              {t("intoCalendar")}
            </button>
          </form>
        )}
      </details>
    </li>
  );
}

function BirthYear({ page, busy, run }: { page: CheckupsData; busy: boolean; run: Run }) {
  const [year, setYear] = useState("");
  return (
    <form
      className="callout"
      onSubmit={(event) => {
        event.preventDefault();
        if (year) run(() => saveBirthYear(Number(year)));
      }}
    >
      <label htmlFor="c-y">{t("birthYear", { brand: boot().brand })}</label>{" "}
      <input
        type="number"
        id="c-y"
        min={1900}
        max={Number(page.today.slice(0, 4))}
        inputMode="numeric"
        className="input-short"
        value={year}
        onChange={(event) => setYear(event.target.value)}
      />{" "}
      <button type="submit" className="button-small" disabled={busy}>
        {t("save")}
      </button>{" "}
      <span className="muted small">{t("onlyYou")}</span>
    </form>
  );
}

export function CheckupsPage() {
  const client = useQueryClient();
  const query = useQuery(checkupsQuery());
  usePage(t("checkups"));
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: () => client.invalidateQueries({ queryKey: SELFCARE_KEY }),
  });
  const run: Run = (job) => save.mutate(job);
  const page = query.data;
  const list = (title: string, rows: Checkup[]) =>
    rows.length > 0 &&
    page && (
      <>
        <h2>{title}</h2>
        <ul className="checkup-list">
          {rows.map((row) => (
            <Row key={row.key} row={row} today={page.today} busy={save.isPending} run={run} />
          ))}
        </ul>
      </>
    );
  return (
    <>
      <h1>{t("checkups")}</h1>
      <State query={query} />
      <Said outcome={save.data} />
      <NotSaved failed={save.isError} />
      {page && (
        <>
          {page.age === null || page.age === undefined ? (
            <BirthYear page={page} busy={save.isPending} run={run} />
          ) : (
            <p className="lead-muted">{page.lead}</p>
          )}
          {list(t("checkups"), page.checks)}
          {list(t("vaccinations"), page.vaccines)}
          <details className="more-info">
            <summary>{t("whereFrom")}</summary>
            <p className="muted small">{t("gba", { brand: boot().brand })}</p>
          </details>
        </>
      )}
    </>
  );
}
