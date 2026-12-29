// Quick entry (ADR-0040): weight and body fat, body fat from tape or caliper, a laboratory value, or one value.
// The server reads the numbers as typed ("1,5", "10.000") and says what is wrong with them.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { Said } from "../../ui/Said";
import { type BodyOf, START_KEY, saveEntry } from "./api";
import { IllnessQuickEntry } from "./IllnessQuickEntry";
import { messages } from "./messages";

const t = translator(messages);
const named = (field: { name: string; unit: string }) => (field.unit ? `${field.name} (${field.unit})` : field.name);

// ``once``: the assistant's widget asks for today's value (request, 2026-12-14: no date field, and ``board`` tells the
// server which block is done, so it goes with the next reading of the start page.
type Asked = { once?: boolean | undefined; board?: string | undefined };

export function QuickEntryWidget({ body, once, board }: { body: BodyOf<"quick_entry"> } & Asked) {
  // acute complaints: symptoms and temperature, with the page's own data (ADR-0164)
  if (body.entry === "illness") return <IllnessQuickEntry page="/ill/" fields={body.fields.map((f) => f.code)} />;
  return <ValuesQuickEntry body={body} once={once} board={board} />;
}

function ValuesQuickEntry({ body, once, board }: { body: BodyOf<"quick_entry"> } & Asked) {
  const client = useQueryClient();
  const [values, setValues] = useState<Record<string, string>>({});
  const [concept, setConcept] = useState("");
  const [day, setDay] = useState(body.today);
  const save = useMutation({
    mutationFn: saveEntry,
    onSuccess: (outcome) => {
      if (!outcome.saved) return;
      setValues({});
      void client.invalidateQueries({ queryKey: START_KEY }); // the value's widget shows the new value
    },
  });
  const lab = body.entry === "lab";
  const sent = board ? { board } : {}; // only from the assistant's widget
  const brand = { brand: boot().brand };
  const form = useId();
  const typed = (code: string) => (
    <input
      id={`${form}-${code}`}
      type="text"
      inputMode="decimal"
      autoComplete="off"
      required={lab}
      value={values[code] ?? ""}
      onChange={(event) => setValues((before) => ({ ...before, [code]: event.target.value }))}
    />
  );
  return (
    <form
      className="w-form"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(
          lab
            ? { entry: "lab", day, concept, value: values.lab ?? "", values: {}, ...sent }
            : { entry: body.entry, day, values, ...sent },
        );
      }}
    >
      {lab ? (
        <>
          <label>
            {t("labValue")}
            <select required value={concept} onChange={(event) => setConcept(event.target.value)}>
              <option value="">–</option>
              {body.labs.map((choice) => (
                <option key={choice.code} value={choice.code}>
                  {named(choice)}
                </option>
              ))}
            </select>
          </label>
          <label htmlFor={`${form}-lab`}>
            {t("value")} {typed("lab")}
          </label>
        </>
      ) : (
        <div className="w-form-row">
          {body.fields.map((field) => (
            <label key={field.code} htmlFor={`${form}-${field.code}`}>
              {named(field)} {typed(field.code)}
            </label>
          ))}
        </div>
      )}
      {(body.entry === "tape" || body.entry === "caliper") && (
        <p className="w-note">
          {body.missing.length > 0 ? (
            <>
              {t("profileLacks", { ...brand, what: body.missing.join(", ") })} <a href={body.profile}>{t("profile")}</a>
            </>
          ) : (
            t(body.entry === "tape" ? "navy" : "jacksonPollock", brand)
          )}
        </p>
      )}
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("saveFailed")}
        </p>
      )}
      <div className="w-form-row">
        {!once && (
          <label>
            {t("date")}{" "}
            <input type="date" value={day} max={body.today} onChange={(event) => setDay(event.target.value)} />
          </label>
        )}
        <button type="submit" disabled={save.isPending}>
          {t("save")}
        </button>
      </div>
    </form>
  );
}
