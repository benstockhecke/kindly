// Questionnaires (ADR-0050): the list with the last score and a reminder, filling one in, and its result with the
// course. All three share a frame, so the way through them loads no page. A questionnaire is no diagnosis; what a
// result says about a change comes from the server.
import { type UseQueryResult, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useId, useState } from "react";
import { numericDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import {
  formQuery,
  LIST_KEY,
  listQuery,
  type Questionnaire,
  type Questionnaires,
  resultQuery,
  sendAnswers,
  setReminder,
} from "./api";
import { messages } from "./messages";

const t = translator(messages);
const EXACT = { exact: true }; // a way back is not "the current page"

function State({ query }: { query: UseQueryResult<unknown> }) {
  if (query.isError)
    return (
      <p className="callout callout--problem" role="alert">
        {t("failed")}{" "}
        <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
          {t("retry")}
        </button>
      </p>
    );
  return query.isPending && !query.data ? <p className="muted">{t("loading")}</p> : null;
}

function Back() {
  return (
    <p className="back-link">
      <Link to="/questionnaires/" activeOptions={EXACT}>
        ← {t("title")}
      </Link>
    </p>
  );
}

function Row({ row, intervals }: { row: Questionnaires["rows"][number]; intervals: number[] }) {
  const client = useQueryClient();
  const id = useId();
  const [every, setEvery] = useState(row.every ? String(row.every) : "");
  const save = useMutation({
    mutationFn: () => setReminder(row.key, every ? Number(every) : null),
    onSuccess: () => client.invalidateQueries({ queryKey: LIST_KEY, exact: true }),
  });
  return (
    <article className="diary-card">
      <h2 className="h2-like">{row.title}</h2>
      <p>
        {row.last ? (
          <>
            {t(row.last.band ? "lastBand" : "last", {
              date: numericDay(row.last.day),
              score: row.last.score,
              band: row.last.band,
            })}{" "}
            <Link to="/questionnaires/$key/result/" params={{ key: row.key }}>
              {t("course")}
            </Link>
          </>
        ) : (
          <span className="muted">{t("notYet")}</span>
        )}
      </p>
      <div className="today-actions">
        <Link className="button-small" to="/questionnaires/$key/" params={{ key: row.key }}>
          {t("fill")}
        </Link>
        <form
          className="inline-form"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          <label className="muted small" htmlFor={id}>
            {t("remindMe")}
            <span className="visually-hidden">: {row.title}</span>
          </label>
          <select id={id} value={every} onChange={(event) => setEvery(event.target.value)}>
            <option value="">{t("never")}</option>
            {intervals.map((d) => (
              <option key={d} value={d}>
                {t("everyDays", { d })}
              </option>
            ))}
          </select>
          <button type="submit" className="button-secondary button-small" disabled={save.isPending}>
            {t("save")}
          </button>
        </form>
      </div>
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
    </article>
  );
}

export function ListPage() {
  const query = useQuery(listQuery());
  usePage(t("title"));
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead")}</p>
      <State query={query} />
      {query.data?.rows.map((row) => (
        <Row key={`${row.key}-${row.every}`} row={row} intervals={query.data.intervals} />
      ))}
    </>
  );
}

function Form({ form }: { form: Questionnaire }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const [answers, setAnswers] = useState<Record<string, string>>({});
  usePage(form.name);
  const send = useMutation({
    mutationFn: () => sendAnswers(form.key, answers),
    onSuccess: async (outcome) => {
      if (!outcome.saved) return;
      await client.invalidateQueries({ queryKey: LIST_KEY });
      await navigate({ to: "/questionnaires/$key/result/", params: { key: form.key } });
    },
  });
  const choose = (item: string, value: string) => setAnswers((before) => ({ ...before, [item]: value }));
  return (
    <>
      <Back />
      <h1>{form.title}</h1>
      <p className="lead-muted">{form.intro}</p>
      <form
        className="questionnaire"
        onSubmit={(event) => {
          event.preventDefault();
          send.mutate();
        }}
      >
        {form.items.map((item, n) => (
          <fieldset key={item.key} className="q-item">
            <legend>
              {n + 1}. {item.text}
            </legend>
            {item.days !== null && (
              <label className="q-option">
                <input
                  type="number"
                  min={0}
                  max={item.days}
                  inputMode="numeric"
                  required
                  className="input-short"
                  value={answers[item.key] ?? ""}
                  onChange={(event) => choose(item.key, event.target.value)}
                />{" "}
                {t("days")}
              </label>
            )}
            {item.options.map((option) => (
              <label key={option.value} className="q-option">
                <input
                  type="radio"
                  name={`item-${item.key}`}
                  value={option.value}
                  required
                  checked={answers[item.key] === String(option.value)}
                  onChange={() => choose(item.key, String(option.value))}
                />{" "}
                {option.label}
              </label>
            ))}
          </fieldset>
        ))}
        <Said outcome={send.data} />
        {send.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <button type="submit" disabled={send.isPending}>
          {t("done")}
        </button>
      </form>
      <p className="muted small">{form.citation}</p>
    </>
  );
}

export function FillPage({ name }: { name: string }) {
  const query = useQuery(formQuery(name));
  if (!query.data)
    return (
      <>
        <Back />
        <State query={query} />
      </>
    );
  return <Form key={query.data.key} form={query.data} />;
}

export function ResultPage({ name }: { name: string }) {
  const query = useQuery(resultQuery(name));
  const result = query.data;
  usePage(result?.title ?? t("title"));
  return (
    <>
      <Back />
      <h1>{result?.title ?? t("title")}</h1>
      <State query={query} />
      {result && (
        <>
          {result.printed && <p className="print-only">{result.printed}</p>}
          {/* the line to help, when the question about it was answered: the server's own template */}
          {/* biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own template, nothing a person typed */}
          {result.help && <div dangerouslySetInnerHTML={{ __html: result.help }} />}
          {result.latest ? (
            <>
              <p className="q-score">
                <strong>{result.latest.score}</strong>{" "}
                <span className="muted">
                  / {result.maximum} {result.unit || t("points")}
                </span>
                {result.latest.band && ` · ${result.latest.band}`}
              </p>
              {result.change && <p>{result.change}</p>}
              <p className="muted small">{t("noDiagnosis")}</p>
              {result.history.length > 1 && (
                <>
                  <h2>{t("course")}</h2>
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">{t("day")}</th>
                        <th scope="col" className="num">
                          {t("points")}
                        </th>
                        {result.bands && <th scope="col">{t("range")}</th>}
                      </tr>
                    </thead>
                    <tbody>
                      {result.history.map((row, n) => (
                        // biome-ignore lint/suspicious/noArrayIndexKey: a questionnaire can be filled in twice on a day
                        <tr key={`${row.day}-${n}`}>
                          <td>{numericDay(row.day)}</td>
                          <td className="num">{row.score}</td>
                          {result.bands && <td>{row.band}</td>}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
              {result.answers.length > 0 && (
                <details data-advanced>
                  <summary>{t("lastAnswers")}</summary>
                  <ol>
                    {result.answers.map((answered) => (
                      <li key={answered.text}>
                        {answered.text}: <strong>{answered.answer || "–"}</strong>
                      </li>
                    ))}
                  </ol>
                </details>
              )}
            </>
          ) : (
            <p className="muted">{t("notYet")}</p>
          )}
          <p className="no-print">
            <Link className="button-secondary" to="/questionnaires/$key/" params={{ key: result.key }}>
              {t("again")}
            </Link>
          </p>
          <p className="muted small">{result.citation}</p>
        </>
      )}
    </>
  );
}
