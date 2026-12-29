// A form of the server, shown by the app (core/formdesc.py): the server says which fields there are, what they
// are called, what may be chosen and what is wrong; the app shows them and sends back the values. It never
// validates itself. A page lays the fields out as it likes: `Field` for one, `values`/`change` for what is in them.
import { useId, useState } from "react";

export interface FieldShape {
  name: string;
  label: string;
  kind: string; // "text", "email", "number", "date", "password", "textarea", "checkbox", "radio", "select", "checks", "file", "hidden"
  required: boolean;
  help: string;
  choices: { value: string; label: string }[];
  value: string;
  values: string[];
  errors: string[];
  max_length?: number | null;
}
export type FormValue = string | boolean | string[];
export type FormValues = Record<string, FormValue>;

/** What stands in the fields as the server described them. */
export function startValues(fields: FieldShape[]): FormValues {
  return Object.fromEntries(
    fields
      .filter((field) => field.kind !== "file")
      .map((field): [string, FormValue] => [
        field.name,
        field.kind === "checks" ? field.values : field.kind === "checkbox" ? field.value === "on" : field.value,
      ]),
  );
}

/** The values of a form, started from its description. */
export function useFormValues(fields: FieldShape[]) {
  const [values, setValues] = useState<FormValues>(() => startValues(fields));
  const change = (name: string, value: FormValue) => setValues((before) => ({ ...before, [name]: value }));
  return { values, change, setValues };
}

function Errors({ id, errors }: { id: string; errors: string[] }) {
  if (errors.length === 0) return null;
  return (
    <ul className="errorlist" id={id}>
      {errors.map((error) => (
        <li key={error}>{error}</li>
      ))}
    </ul>
  );
}

/** One field with its label, help and errors, as its kind asks. */
export function Field({
  field,
  value,
  onChange,
  legend = true,
}: {
  field: FieldShape;
  value: FormValue | undefined;
  onChange: (value: FormValue) => void;
  legend?: boolean;
}) {
  const id = useId();
  const described =
    [field.help ? `${id}-help` : "", field.errors.length ? `${id}-errors` : ""].filter(Boolean).join(" ") || undefined;
  const invalid = field.errors.length > 0 || undefined;
  const help = field.help && (
    <span className="helptext" id={`${id}-help`}>
      {field.help}
    </span>
  );
  const errors = <Errors id={`${id}-errors`} errors={field.errors} />;
  const text = typeof value === "string" ? value : "";
  if (field.kind === "hidden") return null;
  if (field.kind === "checkbox")
    return (
      <p>
        {errors}
        <input
          id={id}
          type="checkbox"
          checked={value === true}
          aria-describedby={described}
          aria-invalid={invalid}
          onChange={(event) => onChange(event.target.checked)}
        />{" "}
        <label htmlFor={id} className="inline-label">
          {field.label}
        </label>{" "}
        {help}
      </p>
    );
  if (field.kind === "radio" || field.kind === "checks") {
    const ticked = Array.isArray(value) ? value : [];
    const choices = (
      <>
        {errors}
        <div>
          {field.choices.map((choice) =>
            field.kind === "radio" ? (
              <div key={choice.value}>
                <label>
                  <input
                    type="radio"
                    name={`${id}-${field.name}`}
                    checked={text === choice.value}
                    required={field.required}
                    onChange={() => onChange(choice.value)}
                  />{" "}
                  {choice.label}
                </label>
              </div>
            ) : (
              <div key={choice.value}>
                <label>
                  <input
                    type="checkbox"
                    checked={ticked.includes(choice.value)}
                    onChange={(event) =>
                      onChange(
                        event.target.checked
                          ? [...ticked, choice.value]
                          : ticked.filter((other) => other !== choice.value),
                      )
                    }
                  />{" "}
                  {choice.label}
                </label>
              </div>
            ),
          )}
        </div>
        {help}
      </>
    );
    // without a legend the page names the group itself, next to it
    return legend ? (
      <fieldset aria-describedby={described}>
        <legend>{field.label}</legend>
        {choices}
      </fieldset>
    ) : (
      // biome-ignore lint/a11y/useSemanticElements: a group named by the page's own heading line, not a second frame
      <div role="group" aria-label={field.label} aria-describedby={described}>
        {choices}
      </div>
    );
  }
  const shared = { id, required: field.required, "aria-describedby": described, "aria-invalid": invalid };
  return (
    <p>
      <label htmlFor={id}>{field.label}</label>{" "}
      {field.kind === "select" ? (
        <select {...shared} value={text} onChange={(event) => onChange(event.target.value)}>
          {field.choices.map((choice) => (
            <option key={choice.value} value={choice.value}>
              {choice.label}
            </option>
          ))}
        </select>
      ) : field.kind === "textarea" ? (
        <textarea
          {...shared}
          value={text}
          maxLength={field.max_length ?? undefined}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : (
        <input
          {...shared}
          type={field.kind === "number" ? "text" : field.kind}
          inputMode={field.kind === "number" ? "decimal" : undefined}
          value={text}
          maxLength={field.max_length ?? undefined}
          onChange={(event) => onChange(event.target.value)}
        />
      )}{" "}
      {help} {errors}
    </p>
  );
}
