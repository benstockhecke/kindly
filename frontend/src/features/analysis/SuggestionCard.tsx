// A suggestion from research (ADR-0034): the suggestion, and folded away what it rests on and when it is shown.
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { Suggestion } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function SuggestionCard({ suggestion, withText }: { suggestion: Suggestion; withText: boolean }) {
  return (
    <article className="card advice">
      <h3 className="advice-title">{suggestion.title}</h3>
      {withText && <p className="card-text">{suggestion.text}</p>}
      <details className="advice-more">
        <summary>{t("learnMore")}</summary>
        <p>{suggestion.more}</p>
        <p className="muted small">
          <strong>{t("evidence")}:</strong> {suggestion.evidence}
          <br />
          <strong>{t("shownWhen", { brand: boot().brand })}:</strong> {suggestion.condition}
          <br />
          <strong>{t("restsWhen")}:</strong> {suggestion.rests}
        </p>
        <ul className="advice-sources">
          {suggestion.sources.map((source) => (
            <li key={source.url}>
              {source.label}{" "}
              <a href={source.url} rel="noopener noreferrer">
                {source.url}
              </a>
            </li>
          ))}
        </ul>
      </details>
    </article>
  );
}
