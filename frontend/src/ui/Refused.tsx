// A form the server refused (core/said.py: refuse): what was typed stays, the field the refusal is about is marked,
// its reason stands beside it, and the cursor goes there (request, 2026-12-13: "in welchem Feld dieser liegt";
// "das sollte in allen Bereichen so sein"). A form starts anew only after its save was accepted.
import { useEffect } from "react";
import type { Outcome } from "./Said";

export interface Refusal {
  field: string;
  text: string;
}

/** The first refusal of an answer that names its field; null when it was saved or names none. */
export function refusal(outcome: Pick<Outcome, "said"> | undefined | null): Refusal | null {
  const found = outcome?.said.find((said) => said.level === "error" && said.field);
  return found?.field ? { field: found.field, text: found.text } : null;
}

/** For each field of a form: its input's id is `${prefix}-${field}`. Marks it and moves the cursor there. */
export function useRefused(refused: Refusal | null, prefix: string, idOf: (field: string) => string = (f) => f) {
  const field = refused?.field ?? "";
  const text = refused?.text ?? ""; // a new refusal of the same field moves the cursor there again
  // biome-ignore lint/correctness/useExhaustiveDependencies: once per refusal; idOf may be a new function each render
  useEffect(() => {
    if (!field) return;
    const input = document.getElementById(`${prefix}-${idOf(field)}`);
    input?.closest("details")?.setAttribute("open", "");
    input?.focus();
  }, [field, text, prefix]);
  const id = `${prefix}-refused`;
  return {
    /** aria-invalid and the reason, for the input of ``field``. */
    mark: (field: string) =>
      refused?.field === field ? { "aria-invalid": true as const, "aria-describedby": id } : {},
    /** The reason, below the field it is about. */
    reason: (field: string) =>
      refused?.field === field ? (
        <span id={id} className="field-error" role="alert">
          {refused.text}
        </span>
      ) : null,
  };
}
