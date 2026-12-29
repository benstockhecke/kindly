// The widgets that are lists of sentences: patterns, trends, sleep regularity, the weekly review, shares and data
// sources. The sentences come from the server (the analyses' words stand in one place); the app lays them out.
import { boot } from "../../app/boot";
import { dayAndMonth, numericDay } from "../../app/format";
import { translator } from "../../app/i18n";
import type { BodyOf } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const brand = () => ({ brand: boot().brand });

function Foot({ href, text }: { href: string; text: string }) {
  return (
    <p className="w-foot">
      <a href={href}>{text}</a>
    </p>
  );
}

export function PatternsWidget({ body }: { body: BodyOf<"patterns"> }) {
  return (
    <>
      {body.cards.length > 0 ? (
        <>
          <p className="note">{t("described")}</p>
          <ul className="w-list">
            {body.cards.map((card) => (
              <li key={card.href}>
                <a href={card.href}>
                  <strong>{card.name}</strong>
                </a>
                : {card.text}
                {card.also.length > 0 && (
                  <span className="muted small"> {t("alsoSame", { names: card.also.join(", ") })}</span>
                )}
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="note">{body.updating ? t("patternsUpdating", brand()) : t("patternsNone")}</p>
      )}
      <Foot href={body.href} text={t("patternsAll")} />
    </>
  );
}

export function TrendsWidget({ body }: { body: BodyOf<"trends"> }) {
  const none = body.mine ? t("trendsMineNone") : body.updating ? t("trendsUpdating", brand()) : t("trendsNone");
  return (
    <>
      {body.cards.length > 0 ? (
        <ul className="w-list w-trends">
          {body.cards.map((card) => (
            <li key={card.href}>
              <span>
                <a href={card.href}>
                  <strong>{card.name}</strong>
                </a>
                : {card.text}
              </span>
              <svg
                viewBox="0 0 300 110"
                preserveAspectRatio="none"
                className="mini mini--row"
                role="img"
                aria-label={`${card.name}: ${card.text}`}
              >
                <path d={card.path} className="mini-line" />
                <path d={card.line} className="mini-steps" />
              </svg>
            </li>
          ))}
        </ul>
      ) : (
        <p className="note">{none}</p>
      )}
      <Foot href={body.href} text={t("trendsAll")} />
    </>
  );
}

export function SleepRegularityWidget({ body }: { body: BodyOf<"sleep_regularity"> }) {
  if (body.text === null) return <p className="note">{body.updating ? t("sleepUpdating", brand()) : t("sleepNone")}</p>;
  return (
    <>
      <p className="w-text">{body.text}</p>
      {body.months.length > 0 && (
        <ul className="w-bars">
          {body.months.map((month) => (
            <li key={month.month}>
              <span className="w-bar-label">{month.month}</span>
              <meter min={0} max={100} value={month.width}>
                {month.sri}
              </meter>
              <span className="w-bar-value">{month.sri}</span>
            </li>
          ))}
        </ul>
      )}
      {body.href && <Foot href={body.href} text={t("details")} />}
    </>
  );
}

export function WeekReviewWidget({ body }: { body: BodyOf<"week_review"> }) {
  return (
    <>
      <p className="w-meta">
        {dayAndMonth(body.first)} – {dayAndMonth(body.last)} · {t("againstWeek")}
      </p>
      {body.watch.length > 0 && (
        <>
          <p className="w-sub">{t("toWatch")}</p>
          <ul className="w-list w-review w-review--watch">
            {body.watch.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </>
      )}
      {body.good.length > 0 && (
        <>
          <p className="w-sub">{t("wentWell")}</p>
          <ul className="w-list w-review w-review--good">
            {body.good.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </>
      )}
      {body.watch.length + body.good.length === 0 && <p className="note">{t("reviewNeeds", brand())}</p>}
    </>
  );
}

export function SharesWidget({ body }: { body: BodyOf<"shares"> }) {
  return (
    <>
      <p className="w-sub">{t("whoMaySee")}</p>
      {body.mine.length > 0 ? (
        <ul className="w-list">
          {body.mine.map((share) => (
            <li key={`${share.label}-${share.domains}`}>
              <strong>{share.label}</strong> · {share.domains}
              <br />
              <span className="note">
                {share.looked ? t("looked", { when: share.looked }) : t("notLooked")}
                {share.until && ` · ${t("until", { day: numericDay(share.until) })}`}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="note">{t("sharesNone")}</p>
      )}
      {body.to_me.length > 0 && (
        <>
          <p className="w-sub">{t("sharedWithMe")}</p>
          <ul className="w-list">
            {body.to_me.map((share) => (
              <li key={share.href}>
                <a href={share.href}>{share.email}</a>
              </li>
            ))}
          </ul>
        </>
      )}
      <Foot href={body.href} text={t("manageShares")} />
    </>
  );
}

function sourceNote(row: BodyOf<"sources">["rows"][number]): string {
  const data = row.measured
    ? t("newestFrom", { day: numericDay(row.measured) })
    : row.has_data
      ? t("dataPresent")
      : row.ok
        ? t("waitingFirst")
        : t("noDataYet");
  return row.imported ? `${data} · ${t("lastImport", { when: row.imported })}` : data;
}

export function SourcesWidget({ body }: { body: BodyOf<"sources"> }) {
  return (
    <>
      {body.rows.length > 0 ? (
        <ul className="w-list">
          {body.rows.map((row) => (
            <li key={row.label}>
              <span className={row.ok ? "w-dot w-dot--ok" : "w-dot"} aria-hidden="true" />
              <strong>{row.label}</strong> · {row.status}
              <br />
              <span className="note">{sourceNote(row)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="note">{t("sourcesNone")}</p>
      )}
      <Foot href={body.href} text={t("sources")} />
    </>
  );
}
