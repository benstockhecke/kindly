// Muscle soreness on a body map (ADR-0081): a tap on a muscle group steps through none, light, clear and strong;
// "As a list" holds the same values as selects. The arrows go back to earlier days without loading the page.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type KeyboardEvent, useState } from "react";
import { dayAndTime, weekdayAndDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { type Outcome, Said } from "../../ui/Said";
import { type BodyOf, type SorenessDay, saveSoreness, sorenessQuery } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const escaped = (text: string) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function Figures({
  map,
  levels,
  step,
}: {
  map: SorenessDay;
  levels: Record<string, number>;
  step: (key: string) => void;
}) {
  const muscles = new Map(map.muscles.map((muscle) => [muscle.key, muscle]));
  const levelName = (level: number) => map.levels.find((l) => l.level === level)?.name ?? "";
  // The drawing is kindly's own (constants of health/soreness.py), not something a person typed.
  const drawn = (markup: string) => ({ __html: markup });
  return (
    <div className="bm-figures">
      {map.figures.map((figure, index) => (
        <figure key={figure.side} className="bm-figure">
          {/* biome-ignore lint/a11y/useSemanticElements: a drawing that groups buttons, each named by its muscle */}
          <svg viewBox="0 0 100 206" role="group" aria-label={t("bodyFrom", { side: figure.label })}>
            {/* biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own drawing */}
            {index === 0 && <g dangerouslySetInnerHTML={drawn(figure.defs)} />}
            {/* biome-ignore lint/a11y/noAriaHiddenOnFocusable: the outline is no control; the muscles below are */}
            <g aria-hidden="true">
              {/* biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own drawing */}
              <g className="bm-outline" dangerouslySetInnerHTML={drawn(figure.outline)} />
              {/* biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own drawing */}
              <g className="bm-lines" dangerouslySetInnerHTML={drawn(figure.lines)} />
            </g>
            {figure.shapes.map((shape, n) => {
              const muscle = muscles.get(shape.key);
              const level = levels[shape.key] ?? 0;
              const name = muscle?.name ?? shape.key;
              return (
                // biome-ignore lint/a11y/useSemanticElements: an SVG shape cannot be a button element
                <g
                  // biome-ignore lint/suspicious/noArrayIndexKey: a muscle group can have several shapes on one side
                  key={`${shape.key}-${n}`}
                  className={`bm-m bm-l${level}${muscle?.trained ? " bm-trained" : ""}`}
                  role="button"
                  tabIndex={0}
                  aria-label={`${name}: ${levelName(level)}`}
                  onClick={() => step(shape.key)}
                  onKeyDown={(event: KeyboardEvent) => {
                    if (event.key !== "Enter" && event.key !== " ") return;
                    event.preventDefault();
                    step(shape.key);
                  }}
                  // biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own drawing; the name is escaped
                  dangerouslySetInnerHTML={drawn(`<title>${escaped(name)}</title>${shape.svg}`)}
                />
              );
            })}
          </svg>
          <figcaption>{figure.label.charAt(0).toUpperCase() + figure.label.slice(1)}</figcaption>
        </figure>
      ))}
    </div>
  );
}

interface DayProps {
  map: SorenessDay;
  told: Outcome | undefined; // what the server said after the last saving: it outlives the map's reload
  onDay: (day: string) => void;
  onSaved: (outcome: Outcome) => void;
}

function Day({ map, told, onDay, onSaved }: DayProps) {
  const client = useQueryClient();
  const stored = Object.fromEntries(map.muscles.map((muscle) => [muscle.key, muscle.level]));
  const [changed, setChanged] = useState<Record<string, number>>({});
  const levels = { ...stored, ...changed };
  const top = map.levels.length;
  const save = useMutation({
    mutationFn: () => saveSoreness(map.day, levels),
    onSuccess: async (outcome) => {
      onSaved(outcome); // from now on the map comes from its own call, so it shows what was just stored
      await client.invalidateQueries({ queryKey: ["health", "soreness"] });
    },
  });
  const set = (key: string, level: number) => setChanged((before) => ({ ...before, [key]: level }));
  return (
    <form
      className="w-form w-soreness"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <div className="bm-day">
        <button
          type="button"
          className="button-secondary button-small"
          aria-label={t("previousDay")}
          onClick={() => onDay(map.previous)}
        >
          <span aria-hidden="true">←</span>
        </button>
        <strong>{map.is_today ? t("today") : weekdayAndDay(map.day)}</strong>
        {map.next && (
          <button
            type="button"
            className="button-secondary button-small"
            aria-label={t("nextDay")}
            onClick={() => map.next && onDay(map.next)}
          >
            <span aria-hidden="true">→</span>
          </button>
        )}
      </div>
      <p className="bm-hint">{t("tapSore")}</p>
      <Figures map={map} levels={levels} step={(key) => set(key, ((levels[key] ?? 0) + 1) % top)} />
      <ul className="bm-legend" aria-hidden="true">
        {map.levels
          .filter((level) => level.level > 0)
          .map((level) => (
            <li key={level.level}>
              <span className={`bm-swatch bm-l${level.level}`} />
              {level.name}
            </li>
          ))}
        {map.trained && (
          <li>
            <span className="bm-swatch bm-swatch--trained" />
            {t("trainedYesterday")}
          </li>
        )}
      </ul>
      <details className="bm-list">
        <summary>{t("asList")}</summary>
        {map.muscles.map((muscle) => (
          <label key={muscle.key}>
            {muscle.name}
            <select value={levels[muscle.key] ?? 0} onChange={(event) => set(muscle.key, Number(event.target.value))}>
              {map.levels.map((level) => (
                <option key={level.level} value={level.level}>
                  {level.name.charAt(0).toUpperCase() + level.name.slice(1)}
                </option>
              ))}
            </select>
          </label>
        ))}
      </details>
      <Said outcome={told} />
      {save.isError && (
        <p className="note" role="alert">
          {t("saveFailed")}
        </p>
      )}
      <div className="w-form-row">
        <span className="muted bm-state">
          {map.entered ? t("entered", { at: dayAndTime(map.entered) }) : t("nothingEntered")}
        </span>
        <button type="submit" disabled={save.isPending}>
          {t("save")}
        </button>
      </div>
    </form>
  );
}

export function SorenessWidget({ body }: { body: BodyOf<"soreness"> }) {
  // null: the map the start page came with (today), until the person pages or saves
  const [day, setDay] = useState<string | null>(null);
  const [told, setTold] = useState<Outcome>();
  const query = useQuery({
    ...sorenessQuery(day ?? body.map.day),
    enabled: day !== null,
    placeholderData: (previous) => previous,
  });
  const map = query.data ?? body.map;
  return (
    <Day
      // a day of its own state: what was tapped on one day does not move to the next
      key={`${map.day}-${map.entered ?? ""}`}
      map={map}
      told={told}
      onDay={(next) => {
        setTold(undefined);
        setDay(next);
      }}
      onSaved={(outcome) => {
        setTold(outcome);
        setDay(map.day);
      }}
    />
  );
}
