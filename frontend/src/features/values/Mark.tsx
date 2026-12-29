// Where a value comes from: the source's logo or an icon, its name for screen readers and as a tooltip, and a
// sparkle when AI was involved.
import { translator } from "../../app/i18n";
import { Icon } from "../../ui/Icon";
import type { ValueTile } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function Mark({ mark }: { mark: NonNullable<ValueTile["mark"]> }) {
  const title = mark.ai ? `${mark.label} · ${t("withAi")}` : mark.label;
  return (
    <span className="source-mark" title={title}>
      {mark.logo ? (
        <img className="source-mark-logo" src={mark.logo} alt="" width="16" height="16" />
      ) : (
        <Icon name={mark.icon ?? "plug"} />
      )}
      {mark.ai && <Icon name="sparkles" className="source-mark-ai" />}
      <span className="visually-hidden">{title}</span>
    </span>
  );
}
