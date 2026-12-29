// The widgets that show what the analyses found: a chart, the normal range of a value, the strongest connections
// and the result of an analysis the person started. Charts are drawn by the site's chart library (ui/Chart.tsx).
// The sentences of connections and findings come as HTML from the analyses' own templates on the server: one
// wording on every page, escaped there; never something a person typed into the app.
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { Chart } from "../../ui/Chart";
import type { BodyOf } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const brand = () => ({ brand: boot().brand });
const fromServer = (html: string) => ({ __html: html });

function Foot({ href, text }: { href: string; text: string }) {
  return (
    <p className="w-foot">
      <a href={href}>{text}</a>
    </p>
  );
}

export function ChartWidget({ body }: { body: BodyOf<"chart"> }) {
  return (
    <>
      <Chart chart={body.chart} periods={body.periods} />
      {body.foot && <Foot href={body.foot.href} text={body.foot.label} />}
    </>
  );
}

export function ChartMissing({ body }: { body: BodyOf<"chart_missing"> }) {
  const text = body.why === "two" ? t("chartTwo") : body.why === "board" ? t("chartBoard") : t("chartChoose");
  return <p className="note">{text}</p>;
}

const NO_PERIODS: unknown[] = [];

export function NormalRangeWidget({ body }: { body: BodyOf<"hrv"> }) {
  if (body.name === null) return <p className="note">{body.updating ? t("rangeUpdating", brand()) : t("rangeNone")}</p>;
  return (
    <>
      <p className={body.attention ? "w-text w-text--attention" : "w-text"}>
        <strong>{body.name}</strong>: {body.text}
      </p>
      {body.together && <p className="w-text w-text--attention">{body.together}</p>}
      {body.chart && <Chart chart={body.chart} periods={NO_PERIODS} label={`${body.name}: ${t("rangeChart")}`} />}
      {body.href && <Foot href={body.href} text={t("showCourse")} />}
    </>
  );
}

export function ConnectionsWidget({ body }: { body: BodyOf<"connections"> }) {
  return (
    <>
      {body.rows.length > 0 ? (
        <>
          <ul className="w-list">
            {body.rows.map((row) => (
              // biome-ignore lint/security/noDangerouslySetInnerHtml: the analyses' own template, escaped on the server
              <li key={row} dangerouslySetInnerHTML={fromServer(row)} />
            ))}
          </ul>
          <p className="w-note">{t("cameTogether")}</p>
        </>
      ) : (
        <p className="note">{body.updating ? t("connectionsUpdating", brand()) : t("connectionsNone")}</p>
      )}
      <Foot href={body.href} text={t("connectionsAll")} />
    </>
  );
}

export function AnalysisWidget({ body }: { body: BodyOf<"analysis"> }) {
  if (body.heading === null) return <p className="note">{t("analysisChoose")}</p>;
  const [name, ...rest] = body.heading.split(" · ");
  return (
    <>
      <p className="w-text">
        <strong>{name}</strong>
        {rest.map((part) => ` · ${part}`).join("")}
      </p>
      {body.findings.length > 0 && (
        <ul
          className="findings w-findings"
          // biome-ignore lint/security/noDangerouslySetInnerHtml: the analyses' own template, escaped on the server
          dangerouslySetInnerHTML={fromServer(body.findings.join(""))}
        />
      )}
      {body.cards.length > 0 && (
        <ul className="w-list">
          {body.cards.map((card) => (
            <li key={card.name}>
              <strong>{card.name}</strong>: {card.text}
            </li>
          ))}
        </ul>
      )}
      {body.text && <p className="w-text">{body.text}</p>}
      {body.href && <Foot href={body.href} text={t("wholeAnalysis")} />}
    </>
  );
}
