// One area of the manual entries: its values as fields (the body in groups: scales, tape measure, caliper), the
// day and an optional time. The numbers go to the server as typed ("81,4", "10.000"); what is wrong with one
// stands under its field, in the server's words.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { Said } from "../../ui/Said";
import { OWN_KEY, type OwnField, type OwnSection, saveOwn } from "./api";
import { messages } from "./messages";

const t = translator(messages);

interface SectionProps {
  section: OwnSection;
  today: string;
  profile: string;
  open: boolean;
}

export function Section({ section, today, profile, open }: SectionProps) {
  const client = useQueryClient();
  const id = useId();
  const [values, setValues] = useState<Record<string, string>>({});
  const [day, setDay] = useState(today);
  const [time, setTime] = useState("");
  const save = useMutation({
    mutationFn: () => saveOwn({ area: section.area, day, time, values }),
    onSuccess: (outcome) => {
      if (!outcome.saved) return;
      setValues({});
      return client.invalidateQueries({ queryKey: OWN_KEY });
    },
  });
  const errors = save.data?.errors ?? {};
  const brand = { brand: boot().brand };

  const wrong = (key: string) =>
    (errors[key] ?? []).map((text) => (
      <span key={text} className="errorlist" role="alert">
        {text}
      </span>
    ));
  const grid = (fields: OwnField[]) => (
    <div className="entry-grid">
      {fields.map((field) => (
        <p key={field.code}>
          <label htmlFor={`${id}-${field.code}`}>{field.label}</label>{" "}
          <input
            id={`${id}-${field.code}`}
            type="text"
            inputMode="decimal"
            autoComplete="off"
            aria-invalid={errors[field.code] ? true : undefined}
            value={values[field.code] ?? ""}
            onChange={(event) => setValues((before) => ({ ...before, [field.code]: event.target.value }))}
          />{" "}
          {wrong(field.code)}
        </p>
      ))}
    </div>
  );
  const missing = (what: string[], key: "tapeMissing" | "caliperMissing", hint: "tapeHint" | "caliperHint") => (
    <p className="hint">
      {what.length > 0 ? (
        <>
          {t(key, { ...brand, what: what.join(", ") })} <a href={profile}>{t("profile")}</a>
        </>
      ) : (
        t(hint, brand)
      )}
    </p>
  );

  return (
    <details className="entry-area" id={`area-${section.area}`} open={open || undefined}>
      <summary>
        <strong>{section.name}</strong> <span className="muted">{section.summary} …</span>
      </summary>
      <form
        className="entry-form"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        {wrong("")}
        {section.groups.map((group) =>
          group.key === "caliper" ? (
            <details key={group.key} className="entry-sub">
              <summary>{t("caliper")}</summary>
              {grid(group.fields)}
              {missing(section.missing_caliper, "caliperMissing", "caliperHint")}
            </details>
          ) : (
            <fieldset key={group.key}>
              <legend>{group.legend}</legend>
              {grid(group.fields)}
              {group.key === "tape" && missing(section.missing_tape, "tapeMissing", "tapeHint")}
            </fieldset>
          ),
        )}
        {section.fields.length > 0 && grid(section.fields)}
        <div className="own-when">
          <label htmlFor={`${id}-day`}>{t("date")}</label>{" "}
          <input
            id={`${id}-day`}
            type="date"
            value={day}
            max={today}
            onChange={(event) => setDay(event.target.value)}
          />{" "}
          {wrong("day")} <label htmlFor={`${id}-time`}>{t("time")}</label>{" "}
          <input id={`${id}-time`} type="time" value={time} onChange={(event) => setTime(event.target.value)} />
        </div>
        <Said outcome={save.data} />
        {save.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <button type="submit" disabled={save.isPending}>
          {t("save")}
        </button>
      </form>
    </details>
  );
}
