// "Analyses": what kindly found today in the person's data (recovery and sleep, suggestions, connections,
// patterns, trends), the methods it runs, and the analyses the person started. Connections in time, not causes:
// every finding is said as the server words it, with its caveat.
import { useQuery } from "@tanstack/react-query";
import { type ToggleEvent, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { findingTab, type Overview, overviewQuery } from "./api";
import { Html, Loading, open, Tabs, useInFrame } from "./Frame";
import { messages } from "./messages";
import { SuggestionCard } from "./SuggestionCard";

const t = translator(messages);
const brand = () => ({ brand: boot().brand });
const EDGE = 8;
const GAP = 6;

/** Puts the info box next to its button, inside the window. */
function place(event: ToggleEvent<HTMLDivElement>) {
  if (event.newState !== "open") return;
  const pop = event.currentTarget;
  const button = document.querySelector(`[popovertarget="${pop.id}"]`);
  if (!button) return;
  const b = button.getBoundingClientRect();
  const p = pop.getBoundingClientRect();
  const below = b.bottom + GAP + p.height <= window.innerHeight;
  pop.style.margin = "0";
  pop.style.left = `${Math.max(EDGE, Math.min(window.innerWidth - p.width - EDGE, b.left))}px`;
  pop.style.top = `${below ? b.bottom + GAP : Math.max(EDGE, b.top - p.height - GAP)}px`;
}

function Recovery({ recovery }: { recovery: NonNullable<Overview["recovery"]> }) {
  return (
    <section className="analysis-section" aria-labelledby="recovery-heading">
      <div className="section-head">
        <h2 id="recovery-heading">{t("recovery")}</h2>
        {recovery.courses && (
          <p className="run-meta">
            <a href={recovery.courses}>{t("courses")} →</a>
          </p>
        )}
      </div>
      {recovery.together && (
        <p className="callout callout--attention" role="note">
          {recovery.together}
        </p>
      )}
      <div className="cards">
        {recovery.items.map((item) => (
          <article key={item.name} className={item.attention ? "card card--attention" : "card"}>
            <p className="card-text">
              <strong>{item.name}</strong>: {item.text}
              {!item.fresh && <span className="muted"> {t("noRecent")}</span>}
            </p>
          </article>
        ))}
        {recovery.sleep && (
          <article className="card">
            <p className="card-text">
              <strong>{t("sleepRegularity")}</strong>: {recovery.sleep.text}
            </p>
            <p className="card-links">
              <a href={recovery.sleep.href}>{t("perMonth")}</a>
            </p>
          </article>
        )}
      </div>
    </section>
  );
}

function Connections({ page, onFailed }: { page: Overview; onFailed: () => void }) {
  return (
    <section className="analysis-section" aria-labelledby="current-heading">
      <div className="section-head">
        <h2 id="current-heading">{t("connections")}</h2>
        <Html as="p" className="run-meta" html={page.as_of} />
      </div>
      {page.state === "cards" && (
        <>
          <p className="note">{t("connectionsNote", brand())}</p>
          <div className="cards">
            {page.connections.map((found) => (
              <article key={`${found.x}-${found.y}-${found.lag}`} className="card">
                <Html className="card-server" html={found.card} />
                <p className="card-links">
                  <button
                    type="button"
                    className="link-button"
                    onClick={() => void open(findingTab({ x: found.x, y: found.y, lag: found.lag }), onFailed)}
                  >
                    {t("addChart")}
                  </button>
                </p>
              </article>
            ))}
          </div>
          {page.all_found && (
            <p>
              <a href={page.all_found.href}>{page.all_found.label}</a>
            </p>
          )}
        </>
      )}
      {page.state === "nothing" && (
        <p>
          {t("nothingHeld")} {page.all_found && <a href={page.all_found.href}>{t("details")}</a>}
        </p>
      )}
      {page.state === "first" && <p>{t("firstTime", brand())}</p>}
      {page.state === "empty" && (
        <>
          <p>{t("needsValues", brand())}</p>
          <p>
            <a className="button" href={page.links.enter}>
              {t("enterValue")}
            </a>{" "}
            <a className="button button-secondary" href={page.links.sources}>
              {t("connectSource")}
            </a>
          </p>
        </>
      )}
    </section>
  );
}

function Recipes({ recipes }: { recipes: Overview["recipes"] }) {
  return (
    <section className="analysis-section" aria-labelledby="recipes-heading">
      <h2 id="recipes-heading">{t("analyses")}</h2>
      <p className="note">{t("recipesNote", brand())}</p>
      <ul className="recipes">
        {recipes.map((recipe) => (
          <li key={recipe.key} className="recipe">
            {recipe.today ? (
              <a href={recipe.today} className="recipe-name">
                {recipe.name}
              </a>
            ) : (
              <span className="recipe-name">{recipe.name}</span>
            )}{" "}
            <button
              type="button"
              className="info-button"
              popoverTarget={`info-${recipe.key}`}
              aria-label={t("about", { name: recipe.name })}
            >
              i
            </button>{" "}
            <span className="recipe-when">
              {recipe.daily ? (
                <>
                  {t("daily")} · <a href={recipe.start}>{t("ownChoices")}</a>
                </>
              ) : (
                <a href={recipe.start}>{t("start")}</a>
              )}
            </span>
            <div popover="auto" id={`info-${recipe.key}`} className="info-pop" onToggle={place}>
              <p>
                <strong>{recipe.name}</strong>
              </p>
              <p>{recipe.description}</p>
              {recipe.method && <p className="info-method">{recipe.method}</p>}
              {recipe.sources.length > 0 && (
                <>
                  <p className="info-sources">{t("studies")}</p>
                  <ul>
                    {recipe.sources.map((source) => (
                      <li key={source.url}>
                        <a href={source.url} target="_blank" rel="noopener noreferrer">
                          {source.label}
                        </a>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function OverviewPage() {
  const query = useQuery(overviewQuery());
  const inFrame = useInFrame();
  const [failed, setFailed] = useState(false);
  usePage(t("analyses"));
  const page = query.data;
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: only catches clicks on links inside, to follow them in the app
    // biome-ignore lint/a11y/useKeyWithClickEvents: links are followed by the keyboard as clicks
    <div onClick={inFrame}>
      <div className="page-head">
        <h1>{t("analyses")}</h1>
        <p className="lead-small">
          {t("lead")} <a href="/analysis/advice/">{t("whatHelps")}</a> ·{" "}
          <a href="/analysis/energy/">{t("energyWeight")}</a>
        </p>
      </div>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {page && (
        <>
          <Tabs tabs={page.tabs} onFailed={() => setFailed(true)} />
          {failed && (
            <p className="note" role="alert">
              {t("notDone")}
            </p>
          )}
          {page.recovery && <Recovery recovery={page.recovery} />}
          {(page.advice.length > 0 || page.advice_notes.length > 0) && (
            <section className="analysis-section" aria-labelledby="advice-heading">
              <div className="section-head">
                <h2 id="advice-heading">{t("doGood")}</h2>
                <p className="run-meta">
                  <a href={page.links.advice}>{t("allAdvice")} →</a>
                </p>
              </div>
              {page.advice.length > 0 && <p className="note">{t("adviceNote")}</p>}
              {page.advice_notes.map((note) => (
                <p key={note} className="note advice-rests">
                  {note}
                </p>
              ))}
              {page.advice.length > 0 && (
                <div className="cards">
                  {page.advice.map((suggestion) => (
                    <SuggestionCard key={suggestion.key} suggestion={suggestion} withText />
                  ))}
                </div>
              )}
            </section>
          )}
          <Connections page={page} onFailed={() => setFailed(true)} />
          {page.timing.length > 0 && (
            <section className="analysis-section" aria-labelledby="timing-heading">
              <h2 id="timing-heading">{t("timing")}</h2>
              <p className="note">{t("timingNote")}</p>
              <ul className="timing-list">
                {page.timing.map((line) => (
                  <li key={line.text} className={`timing-${line.kind}`}>
                    <span>{line.text}</span> <span className="muted small">{line.note}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {page.patterns.length > 0 && (
            <section className="analysis-section" aria-labelledby="patterns-heading">
              <h2 id="patterns-heading">{t("patterns")}</h2>
              <p className="note">{t("patternsNote")}</p>
              <div className="cards">
                {page.patterns.map((pattern) => (
                  <article key={pattern.explore} className="card">
                    <Html className="card-server" html={pattern.card} />
                    <p className="card-links">
                      <a href={pattern.explore}>{t("explorePattern")}</a>
                    </p>
                  </article>
                ))}
              </div>
            </section>
          )}
          {page.trends.length > 0 && (
            <section className="analysis-section" aria-labelledby="trends-heading">
              <div className="section-head">
                <h2 id="trends-heading">{t("trends")}</h2>
                <p className="run-meta">
                  <a href={page.links.trends}>{t("allTrends")} →</a>
                </p>
              </div>
              <Html className="cards" html={page.trends.join("")} />
            </section>
          )}
          <Recipes recipes={page.recipes} />
          {page.runs.length > 0 && (
            <details className="analysis-section orders">
              <summary>{t("ownRuns", { n: page.runs.length })}</summary>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("started")}</th>
                    <th scope="col">{t("analysis")}</th>
                    <th scope="col">{t("status")}</th>
                    <th scope="col" />
                  </tr>
                </thead>
                <tbody>
                  {page.runs.map((run) => (
                    <tr key={run.href}>
                      <td>{run.started}</td>
                      <td>{run.name}</td>
                      <td>{run.status}</td>
                      <td>
                        <a href={run.href}>{t("show")}</a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          )}
        </>
      )}
    </div>
  );
}
