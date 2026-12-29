// One current medication or supplement: what, how much and when, how the intake went and recent side effects
// (the server's words), and what the person can do: taken now (when needed), change, note a side effect, stop.
import { Link } from "@tanstack/react-router";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import type { Act, Card, MedsData } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function MedCard({
  med,
  page,
  path,
  act,
  busy,
}: {
  med: Card;
  page: MedsData;
  path: "/medications/" | "/medications/supplements/";
  act: Act;
  busy: boolean;
}) {
  const id = useId();
  const [text, setText] = useState("");
  const [strength, setStrength] = useState("1");
  return (
    <article className="diary-card med-card">
      {med.photo && (
        <a href={med.photo} className="package-link" target="_blank" rel="noopener">
          <img src={med.photo} alt={t("packageOf", { name: med.label })} className="package-thumb" loading="lazy" />
        </a>
      )}
      <h3>
        {med.label} <span className="muted small">{med.form}</span>
      </h3>
      {med.active ? (
        <p className="small">{t("activeIs", { active: med.active })}</p>
      ) : (
        page.lookup_offered && (
          <p className="small">
            <Link to={path} search={{ edit: med.uid }} hash="from-photo">
              {t("findActive")}
            </Link>
          </p>
        )
      )}
      <p>{med.line}</p>
      {med.note && <p className="muted small">{med.note}</p>}
      {med.unreminded && <p className="muted small">{t("unreminded")}</p>}
      {med.assume_taken && <p className="muted small">{t("assumedCard")}</p>}
      {med.intake && <p className="small">{med.intake}</p>}
      {med.needed && <p className="small">{med.needed}</p>}
      {med.effects.length > 0 && (
        <ul className="small">
          {med.effects.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      )}
      <div className="today-actions">
        {med.as_needed && (
          <button type="button" className="button-small" disabled={busy} onClick={() => act(med.uid, "needed")}>
            {t("takenNow")}
          </button>
        )}
        <Link className="button-secondary button-small" to={path} search={{ edit: med.uid }} hash="med-form">
          {t("change")}
        </Link>
        <details className="inline-details">
          <summary className="link-button">{t("moreActions")}</summary>
          <form
            className="plan-add"
            onSubmit={(event) => {
              event.preventDefault();
              act(med.uid, "effect", { text, strength }, () => setText("")); // emptied once it is saved
            }}
          >
            <p>
              <label htmlFor={`${id}-text`}>{t("sideEffect")}</label>
              <input
                type="text"
                id={`${id}-text`}
                maxLength={500}
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
            </p>
            <p>
              <label htmlFor={`${id}-strength`}>{t("howStrong")}</label>
              <select id={`${id}-strength`} value={strength} onChange={(event) => setStrength(event.target.value)}>
                {page.strengths.map((label, n) => (
                  <option key={label} value={n}>
                    {label}
                  </option>
                ))}
              </select>
            </p>
            <button type="submit" className="button-small" disabled={busy}>
              {t("note")}
            </button>
          </form>
          <button type="button" className="link-button" disabled={busy} onClick={() => act(med.uid, "stop")}>
            {t("noLonger")}
          </button>
        </details>
      </div>
    </article>
  );
}
