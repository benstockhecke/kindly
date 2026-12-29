// A new self-experiment (ADR-0055, ADR-0062): what is tried, up to four values that should show it, when and for
// how long. A ready-made one fills the form and ticks its values; the person decides.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { type Outcome, Said } from "../../ui/Said";
import { GOALS_KEY, startTrial, type TrialsData } from "./api";
import { messages } from "./messages";
import { ConceptOptions, NotSaved } from "./parts";

const t = translator(messages);

export function NewTrial({ data, onSaved }: { data: TrialsData; onSaved: (outcome: Outcome) => void }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const id = useId();
  const preset = data.preset;
  const [title, setTitle] = useState(preset?.title ?? "");
  const [change, setChange] = useState(preset?.change ?? "");
  const [ticked, setTicked] = useState<string[]>(data.ticked);
  const [more, setMore] = useState(["", ""]);
  const [start, setStart] = useState(data.start);
  const [days, setDays] = useState(String(preset?.days ?? 14));
  const save = useMutation({
    mutationFn: () => startTrial({ title, change, outcomes: [...ticked, ...more].filter(Boolean), start, days }),
    onSuccess: async (outcome) => {
      if (!outcome.saved) return;
      onSaved(outcome); // the page says it: this form starts anew
      await client.invalidateQueries({ queryKey: GOALS_KEY });
      await navigate({ to: "/goals/experiments/", search: {} }); // the form starts anew, without the preset
    },
  });
  const another = (n: number) => (
    <p>
      <label htmlFor={`${id}-o${n}`}>
        {n === 0 && data.choices.common.length === 0 ? t("value") : t("anotherValue")}
      </label>
      <select
        id={`${id}-o${n}`}
        value={more[n]}
        onChange={(event) => setMore((before) => before.map((code, at) => (at === n ? event.target.value : code)))}
      >
        <option value="">{t("none")}</option>
        <ConceptOptions choices={data.choices} />
      </select>
    </p>
  );
  return (
    <details
      className="diary-card"
      id="new-experiment"
      open={data.experiments.length === 0 || preset !== null || undefined}
    >
      <summary>
        <span className="h2-like">{t("newTrial")}</span>
      </summary>
      {data.preset_goals.length > 0 && (
        <div className="preset-goals">
          <p className="muted small">{t("readyMade")}</p>
          {data.preset_goals.map((goal) => (
            <p key={goal.title} className="preset-line">
              <span className="preset-goal">{goal.title}</span>{" "}
              {goal.presets.map((choice) => (
                <span key={choice.key}>
                  <Link
                    className="chip"
                    to="/goals/experiments/"
                    search={{ preset: choice.key }}
                    hash="new-experiment"
                    activeOptions={{ exact: true, includeSearch: true }} // the chosen one is the current one
                  >
                    {choice.title}
                  </Link>{" "}
                </span>
              ))}
            </p>
          ))}
        </div>
      )}
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <p>
          <label htmlFor={`${id}-t`}>{t("whatTry")}</label>
          <input
            type="text"
            id={`${id}-t`}
            maxLength={200}
            required
            placeholder={t("whatTryExample")}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </p>
        <p>
          <label htmlFor={`${id}-c`}>{t("howExactly")}</label>
          <input
            type="text"
            id={`${id}-c`}
            maxLength={1000}
            value={change}
            onChange={(event) => setChange(event.target.value)}
          />
        </p>
        <fieldset className="outcome-pick">
          <legend>{t("whichValues")}</legend>
          {data.choices.common.length > 0 && (
            <div className="tag-choices">
              {data.choices.common.map((choice) => (
                <label key={choice.code} className="tag-choice" title={choice.name}>
                  <input
                    type="checkbox"
                    checked={ticked.includes(choice.code)}
                    onChange={(event) =>
                      setTicked((before) =>
                        event.target.checked ? [...before, choice.code] : before.filter((code) => code !== choice.code),
                      )
                    }
                  />{" "}
                  {choice.short}
                </label>
              ))}
            </div>
          )}
          {data.missing && <p className="muted small">{data.missing}</p>}
          <div className="outcome-more">
            {another(0)}
            {another(1)}
          </div>
          {data.choices.groups.length === 0 && !preset && <p className="muted">{t("noValues")}</p>}
        </fieldset>
        <div className="entry-grid">
          <p>
            <label htmlFor={`${id}-s`}>{t("start")}</label>
            <input type="date" id={`${id}-s`} value={start} onChange={(event) => setStart(event.target.value)} />
          </p>
          <p>
            <label htmlFor={`${id}-d`}>{t("days")}</label>
            <input
              type="number"
              id={`${id}-d`}
              min={7}
              max={90}
              value={days}
              onChange={(event) => setDays(event.target.value)}
            />
          </p>
        </div>
        {save.data && !save.data.saved && <Said outcome={save.data} />}
        <NotSaved failed={save.isError} />
        <button type="submit" disabled={save.isPending}>
          {t("startTrial")}
        </button>
      </form>
    </details>
  );
}
