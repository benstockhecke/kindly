// What the diary's pages share: the state of a query, one entry as it is read, words to tick, and the skills
// with "did they help?".
import type { UseQueryResult } from "@tanstack/react-query";
import { translator } from "../../app/i18n";
import type { Entry, WordGroup } from "./api";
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

/** Lines of a note, kept as the person wrote them. */
function Lines({ text }: { text: string }) {
  return text.split("\n").map((line, n) => (
    // biome-ignore lint/suspicious/noArrayIndexKey: lines of one text
    <span key={n}>
      {n > 0 && <br />}
      {line}
    </span>
  ));
}

/** One entry: the look back or a moment. Urges are shown plainly, and only when not zero. */
export function EntryItem({ entry, busy, onDelete }: { entry: Entry; busy: boolean; onDelete: (key: string) => void }) {
  const when = entry.review ? t("lookBack") : entry.time;
  return (
    <li className={entry.review ? "diary-entry diary-entry--review" : "diary-entry"}>
      <div className="diary-entry-head">
        <span className="diary-time">{when}</span>
        {entry.ratings.map((rating) => (
          <span key={rating.label} className={rating.quiet ? "diary-rating diary-rating--quiet" : "diary-rating"}>
            {rating.label} <strong>{rating.value}</strong>
          </span>
        ))}
        {entry.no_urges && <span className="diary-rating diary-rating--quiet">{t("noUrges")}</span>}
        <span className="inline-form diary-delete">
          <button
            type="button"
            className="link-button"
            aria-label={t("deleteNamed", { what: when })}
            disabled={busy}
            onClick={() => onDelete(entry.key)}
          >
            {t("delete")}
          </button>
        </span>
      </div>
      {entry.skills.length > 0 && (
        <p className="diary-tags">
          <span className="muted">{t("skillsUsed")}</span>
          {entry.skills.map((skill) => (
            <span key={skill} className="tag tag--skill">
              {skill}
            </span>
          ))}
          {entry.helped && <span className="muted"> · {entry.helped}</span>}
        </p>
      )}
      {(entry.emotions.length > 0 || entry.context.length > 0) && (
        <p className="diary-tags">
          {entry.emotions.map((word) => (
            <span key={word} className="tag">
              {word}
            </span>
          ))}
          {entry.context.map((word) => (
            <span key={word} className="tag tag--context">
              {word}
            </span>
          ))}
        </p>
      )}
      {entry.unreadable && <p className="muted">{t("unreadable")}</p>}
      {entry.answers.map((answer) => (
        <p key={answer.label} className="diary-note">
          <span className="muted">{answer.label}:</span> <Lines text={answer.value} />
        </p>
      ))}
      {entry.note && (
        <p className="diary-note">
          <Lines text={entry.note} />
        </p>
      )}
    </li>
  );
}

/** Words to tick, in groups (feelings, skills by zone). */
export function Words({
  groups,
  chosen,
  onChange,
  className,
}: {
  groups: WordGroup[];
  chosen: string[];
  onChange: (keys: string[]) => void;
  className: string;
}) {
  return (
    <div className={className}>
      {groups.map((group) => (
        <fieldset key={group.name}>
          <legend>{group.name}</legend>
          {group.words.map((word) => (
            <label key={word.key} className="tag-choice">
              <input
                type="checkbox"
                checked={chosen.includes(word.key)}
                onChange={(event) =>
                  onChange(event.target.checked ? [...chosen, word.key] : chosen.filter((key) => key !== word.key))
                }
              />{" "}
              {word.label}
            </label>
          ))}
        </fieldset>
      ))}
    </div>
  );
}

/** The person's skills by zone, and whether they helped. */
export function SkillsUsed({
  name,
  groups,
  chosen,
  helped,
  onChange,
}: {
  name: string;
  groups: WordGroup[];
  chosen: string[];
  helped: number | null;
  onChange: (chosen: string[], helped: number | null) => void;
}) {
  const answers: [number, string][] = [
    [0, t("no")],
    [1, t("somewhat")],
    [2, t("clearly")],
  ];
  return (
    <details className="diary-more" open={chosen.length > 0 || undefined}>
      <summary>{t("skills")}</summary>
      <Words className="skill-groups" groups={groups} chosen={chosen} onChange={(keys) => onChange(keys, helped)} />
      <p className="helped-row">
        <span>{t("didHelp")}</span>
        {answers.map(([value, label]) => (
          <label key={value}>
            {" "}
            <input
              type="radio"
              name={`${name}-helped`}
              checked={helped === value}
              onChange={() => onChange(chosen, value)}
            />{" "}
            {label}
          </label>
        ))}
      </p>
    </details>
  );
}
