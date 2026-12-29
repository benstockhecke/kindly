// "Sharing": the person's shares, active and ended, each as a card with what it covers and who looked last; a
// professional's request for a focus is said at the top. Ending a share asks once more, in place.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { type Card, endShare, SHARING_KEY, type Shares, sharesQuery, shareWithTeam, takeSaid } from "./api";
import { messages } from "./messages";

const t = translator(messages);
type Outcome = Parameters<typeof Said>[0]["outcome"];

function Facts({ card, page }: { card: Card; page: Shares }) {
  return (
    <dl className="facts">
      <dt>{t("areas")}</dt>
      <dd className="chips-line">
        {card.areas.map((area) => (
          <span key={area.long} className="chip-static" title={area.long}>
            {area.short}
            {area.limited && ` (${t("chosenValues")})`}
          </span>
        ))}
        {card.paused.map((area) => (
          <span key={area} className="chip-static muted" title={t("paused")}>
            {area} ⏸
          </span>
        ))}
      </dd>
      <dt>{t("sees")}</dt>
      <dd>{card.sees || "–"}</dd>
      {card.may && (
        <>
          <dt>{page.may_label}</dt>
          <dd>{card.may}</dd>
        </>
      )}
      <dt>{t("until")}</dt>
      <dd>{card.until}</dd>
      {card.focus && (
        <>
          <dt>{t("focus")}</dt>
          <dd>{card.focus}</dd>
        </>
      )}
      <dt>{t("lastLooked")}</dt>
      <dd>{card.last_looked || "–"}</dd>
    </dl>
  );
}

function ShareCard({ card, page, onDone }: { card: Card; page: Shares; onDone: (outcome: Outcome) => void }) {
  const [asking, setAsking] = useState(false);
  const act = useMutation({
    mutationFn: (what: "end" | "team") => (what === "end" ? endShare(card.id) : shareWithTeam(card.id)),
    onSuccess: onDone,
  });
  const state = card.state === "active" ? `✓ ${t("active")}` : card.state === "locked" ? t("locked") : t("ended");
  return (
    <article className={card.state === "active" ? "share-card" : "share-card share-card--ended"}>
      <header>
        <h3>{card.label}</h3>
        <p className="share-tags">
          <span className="tag">{card.role}</span>{" "}
          <span className="tag">{card.kind === "link" ? t("link") : t("account")}</span>{" "}
          <span className={card.state === "active" ? "tag tag--ok" : "tag"}>{state}</span>
        </p>
      </header>
      {card.kind === "account" && (
        <p className="share-who">
          {card.who ? (
            <>
              {card.who}
              {card.who_note && (
                <>
                  {" "}
                  · {card.who_note} <small className="muted">({t("ownStatement")})</small>
                </>
              )}
            </>
          ) : (
            <span className="muted">{t("waitingSignIn")}</span>
          )}
        </p>
      )}
      <Facts card={card} page={page} />
      {card.team.length > 0 && (
        <p className="small">
          <strong>{t("team")}:</strong> {t("alsoTeam", { names: card.team.join(", ") })}{" "}
          <button
            type="button"
            className="button-secondary button-small"
            disabled={act.isPending}
            onClick={() => act.mutate("team")}
          >
            {t("shareTeam")}
          </button>
        </p>
      )}
      {act.isError && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      {card.state === "active" && (
        <div className="actions">
          {card.asked && (
            <Link to="/sharing/$pk/request/" params={{ pk: String(card.id) }}>
              <strong>{t("openRequest")}</strong>
            </Link>
          )}
          <Link to="/sharing/$pk/edit/" params={{ pk: String(card.id) }}>
            {t("change")}
          </Link>
          {asking ? (
            <span role="alert">
              {t("endAsk")}{" "}
              <button
                type="button"
                className="button-small danger"
                disabled={act.isPending}
                onClick={() => act.mutate("end")}
              >
                {t("endYes")}
              </button>{" "}
              <button type="button" className="button-secondary button-small" onClick={() => setAsking(false)}>
                {t("cancel")}
              </button>
            </span>
          ) : (
            <button type="button" className="button-secondary button-small" onClick={() => setAsking(true)}>
              {t("endShare")}: {card.label}
            </button>
          )}
        </div>
      )}
    </article>
  );
}

export function SharesPage() {
  const client = useQueryClient();
  const query = useQuery(sharesQuery());
  // what was said when a share was made, changed or decided on the page before
  const [outcome, setOutcome] = useState<Outcome>(() => {
    const said = takeSaid();
    return said.length ? { saved: true, said } : undefined;
  });
  usePage(t("sharing"));
  const page = query.data;
  const done = (found: Outcome) => {
    setOutcome(found);
    void client.invalidateQueries({ queryKey: SHARING_KEY });
  };
  return (
    <>
      <div className="page-head">
        <h1>{t("sharing")}</h1>
        <p className="lead-muted">{t("lead")}</p>
      </div>
      <Said outcome={outcome} />
      <p>
        <Link className="button" to="/sharing/new/">
          + {t("newShare")}
        </Link>{" "}
        {page?.received && <a href={page.care}>{page.received} →</a>}
      </p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {query.isPending && <p className="muted">{t("loading")}</p>}
      {page && (
        <>
          {page.asked.length > 0 && (
            <div className="callout">
              {page.asked.map((asked) => (
                <p key={asked.id}>
                  {t("asksFocus", { name: asked.name })}{" "}
                  <Link to="/sharing/$pk/request/" params={{ pk: String(asked.id) }}>
                    {t("lookDecide")} →
                  </Link>
                </p>
              ))}
            </div>
          )}
          <h2>{t("activeShares")}</h2>
          <div className="share-grid">
            {page.active.length === 0 && <p>{t("nothingShared")}</p>}
            {page.active.map((card) => (
              <ShareCard key={card.id} card={card} page={page} onDone={done} />
            ))}
          </div>
          {page.ended.length > 0 && (
            <details className="ended-shares">
              <summary>{t(page.ended.length === 1 ? "endedOne" : "endedMany", { n: page.ended.length })}</summary>
              <div className="share-grid">
                {page.ended.map((card) => (
                  <ShareCard key={card.id} card={card} page={page} onDone={done} />
                ))}
              </div>
            </details>
          )}
        </>
      )}
    </>
  );
}
