// What a share covers, in the form of a new share and in the form that changes one: the areas, the finer choice
// of single values, what is seen of them, and (with an account only) documents and what the other side may do.
// The fields are the server's (core/formdesc.py); nothing is ticked that the server did not tick.
import { translator } from "../../app/i18n";
import { Icon } from "../../ui/Icon";
import { Field, type FieldShape, type FormValue, type FormValues } from "../../ui/ServerForm";
import type { Scope } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export const limitOf = (area: string) => `limit_${area}`;
export const valuesOf = (area: string) => `value_${area}`;

/** The finer choice as the server described it: which areas are limited, and to which values. */
export function scopeValues(scope: Scope[]): FormValues {
  return Object.fromEntries(
    scope.flatMap((area): [string, FormValue][] => [
      [limitOf(area.key), area.limited],
      [valuesOf(area.key), area.values.filter((value) => value.checked).map((value) => value.code)],
    ]),
  );
}

interface Props {
  fields: Map<string, FieldShape>;
  values: FormValues;
  change: (name: string, value: FormValue) => void;
}

/** One field of the form by its name, when the form has it for this account and relation. */
export function Named({ name, fields, values, change }: Props & { name: string }) {
  const field = fields.get(name);
  return field ? <Field field={field} value={values[name]} onChange={(value) => change(name, value)} /> : null;
}

function Permission({ name, fields, values, change }: Props & { name: string }) {
  const field = fields.get(name);
  if (!field) return null;
  const id = `id_${name}`;
  return (
    <>
      <label className={name === "proxy" ? "module-row module-row--weighty" : "module-row"} htmlFor={id}>
        <input
          id={id}
          type="checkbox"
          checked={values[name] === true}
          onChange={(event) => change(name, event.target.checked)}
        />
        <span>
          <strong>{field.label}</strong>
          <br />
          <span className="muted small">{field.help}</span>
        </span>
      </label>
      {name === "proxy" && (
        <p className="small callout callout--problem share-proxy-warning">
          <Icon name="triangle-alert" /> {t("proxyWarning")}
        </p>
      )}
      {field.errors.length > 0 && (
        <ul className="errorlist">
          {field.errors.map((error) => (
            <li key={error}>{error}</li>
          ))}
        </ul>
      )}
    </>
  );
}

export function ScopeChoice({ scope, values, change }: { scope: Scope[] } & Omit<Props, "fields">) {
  const limited = (area: Scope) => values[limitOf(area.key)] === true;
  const ticked = (area: Scope) => {
    const found = values[valuesOf(area.key)];
    return Array.isArray(found) ? found : [];
  };
  return (
    <details className="scope" open={scope.some((area) => area.limited) || undefined}>
      <summary>{t("fineTune")}</summary>
      <p className="muted small">{t("fineTuneNote")}</p>
      {scope.map((area) => (
        <fieldset key={area.key} className="scope-area">
          <legend>
            <label>
              <input
                type="checkbox"
                checked={limited(area)}
                onChange={(event) => change(limitOf(area.key), event.target.checked)}
              />{" "}
              {t("onlyTicked", { area: area.label })}
            </label>
          </legend>
          <div className="scope-values">
            {area.values.map((value) => (
              <label key={value.code} className="check">
                <input
                  type="checkbox"
                  checked={ticked(area).includes(value.code)}
                  onChange={(event) =>
                    change(
                      valuesOf(area.key),
                      event.target.checked
                        ? [...ticked(area), value.code]
                        : ticked(area).filter((code) => code !== value.code),
                    )
                  }
                />{" "}
                {value.name}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
    </details>
  );
}

/** Documents and permissions: only with an account, never by link (ADR-0044, ADR-0046). */
export function AccountOnly(props: Props) {
  const kinds = props.fields.get("document_categories");
  const single = props.fields.get("documents");
  const some = (field: FieldShape | undefined) => Boolean(field && field.choices.length > 0);
  return (
    <>
      {(some(kinds) || some(single)) && (
        <fieldset className="share-documents">
          <legend>{t("documents")}</legend>
          <p className="hint">{t("documentsNote")}</p>
          <div className="entry-grid">
            {kinds && (
              <div>
                <p className="muted">{kinds.label}</p>
                <Field
                  field={kinds}
                  value={props.values.document_categories}
                  onChange={(value) => props.change("document_categories", value)}
                  legend={false}
                />
              </div>
            )}
            {single && some(single) && (
              <div>
                <p className="muted">{single.label}</p>
                <Field
                  field={single}
                  value={props.values.documents}
                  onChange={(value) => props.change("documents", value)}
                  legend={false}
                />
              </div>
            )}
          </div>
        </fieldset>
      )}
      {/* each box right next to its own text (UXP-04): the two were easy to mix up, and one of them gives everything */}
      <fieldset className="share-permissions">
        <legend>{t("mayDo")}</legend>
        <Permission {...props} name="suggest_plan" />
        <Permission {...props} name="proxy" />
      </fieldset>
    </>
  );
}

export function FormErrors({ errors }: { errors: string[] }) {
  if (errors.length === 0) return null;
  return (
    <ul className="errorlist" role="alert">
      {errors.map((error) => (
        <li key={error}>{error}</li>
      ))}
    </ul>
  );
}
