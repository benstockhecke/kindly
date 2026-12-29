// The form for a medication or supplement: a new one, or one of the person's to change. Name, strength, dose,
// reason and note are free text the server encrypts; the photo of the package goes as a file.
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { type Refusal, useRefused } from "../../ui/Refused";
import type { Editing, Kind, MedIn, MedsData } from "./api";
import { messages } from "./messages";
import { ProductScan } from "./ProductScan";

const t = translator(messages);
const SLOTS = 3;
const inputOf = (field: string) => (field === "times" ? "time-0" : field);

export interface Saving {
  body: MedIn;
  file: File | null;
  removePhoto: boolean;
}

export function MedForm({
  page,
  editing,
  kind,
  busy,
  onSave,
  onCancel,
  onDelete,
  onArchive,
  wrong = null,
}: {
  page: MedsData;
  editing: Editing | null;
  kind: Kind;
  busy: boolean;
  onSave: (saving: Saving) => void;
  onCancel: () => void;
  onDelete: () => void;
  /** Into the archive ("stop") or back out of it ("resume"): the entries stay (request, 2026-12-17. */
  onArchive?: (action: "stop" | "resume") => void;
  wrong?: Refusal | null;
}) {
  const id = useId();
  // the field the server refused: marked, its reason beside it, the cursor there ("times": the first time)
  const { mark: invalid, reason: problem } = useRefused(wrong, id, inputOf);
  const [values, setValues] = useState<MedIn>({
    name: editing && editing.name !== "–" ? editing.name : "",
    active: editing?.active ?? "",
    strength: editing?.strength ?? "",
    dose: editing?.dose ?? "",
    reason: editing?.reason ?? "",
    note: editing?.note ?? "",
    form: editing?.form ?? page.forms[0]?.key ?? "other",
    times: [
      ...(editing?.times ?? []),
      ...Array.from({ length: Math.max(0, SLOTS - (editing?.times.length ?? 0)) }, () => ""),
    ],
    as_needed: editing?.as_needed ?? false,
    start: editing?.start ?? "",
    end: editing?.end ?? "",
    by_email: editing?.by_email ?? false,
    kind: editing?.kind ?? kind,
    remind: editing ? editing.remind : kind === "medication",
    assume_taken: editing?.assume_taken ?? false,
  });
  const [file, setFile] = useState<File | null>(null);
  const [removePhoto, setRemovePhoto] = useState(false);
  const set = <K extends keyof MedIn>(key: K, value: MedIn[K]) => setValues((before) => ({ ...before, [key]: value }));
  const text = (
    key: "name" | "active" | "strength" | "dose" | "reason" | "note",
    label: string,
    max: number,
    hint?: string,
    required = false,
  ) => (
    <p>
      <label htmlFor={`${id}-${key}`}>{label}</label>
      <input
        type="text"
        id={`${id}-${key}`}
        maxLength={max}
        required={required}
        placeholder={hint}
        value={values[key]}
        onChange={(event) => set(key, event.target.value)}
        {...invalid(key)}
      />
      {problem(key)}
    </p>
  );
  const check = (key: "as_needed" | "remind" | "by_email" | "assume_taken", label: string, hint?: string) => (
    <p>
      <input
        type="checkbox"
        id={`${id}-${key}`}
        checked={values[key]}
        onChange={(event) => set(key, event.target.checked)}
      />{" "}
      <label htmlFor={`${id}-${key}`} className="inline-label">
        {label}
      </label>
      {hint && (
        <>
          <br />
          <span className="muted small">{hint}</span>
        </>
      )}
    </p>
  );
  return (
    <form
      className="plan-add"
      onSubmit={(event) => {
        event.preventDefault();
        onSave({ body: { ...values, times: values.times.filter(Boolean) }, file, removePhoto });
      }}
    >
      {editing && (
        <fieldset className="segmented">
          <legend>{t("kind")}</legend>
          {page.kinds.map((choice) => (
            <label key={choice.key}>
              <input
                type="radio"
                name={`${id}-kind`}
                checked={values.kind === choice.key}
                onChange={() => set("kind", choice.key)}
              />
              <span>{choice.label}</span>
            </label>
          ))}
        </fieldset>
      )}
      <ProductScan
        onPhoto={(photo) => setFile((before) => before ?? photo)}
        onName={(name) => set("name", name)}
        onFound={(product) =>
          setValues((before) => ({
            ...before,
            name: product.name || before.name,
            strength: product.strength || before.strength,
            active: product.active || before.active,
            form: product.form || before.form,
          }))
        }
      />
      <div className="entry-grid">
        {text("name", t("name"), 120, t("nameHint"), true)}
        {text("active", t("active"), 120, t("activeHint"))}
        {text("strength", t("strength"), 60, t("strengthHint"))}
        {text("dose", t("dose"), 60, t("doseHint"))}
        <p>
          <label htmlFor={`${id}-form`}>{t("form")}</label>
          <select id={`${id}-form`} value={values.form} onChange={(event) => set("form", event.target.value)}>
            {page.forms.map((choice) => (
              <option key={choice.key} value={choice.key}>
                {choice.label}
              </option>
            ))}
          </select>
        </p>
      </div>
      <div className="photo-field">
        {editing?.photo && <img src={editing.photo} alt={t("photoOf")} className="package-thumb" />}
        <p>
          <label htmlFor={`${id}-photo`}>{editing?.photo ? t("replacePhoto") : t("photo")}</label>
          <input
            type="file"
            id={`${id}-photo`}
            accept="image/jpeg,image/png"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <span className="muted small">{t("photoHint")}</span>
          {editing?.photo && (
            <>
              <br />
              <input
                type="checkbox"
                id={`${id}-photo-rm`}
                checked={removePhoto}
                onChange={(event) => setRemovePhoto(event.target.checked)}
              />{" "}
              <label htmlFor={`${id}-photo-rm`} className="inline-label">
                {t("removePhoto")}
              </label>
            </>
          )}
        </p>
      </div>
      <p>
        <label htmlFor={`${id}-time-0`}>{t("times")}</label>
        <span className="time-span">
          {values.times.map((time, n) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: the fields are their places, not what is in them
            <span key={`${id}-time-${n}`}>
              <input
                type="time"
                id={`${id}-time-${n}`}
                aria-label={t("time")}
                {...(n === 0 ? invalid("times") : {})}
                value={time}
                onChange={(event) =>
                  set(
                    "times",
                    values.times.map((old, at) => (at === n ? event.target.value : old)),
                  )
                }
              />{" "}
            </span>
          ))}
        </span>
        {problem("times")}
      </p>
      {check("as_needed", t("asNeeded"))}
      {check("remind", t("remind"))}
      {!values.as_needed && check("assume_taken", t("assumeTaken"), t("assumeTakenHint"))}
      <details
        className="more-fields"
        open={
          Boolean(editing && (editing.reason || editing.start || editing.end || editing.note || editing.by_email)) ||
          undefined
        }
      >
        <summary>{t("more")}</summary>
        <div className="entry-grid">
          {text("reason", t("reason"), 120)}
          <p>
            <label htmlFor={`${id}-start`}>{t("since")}</label>
            <input
              type="date"
              id={`${id}-start`}
              value={values.start}
              onChange={(event) => set("start", event.target.value)}
            />
          </p>
          <p>
            <label htmlFor={`${id}-end`}>{t("until")}</label>
            <input
              type="date"
              id={`${id}-end`}
              value={values.end}
              onChange={(event) => set("end", event.target.value)}
              {...invalid("end")}
            />
            {problem("end")}
          </p>
        </div>
        {text("note", t("note"), 300, t("noteHint"))}
        {check("by_email", t("byEmail"))}
      </details>
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>{" "}
      {editing && (
        <>
          <button type="button" className="button-secondary" onClick={onCancel}>
            {t("cancel")}
          </button>{" "}
          {onArchive && (
            <>
              <button
                type="button"
                className="button-secondary"
                disabled={busy}
                onClick={() => onArchive(editing.end ? "resume" : "stop")}
              >
                {editing.end ? t("takeAgain") : t("toArchive")}
              </button>{" "}
            </>
          )}
          <button type="button" className="link-button" disabled={busy} onClick={onDelete}>
            {t("deleteAll")}
          </button>
        </>
      )}
    </form>
  );
}
