// What the page looks like with values (design review 2026-12-08, DR-21): made-up numbers, clearly marked, muted
// and not clickable; for the empty page only.
import { fixed } from "../app/format";
import { translator } from "../app/i18n";
import { messages } from "../app/messages";

const t = translator(messages);
const TILES: [name: "exSleep" | "exPulse" | "exSteps" | "exWeight", value: () => string, points: string][] = [
  ["exSleep", () => "7 h 10 min", "0,18 9,12 18,9 27,11 36,17 45,22 54,21 63,15 72,10 81,9 90,13 99,19 108,22 117,19"],
  ["exPulse", () => "58 /min", "0,12 9,10 18,13 27,18 36,22 45,21 54,16 63,11 72,9 81,12 90,17 99,21 108,20 117,15"],
  [
    "exSteps",
    () => fixed(6200, 0),
    "0,21 9,22 18,19 27,14 36,10 45,9 54,12 63,17 72,21 81,22 90,18 99,13 108,9 117,10",
  ],
  [
    "exWeight",
    () => `${fixed(71.4, 1)} kg`,
    "0,9 9,10 18,12 27,12 36,14 45,15 54,15 63,17 72,18 81,18 90,19 99,20 108,20 117,21",
  ],
];

export function Example() {
  return (
    <figure className="example-preview" aria-label={t("exampleLabel")}>
      <figcaption>{t("exampleCaption")}</figcaption>
      <div className="example-tiles" aria-hidden="true">
        {TILES.map(([name, value, points]) => (
          <div key={name} className="example-tile">
            <span>{t(name)}</span>
            <strong>{value()}</strong>
            <svg viewBox="0 0 120 30" aria-hidden="true">
              <polyline points={points} />
            </svg>
          </div>
        ))}
      </div>
    </figure>
  );
}
