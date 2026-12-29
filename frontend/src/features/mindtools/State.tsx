// The state of a page's query, and what is said when saving failed.
import type { UseQueryResult } from "@tanstack/react-query";
import { translator } from "../../app/i18n";
import { messages } from "./messages";

const t = translator(messages);

export function State({ query }: { query: UseQueryResult<unknown> }) {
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

export function NotSaved({ failed }: { failed: boolean }) {
  return failed ? (
    <p className="note" role="alert">
      {t("notSaved")}
    </p>
  ) : null;
}
