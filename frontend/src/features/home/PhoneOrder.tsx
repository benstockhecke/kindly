// The order of the widgets on a phone, apart from their places on a big screen (request, 2026-12-18: "eine Möglichkeit die
// Reihenfolge der Widgets festzulegen, getrennt von der Aufteilung in der Desktopversion"). On a phone the panel of
// "Customize the page" shows it open; on a big screen it is folded.
import { translator } from "../../app/i18n";
import { phoneMessages } from "./phoneMessages";
import "./phone.css";

const t = translator(phoneMessages);

interface Props {
  widgets: { id: string; title: string; phone: number }[];
  open: boolean;
  busy: boolean;
  onOrder: (ids: string[]) => void;
}

export function PhoneOrder({ widgets, open, busy, onOrder }: Props) {
  const order = [...widgets].sort((a, b) => a.phone - b.phone);
  const move = (index: number, by: number) => {
    const ids = order.map((w) => w.id);
    const [moved] = ids.splice(index, 1);
    if (moved === undefined) return;
    ids.splice(index + by, 0, moved);
    onOrder(ids);
  };
  return (
    <details className="phone-order" open={open}>
      <summary>{t("phoneOrder")}</summary>
      <p className="muted small">{t("phoneOrderHint")}</p>
      <ol>
        {order.map((w, n) => (
          <li key={w.id}>
            <span>{w.title}</span>
            <button
              type="button"
              className="icon-button"
              aria-label={t("phoneUp", { name: w.title })}
              title={t("phoneUp", { name: w.title })}
              disabled={busy || n === 0}
              onClick={() => move(n, -1)}
            >
              ↑
            </button>
            <button
              type="button"
              className="icon-button"
              aria-label={t("phoneDown", { name: w.title })}
              title={t("phoneDown", { name: w.title })}
              disabled={busy || n === order.length - 1}
              onClick={() => move(n, 1)}
            >
              ↓
            </button>
          </li>
        ))}
      </ol>
    </details>
  );
}
