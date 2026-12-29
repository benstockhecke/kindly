// Small pieces the pages of the data sources share.
import { translator } from "../../app/i18n";
import { messages } from "./messages";

const t = translator(messages);

export function Loading({ pending, failed, retry }: { pending: boolean; failed: boolean; retry: () => void }) {
  if (failed)
    return (
      <p className="callout callout--problem" role="alert">
        {t("failed")}{" "}
        <button type="button" className="button-secondary button-small" onClick={retry}>
          {t("retry")}
        </button>
      </p>
    );
  return pending ? <p className="muted">{t("loading")}</p> : null;
}
