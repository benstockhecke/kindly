// What both pages share: the state of a query, the values to choose from, and how a self-experiment is headed.
import type { UseQueryResult } from "@tanstack/react-query";
import { translator } from "../../app/i18n";
import type { Choices, Trial } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function State({ query }: { query: UseQueryResult<unknown> }) {
  if (query.isError)
    return (
      <p className="callout callout--problem" role="alert">
        {t("failed")}{" "}
        <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
          {t("retry")}
        </button>
      </p>
    );
  return query.isPending && !query.data ? <p className="muted">{t("loading")}</p> : null;
}

/** All values the person recorded lately, by area (one long list is not usable; request, 2026-12-04. */
export function ConceptOptions({ choices }: { choices: Choices }) {
  return choices.groups.map((group) => (
    <optgroup key={group.label} label={group.label}>
      {group.items.map((item) => (
        <option key={item.code} value={item.code}>
          {item.name}
        </option>
      ))}
    </optgroup>
  ));
}

/** What was changed, and when: "kein Kaffee · 03.12.2026–16.12.2026 · Tag 3 von 14". */
export function TrialWhen({ trial }: { trial: Trial }) {
  return (
    <p className="muted small">
      {trial.change && `${trial.change} · `}
      {trial.when}
    </p>
  );
}

export function NotSaved({ failed }: { failed: boolean }) {
  return failed ? (
    <p className="note" role="alert">
      {t("notSaved")}
    </p>
  ) : null;
}
