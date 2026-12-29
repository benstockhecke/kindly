// What the quick entry asks for (request, 2026-12-12: the long select was "unter Gesichtspunkten der usability
// problematisch"): a search, the frequent choices open, every other area folded; one choice, as radio buttons.
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { messages } from "./messages";

const t = translator(messages);

interface Choice {
  value: string;
  label: string;
}
interface Group {
  label: string;
  choices: Choice[];
}

export function EntryChooser({
  groups,
  value,
  onChange,
}: {
  groups: readonly Group[];
  value: string | undefined;
  onChange: (value: string) => void;
}) {
  const id = useId();
  const [search, setSearch] = useState("");
  const words = search.trim().toLowerCase();
  const radio = (choice: Choice) => (
    <label key={choice.value} className="entry-choice">
      <input
        type="radio"
        name={`${id}-entry`}
        value={choice.value}
        checked={value === choice.value}
        onChange={() => onChange(choice.value)}
      />{" "}
      {choice.label}
    </label>
  );
  const search_ = (
    <>
      <label htmlFor={`${id}-search`} className="visually-hidden">
        {t("sSearchEntries")}
      </label>
      <input
        id={`${id}-search`}
        type="search"
        placeholder={t("sSearchEntries")}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
    </>
  );
  // the frequent ones first and the search below them: opening the dialog puts the focus on a choice, not into the
  // search (a tablet would open its keyboard at once). The search keeps its place while one types.
  const match = (g: Group) =>
    words ? { ...g, choices: g.choices.filter((c) => c.label.toLowerCase().includes(words)) } : g;
  const [frequent, ...areas] = groups.map(match);
  const found = [frequent, ...areas].some((g) => g && g.choices.length > 0);
  return (
    <fieldset className="entry-chooser">
      <legend>{t("sWhatToEnter")}</legend>
      {frequent && frequent.choices.length > 0 && (
        <div className="entry-group">
          <p className="entry-group-title">{frequent.label}</p>
          {frequent.choices.map(radio)}
        </div>
      )}
      {search_}
      {!found && <p className="muted small">{t("sNothingFound")}</p>}
      {areas
        .filter((group) => group.choices.length > 0)
        .map((group) =>
          words ? (
            <div key={group.label} className="entry-group">
              <p className="entry-group-title">{group.label}</p>
              {group.choices.map(radio)}
            </div>
          ) : (
            <details
              key={group.label}
              className="entry-group"
              open={group.choices.some((c) => c.value === value) || undefined}
            >
              <summary className="entry-group-title">
                {group.label} <span className="muted small">({group.choices.length})</span>
              </summary>
              {group.choices.map(radio)}
            </details>
          ),
        )}
    </fieldset>
  );
}
