// Entering a laboratory value from a report, or changing one: first which value (a search and the groups of a
// report, DR-08), then its form. The numbers go to the server as typed; it converts to one unit per quantity and
// says per field what is wrong. A change is a new record in place of the old one.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { LAB_KEY, type LabForm, type LabValues, labChoicesQuery, labFormQuery, saveLab, tell } from "./api";
import { messages } from "./messages";
import { NotSaved, State } from "./Shared";

// a way back is not "the current page" for assistive technology just because its address begins the same
const EXACT = { exact: true };

const t = translator(messages);
type Target = { concept: string } | { record: number };

function Back() {
  return (
    <p className="back-link">
      <Link to="/values/lab/" activeOptions={EXACT}>
        ← {t("lab")}
      </Link>
    </p>
  );
}

function Choose({ onChoose }: { onChoose: (code: string) => void }) {
  const query = useQuery(labChoicesQuery());
  const [search, setSearch] = useState("");
  usePage(t("enterValue"));
  const wanted = search.trim().toLowerCase();
  const groups = (query.data?.groups ?? [])
    .map((group) => ({
      ...group,
      concepts: group.concepts.filter((c) => !wanted || `${c.name} ${c.code}`.toLowerCase().includes(wanted)),
    }))
    .filter((group) => group.concepts.length > 0);
  return (
    <>
      <Back />
      <h1>{t("whichValue")}</h1>
      <p>
        <label htmlFor="lab-search">{t("findValue")}</label>{" "}
        <input
          type="search"
          id="lab-search"
          autoComplete="off"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </p>
      <State query={query} />
      {groups.map((group) => (
        <section key={group.name} className="lab-group">
          <h2>{group.name}</h2>
          <ul className="lab-choices">
            {group.concepts.map((concept) => (
              <li key={concept.code}>
                <button type="button" className="link-button" onClick={() => onChoose(concept.code)}>
                  {concept.name}
                </button>{" "}
                {concept.unit && <small className="muted">{concept.unit}</small>}
              </li>
            ))}
          </ul>
        </section>
      ))}
      {query.data && groups.length === 0 && <p className="muted">{t("noMatch")}</p>}
      <p className="secondary-link">
        {t("valueMissing")}{" "}
        <button type="button" className="button-secondary button-small" onClick={() => onChoose("own")}>
          {t("ownValue")}
        </button>
      </p>
    </>
  );
}

const FIELDS: [key: keyof LabValues, label: Parameters<typeof t>[0], type: string][] = [
  ["value", "fValue", "text"],
  ["unit", "fUnit", "select"],
  ["sampled_on", "fSampledOn", "date"],
  ["sampled_time", "fSampledTime", "time"],
  ["reference_low", "fReferenceLow", "text"],
  ["reference_high", "fReferenceHigh", "text"],
  ["lab", "fLab", "plain"],
  ["note", "fNote", "note"],
];

/** A value entered once (request, 2026-12-17: its name first, its unit typed, not chosen. */
function fieldsOf(form: LabForm): typeof FIELDS {
  if (!form.own) return FIELDS;
  return [
    ["name", "fName", "plain"],
    ...FIELDS.map(([key, label, type]): (typeof FIELDS)[number] => [key, label, key === "unit" ? "plain" : type]),
  ];
}

function Form({ form, target }: { form: LabForm; target: Target }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const id = useId();
  const [values, setValues] = useState<LabValues>(form.values);
  usePage(form.name);
  const save = useMutation({
    mutationFn: () => saveLab(target, values),
    onSuccess: async (outcome) => {
      if (!outcome.saved) return;
      tell(outcome);
      await client.invalidateQueries({ queryKey: LAB_KEY });
      await navigate({ to: "/values/lab/" });
    },
  });
  const errors = save.data?.errors ?? {};
  const set = (key: keyof LabValues, value: string) => setValues((before) => ({ ...before, [key]: value }));
  return (
    <>
      <Back />
      <h1>{form.name}</h1>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        {(errors[""] ?? []).map((text) => (
          <p key={text} className="errorlist" role="alert">
            {text}
          </p>
        ))}
        {fieldsOf(form).map(([key, label, type]) => (
          <p key={key}>
            <label htmlFor={`${id}-${key}`}>{t(label)}</label>{" "}
            {type === "select" ? (
              <select id={`${id}-${key}`} value={values[key] ?? ""} onChange={(event) => set(key, event.target.value)}>
                {form.units.map((unit) => (
                  <option key={unit.value} value={unit.value}>
                    {unit.label}
                  </option>
                ))}
              </select>
            ) : type === "note" ? (
              <textarea
                id={`${id}-${key}`}
                rows={3}
                maxLength={1000}
                aria-invalid={errors[key] ? true : undefined}
                value={values[key] ?? ""}
                onChange={(event) => set(key, event.target.value)}
              />
            ) : (
              <input
                id={`${id}-${key}`}
                type={type === "plain" ? "text" : type}
                inputMode={type === "text" ? "decimal" : undefined}
                maxLength={type === "plain" ? 100 : undefined}
                autoComplete="off"
                aria-invalid={errors[key] ? true : undefined}
                value={values[key] ?? ""}
                onChange={(event) => set(key, event.target.value)}
              />
            )}{" "}
            {(errors[key] ?? []).map((text) => (
              <span key={text} className="errorlist" role="alert">
                {text}
              </span>
            ))}
          </p>
        ))}
        {form.stored_as && (
          <p>
            <small>{t("storedAs", { brand: boot().brand, unit: form.stored_as })}</small>
          </p>
        )}
        <NotSaved failed={save.isError} />
        <button type="submit" disabled={save.isPending}>
          {t("save")}
        </button>{" "}
        <Link to="/values/lab/" activeOptions={EXACT}>
          {t("cancel")}
        </Link>
      </form>
    </>
  );
}

function Loaded({ target }: { target: Target }) {
  const query = useQuery(labFormQuery(target));
  if (!query.data)
    return (
      <>
        <Back />
        <State query={query} />
      </>
    );
  return <Form form={query.data} target={target} />;
}

/** /values/lab/new/: which value, then its form; ?concept=<code> goes straight to the form. */
export function LabNewPage() {
  const [concept, setConcept] = useState(() => new URLSearchParams(window.location.search).get("concept"));
  return concept ? <Loaded key={concept} target={{ concept }} /> : <Choose onChoose={setConcept} />;
}

/** /values/lab/<id>/: one of the person's own values. */
export function LabEditPage({ record }: { record: number }) {
  return <Loaded key={record} target={{ record }} />;
}
