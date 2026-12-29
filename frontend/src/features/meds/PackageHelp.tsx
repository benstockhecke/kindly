// What kindly read on the photo of a package and found on the web (ADR-0065): the lines read, one of which is
// the product's name; a suggestion for the active ingredient with where it was found. The person takes over
// what fits; only the name and strength go to the search engine, which the page says.
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { Editing, MedAction, MedActionIn } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function Sources({ sources }: { sources: NonNullable<Editing["lookup"]>["sources"] }) {
  if (sources.length === 0) return "–";
  return sources.map((source, n) => (
    <span key={source.url}>
      {n > 0 && " · "}
      <a href={source.url} target="_blank" rel="noopener noreferrer">
        {source.title}
      </a>
    </span>
  ));
}

export function PackageHelp({
  med,
  busy,
  act,
}: {
  med: Editing;
  busy: boolean;
  act: (action: MedAction, body?: Partial<MedActionIn>) => void;
}) {
  const lookup = med.lookup;
  const named = med.name && med.name !== "–";
  if (!med.reading && !lookup && !(med.lookup_offered && named)) return null;
  return (
    <section className="photo-help" id="from-photo">
      {med.reading === "pending" ? (
        <p className="muted" role="status">
          {t("reading", { brand: boot().brand })}
        </p>
      ) : med.lines.length > 0 ? (
        <>
          <p className="small">{t("readLines")}</p>
          <div className="line-picks">
            {med.lines.map((line) => (
              <button
                key={line}
                type="button"
                className="chip"
                disabled={busy}
                onClick={() => act("take_line", { line })}
              >
                {line}
              </button>
            ))}
          </div>
        </>
      ) : (
        (med.reading === "done" || med.reading === "failed") && <p className="muted small">{t("nothingRead")}</p>
      )}
      {med.lookup_offered && named && (
        <>
          {lookup?.status === "pending" && (
            <p className="muted" role="status">
              {t("lookingUp")}
            </p>
          )}
          {lookup?.status === "found" && (
            <div className="lookup-result">
              <p>
                <strong>{t("suggestion")}:</strong> {t("activeIngredient")} {lookup.active}
                {lookup.strength && ` · ${lookup.strength}`}
              </p>
              <button type="button" className="button-small" disabled={busy} onClick={() => act("take_lookup")}>
                {t("takeOver")}
              </button>
              <p className="muted small">
                {t("foundOn")} <Sources sources={lookup.sources} />
              </p>
            </div>
          )}
          {lookup?.status === "none" && (
            <p className="small">
              {t("nothingClear")} <Sources sources={lookup.sources} />
            </p>
          )}
          {lookup?.status === "unavailable" && <p className="muted small">{t("notSetUp")}</p>}
          {lookup?.status === "failed" && <p className="muted small">{t("lookupFailed")}</p>}
          {lookup?.status !== "pending" && lookup?.status !== "unavailable" && (
            <p className="lookup-ask">
              <button
                type="button"
                className="button-secondary button-small"
                disabled={busy}
                onClick={() => act("lookup")}
              >
                {t("lookUp")}
              </button>{" "}
              <span className="muted small">{t("onlySent", { q: med.lookup_query })}</span>
            </p>
          )}
        </>
      )}
    </section>
  );
}
