// One entry in the list of a day: when, what, what it is (the server's words), and what the person can do with
// their own: decide a suggestion, change, tick off, take it to another calendar app as a file, delete.
import { translator } from "../../app/i18n";
import type { Item, ItemAction } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function DayItem({
  item,
  busy,
  act,
  edit,
}: {
  item: Item;
  busy: boolean;
  act: (uid: string, action: ItemAction) => void;
  edit: (item: Item) => void;
}) {
  const uid = item.uid;
  const state = ["suggested", "done", "skipped"].includes(item.status) ? ` plan-item--${item.status}` : "";
  return (
    <li className={`plan-item plan-item--${item.kind}${state}`}>
      {item.time && <span className="plan-time">{item.time}</span>}
      <span className="plan-title">{item.title}</span>
      <span className="plan-meta">{item.meta}</span>
      {item.note && <span className="plan-meta">{item.note}</span>}
      {uid ? (
        <span className="plan-actions">
          {item.status === "suggested" ? (
            <>
              <button type="button" className="button-small" disabled={busy} onClick={() => act(uid, "accept")}>
                {t("accept")}
              </button>
              <button type="button" className="link-button" disabled={busy} onClick={() => act(uid, "decline")}>
                {t("decline")}
              </button>
            </>
          ) : (
            <>
              <button type="button" className="link-button" aria-label={t("change")} onClick={() => edit(item)}>
                ✎
              </button>
              {!item.weekly && item.status === "planned" && (
                <button
                  type="button"
                  className="link-button"
                  aria-label={t("done")}
                  disabled={busy}
                  onClick={() => act(uid, "done")}
                >
                  ✓
                </button>
              )}
              {item.ics && (
                <a
                  className="link-button"
                  href={item.ics}
                  download
                  aria-label={t("toOtherApp")}
                  title={t("toOtherApp")}
                >
                  ⤓
                </a>
              )}
              <button
                type="button"
                className="link-button"
                aria-label={t("delete")}
                disabled={busy}
                onClick={() => act(uid, "delete")}
              >
                ×
              </button>
            </>
          )}
        </span>
      ) : (
        item.rate && (
          <a className="plan-meta" href={item.rate}>
            {t("rate")}
          </a>
        )
      )}
    </li>
  );
}
