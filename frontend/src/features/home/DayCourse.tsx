// Today's entries of one slider below it (request, 2026-12-21: "tabellarisch oder auch als kleines Diagramm der
// Tagesverlauf"): what the person entered, as a table or a small chart; nothing judged here.
import { clock } from "../../app/format";
import { translator } from "../../app/i18n";
import type { BodyOf } from "./api";
import { courseMessages } from "./courseMessages";
import { dots, HEIGHT, WIDTH } from "./dayCourse";
import "./course.css";

const t = translator(courseMessages);

export function DayCourse({ body }: { body: BodyOf<"checkin"> }) {
  if (body.course === "none") return null;
  const scale = body.scales[0];
  if (body.today.length === 0) return <p className="muted small w-course">{t("nothing")}</p>;
  if (body.course === "table") {
    return (
      <table className="w-course w-course-table">
        <caption className="small">{t("heading")}</caption>
        <thead>
          <tr>
            <th scope="col">{t("time")}</th>
            <th scope="col">{t("value")}</th>
          </tr>
        </thead>
        <tbody>
          {body.today.map((r) => (
            <tr key={r.at}>
              <td>{clock(r.at)}</td>
              <td>{r.value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
  const drawn = dots(body.today);
  const said = body.today.map((r) => `${clock(r.at)} ${r.value}`).join(", ");
  const line = drawn.dots.map((d) => `${d.x.toFixed(1)},${d.y.toFixed(1)}`).join(" ");
  return (
    <figure className="w-course w-course-chart">
      {/* the ends of the scale stand above and below the chart, not between the hours: their long wording
          squeezed into a narrow column there (request, 2026-12-21, on the tablet) */}
      {scale && <span className="small muted course-end">↑ {scale.high}</span>}
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={t("chart", { values: said })}>
        <line className="course-axis" x1="0" x2={WIDTH} y1={HEIGHT / 2} y2={HEIGHT / 2} />
        {drawn.dots.length > 1 && <polyline className="course-line" points={line} />}
        {drawn.dots.map((d, n) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: the dots are in the order of the day, never moved
          <circle key={n} className="course-dot" cx={d.x} cy={d.y} r="3.5" />
        ))}
      </svg>
      {scale && <span className="small muted course-end">↓ {scale.low}</span>}
      <figcaption className="small muted course-hours">
        <span>{`${drawn.hours[0]}:00`}</span>
        <span>{`${drawn.hours[1]}:00`}</span>
      </figcaption>
    </figure>
  );
}
