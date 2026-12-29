// What stands around the widgets: early warning signs from the person's own entries (ADR-0054; the server's
// words), "Where to find what" until it is closed (ADR-0071), and one line about what is new (DR-02).
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { closeIntro, closeNews, newsClosed } from "../../app/storage";
import { Icon } from "../../ui/Icon";
import type { Start } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function EarlySigns({ early }: { early: NonNullable<Start["early"]> }) {
  return (
    <aside className="callout early-signs">
      <strong>{early.heading}</strong>
      <ul>
        {early.signs.map((sign) => (
          <li key={sign}>{sign}</li>
        ))}
      </ul>
      <p>
        {early.note} <a href={early.crisis_plan.href}>{early.crisis_plan.label}</a>
      </p>
    </aside>
  );
}

// While an illness is noted (request, 2026-12-14: straight to entering symptoms and temperature; the words are the
// server's, the hints from the illness page.
export function IllCard({ ill }: { ill: NonNullable<Start["ill"]> }) {
  return (
    <aside className="callout ill-card" aria-labelledby="ill-card-title">
      <h2 id="ill-card-title" className="ill-card-title">
        {ill.heading}
      </h2>
      <p>{ill.status}</p>
      {ill.warnings.map((warning) => (
        <p key={warning} className="note" role="note">
          {warning}
        </p>
      ))}
      <p className="ill-card-actions">
        <a className="button" href={ill.symptoms}>
          {t("illSymptoms")}
        </a>
        <a className="button button-secondary" href={ill.temperature}>
          {t("illTemperature")}
        </a>
        <a href={ill.page}>{t("illPage")}</a>
      </p>
    </aside>
  );
}

const PLACES = ["Today", "Topics", "Enter", "Data", "Insights", "Plan", "Menu"] as const;

export function Intro() {
  const [closed, setClosed] = useState(false);
  if (closed) return null;
  const brand = { brand: boot().brand };
  return (
    <aside className="callout nav-intro" aria-labelledby="nav-intro-title">
      <h2 id="nav-intro-title" className="nav-intro-title">
        {t("introTitle")}
      </h2>
      <dl className="nav-intro-list">
        {PLACES.flatMap((place) => [
          <dt key={`${place}-name`}>{t(`intro${place}`)}</dt>,
          <dd key={`${place}-text`}>{t(`intro${place}Text`, brand)}</dd>,
        ])}
      </dl>
      <button
        type="button"
        className="button-secondary button-small"
        onClick={() => {
          closeIntro();
          setClosed(true);
        }}
      >
        {t("gotIt")}
      </button>
    </aside>
  );
}

export function NewsNote({ news }: { news: NonNullable<Start["news"]> }) {
  const [closed, setClosed] = useState(() => newsClosed() === news.version);
  if (closed) return null;
  const count = news.items.length;
  return (
    <div className="news-row">
      <details className="news-note">
        <summary>
          <Icon name="sparkles" /> <span>{t(count === 1 ? "newsOne" : "newsMany", { v: news.version, n: count })}</span>
        </summary>
        <ul>
          {news.items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
        <p className="news-note-foot">
          {t("newsMissing")} {/* the site's feedback dialog opens on this attribute (static/js/feedback.js) */}
          <button type="button" className="link-button" data-feedback-open>
            {t("tellUs")}
          </button>
        </p>
      </details>
      <button
        type="button"
        className="icon-button news-note-close"
        aria-label={t("hideNews")}
        title={t("hideNews")}
        onClick={() => {
          closeNews(news.version);
          setClosed(true);
        }}
      >
        <Icon name="x" />
      </button>
    </div>
  );
}
