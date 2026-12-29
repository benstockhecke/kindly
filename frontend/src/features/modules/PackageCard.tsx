// A package (ADR-0070): what it is for, its building blocks (each can be switched on its own), and switching the
// whole package on or off. Switching off asks first, in place, in the server's words (what goes, what stays).
import { useState } from "react";
import { translator } from "../../app/i18n";
import { Icon } from "../../ui/Icon";
import type { Chip, Package } from "./api";
import { messages } from "./messages";

const t = translator(messages);
export type Act = (values: Record<string, string | string[] | boolean>) => void;

/** Marks a module the person's sources fill (ADR-0082). */
export function Fed({ sources }: { sources: string[] }) {
  if (sources.length === 0) return null;
  const label = t("fromSources", { names: sources.join(", ") });
  return (
    <span className="fed-mark" title={label}>
      <Icon name="plug" />
      <span className="visually-hidden">{label}</span>
    </span>
  );
}

function Block({ chip, onToggle, busy }: { chip: Chip; onToggle: () => void; busy: boolean }) {
  return (
    <button
      type="button"
      className={chip.on ? "chip-toggle is-on" : "chip-toggle"}
      aria-pressed={chip.on}
      title={chip.on ? t("tapOff") : t("tapOn")}
      disabled={busy}
      onClick={onToggle}
    >
      {chip.on && <Icon name="check" />}
      {chip.name}
      <Fed sources={chip.sources} />
    </button>
  );
}

export function PackageCard({
  card,
  highlight,
  act,
  busy,
}: {
  card: Package;
  highlight: boolean;
  act: Act;
  busy: boolean;
}) {
  const [consent, setConsent] = useState(false);
  const [asking, setAsking] = useState(false);
  const classes = ["package-card", card.active ? "is-complete" : "", highlight ? "is-highlight" : ""]
    .filter(Boolean)
    .join(" ");
  return (
    <article className={classes} id={`p-${card.key}`}>
      <h3>
        <Icon name={card.icon} /> {card.name}
      </h3>
      <p className="muted small">{card.for_whom}</p>
      <p>{card.description}</p>
      <div className="chips-line">
        {card.modules.map((chip) => (
          <Block
            key={chip.key}
            chip={chip}
            busy={busy}
            onToggle={() => act({ action: "toggle", package: card.key, module: chip.key })}
          />
        ))}
      </div>
      {card.active && (
        <p className="small package-state">
          <Icon name="check" /> {t("switchedOn")}
          {!card.complete && ` · ${t("blocksOn", { n: card.count_on, m: card.count })}`}
        </p>
      )}
      <div className="package-actions">
        {!card.active && (
          <>
            {card.consent && (
              <p className="small">
                <label className="inline-label">
                  <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />{" "}
                  {t("readNote")}
                </label>
              </p>
            )}
            <button
              type="button"
              className="button-small"
              disabled={busy}
              onClick={() => act({ action: "package", package: card.key, consent })}
            >
              {t("switchOn")}: {card.name}
            </button>
          </>
        )}
        {card.active && !asking && (
          <button type="button" className="button-secondary button-small" onClick={() => setAsking(true)}>
            {t("switchOff")}: {card.name}
          </button>
        )}
        {card.active && asking && (
          <p className="small" role="alert">
            {card.question}{" "}
            <button
              type="button"
              className="button-small danger"
              disabled={busy}
              onClick={() => act({ action: "package_off", package: card.key })}
            >
              {t("yesOff")}
            </button>{" "}
            <button type="button" className="button-secondary button-small" onClick={() => setAsking(false)}>
              {t("cancel")}
            </button>
          </p>
        )}
      </div>
    </article>
  );
}
