// What a reading page shows while its data are on their way, or when they did not come.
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
