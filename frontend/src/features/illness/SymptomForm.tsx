// The symptoms of a day (ADR-0164): first the groups that bother the person, then a level from 0 to 3 for each
// symptom of those groups. Only symptoms with a level chosen are sent.
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { Segments } from "../../ui/Segments";
import type { Illness, SymptomsIn } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function SymptomForm({
  page,
  busy,
  onSave,
  onStop,
}: {
  page: Illness;
  busy: boolean;
  onSave: (body: SymptomsIn) => void;
  onStop: () => void; // leave changing an entry
}) {
  const id = useId();
  const [time, setTime] = useState(page.time); // any time of the day, as often as wanted (request, 2026-12-13
  const groupOf = (symptom: string) => page.groups.find((g) => g.symptoms.some((s) => s.key === symptom))?.key;
  const noted = Object.keys(page.entry.symptoms);
  const [chosen, setChosen] = useState<string[]>(
    noted.length ? [...new Set(noted.map(groupOf).filter((g): g is string => Boolean(g)))] : page.suggested,
  );
  const [levels, setLevels] = useState<Record<string, number>>(page.entry.symptoms);
  const [tests, setTests] = useState<string[]>(page.entry.tests);
  const [missing, setMissing] = useState(false);
  const levelOptions = page.levels.map((level) => ({ value: Number(level.key), label: level.label }));
  const toggle = (group: string, on: boolean) =>
    setChosen((before) => (on ? [...before, group] : before.filter((g) => g !== group)));
  return (
    <form
      className="plan-add"
      onSubmit={(event) => {
        event.preventDefault();
        const symptoms = Object.fromEntries(
          Object.entries(levels).filter(([key]) => chosen.includes(groupOf(key) ?? "")),
        );
        if (!Object.keys(symptoms).length && !tests.length) {
          setMissing(true);
          return;
        }
        setMissing(false);
        onSave({ day: page.day, time, entry: page.editing, symptoms, tests });
      }}
    >
      {page.editing && <p className="callout">{t("changing")}</p>}
      <p>
        <label htmlFor={`${id}-time`}>{t("symptomTime")}</label>
        <input type="time" id={`${id}-time`} value={time} onChange={(event) => setTime(event.target.value)} />
      </p>
      <fieldset className="choice-row">
        <legend>{t("whatBothers")}</legend>
        {page.groups.map((group) => (
          <label key={group.key} className="inline-label">
            <input
              type="checkbox"
              checked={chosen.includes(group.key)}
              onChange={(event) => toggle(group.key, event.target.checked)}
            />{" "}
            {group.label}{" "}
          </label>
        ))}
      </fieldset>
      {page.groups
        .filter((group) => chosen.includes(group.key))
        .map((group) => (
          <section key={group.key} className="symptom-group" aria-label={group.label}>
            <h3>{group.label}</h3>
            {group.symptoms.map((symptom) => (
              <Segments
                key={symptom.key}
                legend={symptom.label}
                name={`${id}-${symptom.key}`}
                options={levelOptions}
                value={levels[symptom.key] ?? null}
                onChange={(n) => setLevels((before) => ({ ...before, [symptom.key]: n }))}
              />
            ))}
          </section>
        ))}
      <details>
        <summary>{t("tests")}</summary>
        <fieldset className="choice-row">
          <legend className="visually-hidden">{t("tests")}</legend>
          {page.tests.map((test) => (
            <label key={test.key} className="inline-label">
              <input
                type="checkbox"
                checked={tests.includes(test.key)}
                onChange={(event) =>
                  setTests((before) =>
                    event.target.checked ? [...before, test.key] : before.filter((key) => key !== test.key),
                  )
                }
              />{" "}
              {test.label}{" "}
            </label>
          ))}
        </fieldset>
      </details>
      {missing && (
        <p className="note" role="alert">
          {t("chooseSymptom")}
        </p>
      )}
      <p>
        <button type="submit" disabled={busy}>
          {page.editing ? t("saveChange") : t("saveSymptoms")}
        </button>
        {page.editing && (
          <>
            {" "}
            <button type="button" className="button-secondary" onClick={onStop}>
              {t("stopChange")}
            </button>
          </>
        )}
      </p>
    </form>
  );
}
