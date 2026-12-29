// The report for an appointment (ADR-0052): one page for a doctor or therapist, in a version per field and over
// a chosen period. The report itself is a document the server writes (the same templates print it and show it
// to those it is shared with); the app chooses version and period, keeps the person's questions, and prints.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Icon } from "../../ui/Icon";
import { type Outcome, Said } from "../../ui/Said";
import { REPORT_KEY, type Report, reportQuery, saveQuestions, takeQuestion } from "./api";
import { messages } from "./messages";

const t = translator(messages);
export interface ReportSearch {
  for?: string;
  days?: number;
}

function Questions({
  report,
  busy,
  run,
}: {
  report: Report;
  busy: boolean;
  run: (job: () => Promise<Outcome>) => void;
}) {
  const id = useId();
  const [questions, setQuestions] = useState(report.questions);
  return (
    <>
      <details>
        <summary>{t("writeQuestions")}</summary>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            run(() => saveQuestions(questions));
          }}
        >
          <label htmlFor={id} className="visually-hidden">
            {t("yourQuestions")}
          </label>
          <textarea
            id={id}
            rows={5}
            maxLength={3000}
            value={questions}
            onChange={(event) => setQuestions(event.target.value)}
          />
          <button type="submit" disabled={busy}>
            {t("save")}
          </button>
        </form>
      </details>
      {report.suggestions.length > 0 && (
        <details>
          <summary>{t("menopauseQuestions")}</summary>
          <ul className="report-suggest">
            {report.suggestions.map((question) => (
              <li key={question.key}>
                <span>{question.text}</span>{" "}
                <button
                  type="button"
                  className="link-button"
                  disabled={busy}
                  onClick={() => run(() => takeQuestion(question.key))}
                >
                  {t("takeOver")}
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}

export function ReportPage({ search }: { search: ReportSearch }) {
  const client = useQueryClient();
  const query = useQuery(reportQuery(search.for ?? "", search.days ? String(search.days) : ""));
  usePage(t("report"));
  const run = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: () => client.invalidateQueries({ queryKey: REPORT_KEY }),
  });
  const report = query.data;
  return (
    <>
      <div className="no-print">
        <h1>{t("report")}</h1>
        <p className="lead-muted">{t("reportLead")}</p>
        {query.isError && (
          <p className="callout callout--problem" role="alert">
            {t("failed")}{" "}
            <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
              {t("retry")}
            </button>
          </p>
        )}
        {!report && query.isPending && <p className="muted">{t("loading")}</p>}
        {report && (
          <>
            {report.kinds.length > 1 && (
              <>
                <nav className="chips report-kinds" aria-label={t("reportFor")}>
                  {report.kinds.map((kind) => (
                    <Link
                      key={kind.key}
                      className="chip"
                      to="/folder/report/"
                      search={{ for: kind.key }}
                      aria-current={kind.key === report.kind.key ? "true" : undefined}
                    >
                      {kind.title}
                    </Link>
                  ))}
                </nav>
                <p className="muted small">{report.kind.for_whom}</p>
              </>
            )}
            <div className="report-tools">
              <nav className="chips" aria-label={t("period")}>
                {report.periods.map((p) => (
                  <Link
                    key={p}
                    className="chip"
                    to="/folder/report/"
                    search={{ for: report.kind.key, days: p }}
                    aria-current={p === report.days ? "true" : undefined}
                  >
                    {t("days", { p })}
                  </Link>
                ))}
              </nav>
              <button type="button" className="button-secondary report-print" onClick={() => window.print()}>
                <Icon name="download" /> {t("print")}
              </button>
            </div>
            <Said outcome={run.data} />
            {run.isError && (
              <p className="note" role="alert">
                {t("notSaved")}
              </p>
            )}
            <Questions key={report.questions} report={report} busy={run.isPending} run={run.mutate} />
          </>
        )}
      </div>
      {/* the report is a document of the server's own templates, written for print and for the share view */}
      {/* biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own templates; what a person typed is escaped there */}
      {report && <div dangerouslySetInnerHTML={{ __html: report.document }} />}
    </>
  );
}
