// How kindly writes into a service (ADR-0170): one form for every service, its fields named by the server
// (src/sources/write_settings.py).
import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { Said } from "../../ui/Said";
import { saveWriteSettings, type WriteSetting } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const brand = () => ({ brand: boot().brand });
type Outcome = Parameters<typeof Said>[0]["outcome"];

/** What kindly writes there and how (ADR-0170): one form for every service, its fields named by the server. */
export function WriteSettings({
  settings,
  source,
  onDone,
}: {
  settings: readonly WriteSetting[];
  source: string;
  onDone: (outcome: Outcome) => void;
}) {
  const [values, setValues] = useState(() => withParents(settings));
  const save = useMutation({ mutationFn: () => saveWriteSettings(source, values), onSuccess: onDone });
  const set = (key: string, value: Value) => setValues((before) => settled(settings, before, key, value));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };
  return (
    <section className="source" id="write-settings">
      <h2>{t("writeSettings", brand())}</h2>
      <form className="w-form" onSubmit={submit}>
        {settings.map((s) => {
          const id = `write-${s.key}`;
          const value = values[s.key];
          if (s.kind === "multi") {
            const ticked = Array.isArray(value) ? value : [];
            return (
              <fieldset key={s.key} className="entry-chooser">
                <legend>{s.label}</legend>
                {s.choices.length === 0 && <p className="muted small">{t("nothingListedYet")}</p>}
                {s.choices.map((c) => (
                  <label key={c.value} className="entry-choice">
                    <input
                      type="checkbox"
                      checked={ticked.includes(c.value)}
                      onChange={() =>
                        set(
                          s.key,
                          ticked.includes(c.value) ? ticked.filter((v) => v !== c.value) : [...ticked, c.value],
                        )
                      }
                    />{" "}
                    {c.label}
                  </label>
                ))}
                {s.help && <p className="muted small">{s.help}</p>}
              </fieldset>
            );
          }
          return (
            <p key={s.key}>
              {s.kind === "check" ? (
                <>
                  <input
                    id={id}
                    type="checkbox"
                    checked={value === true}
                    onChange={(e) => set(s.key, e.target.checked)}
                  />{" "}
                  <label htmlFor={id}>{s.label}</label>
                </>
              ) : (
                <>
                  <label htmlFor={id}>{s.label}</label>{" "}
                  {s.kind === "choice" ? (
                    <select id={id} value={String(value)} onChange={(e) => set(s.key, e.target.value)}>
                      {offered(s, values).map((c) => (
                        <option key={c.value} value={c.value}>
                          {c.label}
                        </option>
                      ))}
                    </select>
                  ) : s.kind === "note" ? (
                    <textarea
                      id={id}
                      rows={4}
                      value={String(value)}
                      maxLength={1000}
                      onChange={(e) => set(s.key, e.target.value)}
                    />
                  ) : (
                    <input
                      id={id}
                      type={s.kind === "time" ? "time" : "text"}
                      value={String(value)}
                      maxLength={s.kind === "text" ? 200 : 40}
                      onChange={(e) => set(s.key, e.target.value)}
                    />
                  )}
                </>
              )}
              {s.help && <span className="muted small"> {s.help}</span>}
            </p>
          );
        })}
        <p>
          <button type="submit" className="button-small" disabled={save.isPending}>
            {t("save")}
          </button>
        </p>
      </form>
    </section>
  );
}

type Value = string | boolean | string[];
type Values = Record<string, Value>;

/** The choices under what is chosen in the field above (workspace, space, folder, list; project, section). */
export function offered(setting: WriteSetting, values: Values) {
  if (!setting.parent) return setting.choices;
  return setting.choices.filter((c) => c.parent === "" || c.parent === values[setting.parent]);
}

/** The values at first: a field above that is not stored yet follows the choice below it (the list chosen
 * before gives its folder, space and workspace). A choice field whose value is not offered takes the first
 * choice offered, as its menu shows it: otherwise the fields below would filter by an empty value and offer
 * nothing (request, 2026-12-17: ClickUp's spaces and folders could not be chosen). */
export function withParents(settings: readonly WriteSetting[]): Values {
  const values: Values = Object.fromEntries(settings.map((s) => [s.key, s.value]));
  for (const s of [...settings].reverse()) {
    const chosen = s.parent ? s.choices.find((c) => c.value === values[s.key] && c.value !== "") : undefined;
    if (s.parent && chosen?.parent) values[s.parent] = chosen.parent;
  }
  for (const s of settings) {
    // several ticks (Outlook's calendars) are a list, never one of the choices: kept as they are (request, 2026-12-17:
    // "wenn ich das Menü erneut aufrufe sind die Haken in den Boxen nicht mehr da")
    if (s.choices.length === 0 || s.kind === "multi") continue;
    const choices = offered(s, values);
    if (!choices.some((c) => c.value === values[s.key])) {
      values[s.key] = choices.find((c) => c.value !== "")?.value ?? choices[0]?.value ?? "";
    }
  }
  return values;
}

/** One field changed: what hangs below it takes the first choice still offered. */
export function settled(settings: readonly WriteSetting[], before: Values, key: string, value: Value): Values {
  const values: Values = { ...before, [key]: value };
  const changed = new Set([key]);
  for (const s of settings) {
    if (!s.parent || !changed.has(s.parent) || s.kind === "multi") continue;
    const choices = offered(s, values);
    if (!choices.some((c) => c.value === values[s.key])) {
      values[s.key] = choices.find((c) => c.value !== "")?.value ?? choices[0]?.value ?? "";
    }
    changed.add(s.key);
  }
  return values;
}
