// Acute complaints as a quick entry (request, 2026-12-12: "dort keine Symptome"): every symptom a button; a tap makes
// it stronger (none, mild, moderate, strong, none), like the muscle soreness map; and the temperature. It reads and
// writes the page of acute complaints (ADR-0164), so both always show the same.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { Said } from "../../ui/Said";
import { ILLNESS_KEY, illnessToday, START_KEY, saveSymptoms, saveTemperature } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function IllnessQuickEntry({ page, fields }: { page: string; fields: readonly string[] }) {
  const client = useQueryClient();
  const query = useQuery(illnessToday());
  const [levels, setLevels] = useState<Record<string, number> | null>(null);
  const [temperature, setTemperature] = useState("");
  const id = useId();
  const save = useMutation({
    mutationFn: async () => {
      // a new entry at this moment (since 2026-12-13 a day holds as many as the person notes)
      const said = await saveSymptoms({ day: "", time: "", entry: "", symptoms: shown, tests: [] });
      return temperature.trim() ? saveTemperature({ day: "", time: "", temperature, replace: "" }) : said;
    },
    onSuccess: (outcome) => {
      if (!outcome.saved) return;
      setTemperature("");
      void client.invalidateQueries({ queryKey: ILLNESS_KEY });
      void client.invalidateQueries({ queryKey: START_KEY });
    },
  });
  const data = query.data;
  if (query.isError) return <p className="note">{t("illnessOff")}</p>;
  if (!data) return <p className="muted">{t("illnessLoading")}</p>;
  const shown = levels ?? data.entry.symptoms;
  const word = (level: number) => data.levels.find((l) => l.key === String(level))?.label ?? "";
  return (
    <form
      className="w-form w-illness"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <p className="muted small">{t("illnessTap")}</p>
      <div className="illness-quick-chips">
        {data.groups
          .flatMap((group) => group.symptoms)
          .filter((symptom) => fields.includes(symptom.key))
          .map((symptom) => {
            const level = shown[symptom.key] ?? 0;
            return (
              <button
                key={symptom.key}
                type="button"
                className={`chip illness-chip illness-chip--${level}`}
                aria-label={`${symptom.label}: ${word(level)}`}
                onClick={() => setLevels({ ...shown, [symptom.key]: (level + 1) % 4 })}
              >
                {symptom.label}
                {level > 0 && <span className="illness-chip-level"> · {word(level)}</span>}
              </button>
            );
          })}
      </div>
      {fields.includes("temperature") && (
        <p>
          <label htmlFor={`${id}-temp`}>{t("illnessTemperature")}</label>
          <input
            id={`${id}-temp`}
            type="text"
            inputMode="decimal"
            autoComplete="off"
            value={temperature}
            onChange={(event) => setTemperature(event.target.value)}
          />
        </p>
      )}
      <Said outcome={save.data} />
      <div className="w-form-row">
        <a href={page}>{t("illnessMore")}</a>
        <button type="submit" disabled={save.isPending}>
          {t("save")}
        </button>
      </div>
    </form>
  );
}
