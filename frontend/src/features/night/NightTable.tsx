// The night as a table: each hour's medians and the events counted, for reading without the chart.
import { clock, number } from "../../app/format";
import { translator } from "../../app/i18n";
import type { Night } from "./api";
import { messages } from "./messages";
import { median } from "./scale";

const t = translator(messages);

export function NightTable({ night }: { night: Night }) {
  const start = Math.round(new Date(night.start as string).getTime() / 1000);
  const end = Math.round(new Date(night.end as string).getTime() / 1000);
  const hours: number[] = [];
  for (let h = start; h < end; h += 3600) hours.push(h);
  return (
    <details className="night-table">
      <summary>{t("tableTitle")}</summary>
      <section
        className="table-scroll"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: a wide table scrolls by keyboard
        tabIndex={0}
        aria-label={t("tableRegion")}
      >
        <table>
          <thead>
            <tr>
              <th scope="col">{t("tableHour")}</th>
              {night.series.map((s) => (
                <th scope="col" className="num" key={`${s.key}-${s.source}`}>
                  {t(s.key)}{" "}
                  <small>
                    ({s.unit}, {t(s.source)})
                  </small>
                </th>
              ))}
              {night.events_recorded && (
                <th scope="col" className="num">
                  {t("tableEvents")}
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {hours.map((hour) => (
              <tr key={hour}>
                <th scope="row">{clock(hour)}</th>
                {night.series.map((s) => {
                  const middle = median(s.points.filter((p) => p[0] >= hour && p[0] < hour + 3600).map((p) => p[1]));
                  return (
                    <td className="num" key={`${s.key}-${s.source}`}>
                      {middle === null ? "–" : number(middle)}
                    </td>
                  );
                })}
                {night.events_recorded && (
                  <td className="num">
                    {
                      night.events.filter((e) => {
                        const at = new Date(e.at).getTime() / 1000;
                        return at >= hour && at < hour + 3600;
                      }).length
                    }
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <p className="muted small">{t("tableNote")}</p>
    </details>
  );
}
