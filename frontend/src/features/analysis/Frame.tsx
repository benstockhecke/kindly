// What the analysis pages share: the server's own words as HTML, the way back, the tabs of the workspace, and
// links inside the frame that the app follows without loading the page again.
import { translator } from "../../app/i18n";
import { newTab, type Tab } from "./api";
import { messages } from "./messages";

export { useInFrame } from "../../app/links";
export { Html } from "../../ui/Html";

const t = translator(messages);
export const ANALYSES = "/analysis/";

export function Back() {
  return (
    <p className="back-link">
      <a href={ANALYSES}>{t("back")}</a>
    </p>
  );
}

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

/** Goes where the server says, or tells why not. Another tab is another frame: the page is loaded. */
export async function open(call: Promise<{ href: string }>, failed: () => void) {
  try {
    const answer = await call;
    if (answer.href) window.location.assign(answer.href);
    else failed();
  } catch {
    failed();
  }
}

export function Tabs({ tabs, current = "", onFailed }: { tabs: Tab[]; current?: string; onFailed: () => void }) {
  const mark = (key: string) =>
    key === current ? { className: "tab tab--active", "aria-current": "page" as const } : { className: "tab" };
  return (
    <nav className="tabs" aria-label={t("tabs")}>
      <a href={ANALYSES} {...mark("")}>
        {t("discovered")}
      </a>
      {tabs.map((tab) => (
        <a key={tab.key} href={tab.href} {...mark(tab.key)}>
          {tab.name}
        </a>
      ))}
      <button
        type="button"
        className="tab tab--add"
        title={t("newTab")}
        aria-label={t("newTab")}
        onClick={() => void open(newTab(), onFailed)}
      >
        +
      </button>
    </nav>
  );
}
