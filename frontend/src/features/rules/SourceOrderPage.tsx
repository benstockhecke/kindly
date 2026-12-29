// Which source counts first per area when several measure the same value on a day (ADR-0030). A source moves up
// or down, or the area goes back to the basic rule; a change counts backwards (everything is computed again).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { moveSource, ORDER_KEY, orderQuery, type SourceArea } from "./api";
import { messages } from "./messages";
import { Back, NotSaved, State } from "./Shared";

const t = translator(messages);
type Move = (area: string, source: string, move: "up" | "down" | "reset") => void;

function Area({ area, busy, move }: { area: SourceArea; busy: boolean; move: Move }) {
  const last = area.sources.length - 1;
  return (
    <section className="source">
      <h2>{area.name}</h2>
      <p className="muted">{t(area.own ? "ownOrder" : "basicRule")}</p>
      <ol className="source-order">
        {area.sources.map((source, index) => (
          <li key={source.key}>
            <span>
              {index + 1}. <strong>{source.label}</strong>
              {source.kind && <small className="muted"> ({source.kind})</small>}
            </span>
            <span className="source-order-buttons">
              {index > 0 && (
                <button
                  type="button"
                  className="button-secondary button-small"
                  aria-label={t("furtherUp", { name: source.label })}
                  disabled={busy}
                  onClick={() => move(area.key, source.key, "up")}
                >
                  ↑ {t("up")}
                </button>
              )}
              {index < last && (
                <button
                  type="button"
                  className="button-secondary button-small"
                  aria-label={t("furtherDown", { name: source.label })}
                  disabled={busy}
                  onClick={() => move(area.key, source.key, "down")}
                >
                  ↓ {t("down")}
                </button>
              )}
            </span>
          </li>
        ))}
      </ol>
      {area.against.map((pair) => (
        <p key={`${pair.first}-${pair.second}`} className="callout">
          {t("against", { a: pair.first, aKind: pair.first_kind, b: pair.second, bKind: pair.second_kind })}
        </p>
      ))}
      {area.own && (
        <button
          type="button"
          className="button-secondary button-small"
          disabled={busy}
          onClick={() => move(area.key, "", "reset")}
        >
          {t("backToRule")}
        </button>
      )}
    </section>
  );
}

export function SourceOrderPage() {
  const client = useQueryClient();
  const query = useQuery(orderQuery());
  usePage(t("order"));
  const change = useMutation({
    mutationFn: moveSource,
    onSuccess: () => client.invalidateQueries({ queryKey: ORDER_KEY }),
  });
  const found = query.data;
  return (
    <>
      <Back href={found?.back} />
      <h1>{t("order")}</h1>
      <p>{t("orderLead", { brand: boot().brand })}</p>
      <p className="muted">{t("orderBackwards")}</p>
      <State query={query} />
      <Said outcome={change.data} />
      <NotSaved failed={change.isError} />
      {found?.areas.map((area) => (
        <Area
          key={area.key}
          area={area}
          busy={change.isPending}
          move={(key, source, move) => change.mutate({ area: key, source, move })}
        />
      ))}
      {found && found.areas.length === 0 && <p>{t("nothingToOrder")}</p>}
    </>
  );
}
