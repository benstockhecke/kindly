// The weather and the calendar at a glance (ADR-0173). The server picks the days and words (home/glance.py); the
// app lays them out: one day large, several days as rows.
import { boot } from "../../app/boot";
import { number, shiftDay, today, weekdayAndDay, weekdayName } from "../../app/format";
import { translator } from "../../app/i18n";
import { Icon } from "../../ui/Icon";
import type { BodyOf } from "./api";
import { CalendarTimeline, colour } from "./CalendarTimeline";
import { glanceMessages } from "./glanceMessages";

const t = translator(glanceMessages);

/** "Heute", "Morgen", or the weekday. */
export function dayName(day: string, long = false): string {
  const now = today();
  if (day === now) return t("today");
  if (day === shiftDay(now, 1)) return t("tomorrow");
  return long ? weekdayAndDay(day) : weekdayName(day);
}

type WeatherDay = BodyOf<"weather">["days"][number];

function extras(day: WeatherDay, show: readonly string[]): string[] {
  const found: string[] = [];
  if (show.includes("rain") && day.rain !== null) {
    found.push(
      t("rain", { mm: number(day.rain) }) +
        (day.rain_chance !== null ? ` · ${t("rainChance", { n: number(day.rain_chance, 0) })}` : ""),
    );
  }
  if (show.includes("wind") && day.wind !== null) found.push(t("wind", { n: number(day.wind, 0) }));
  if (show.includes("uv") && day.uv !== null) found.push(t("uv", { n: number(day.uv) }));
  if (show.includes("sun") && day.sunshine !== null) {
    found.push(
      t("sun", { n: number(day.sunshine) }) +
        (day.sunrise && day.sunset ? ` · ${t("sunTimes", { rise: day.sunrise, set: day.sunset })}` : ""),
    );
  }
  return found;
}

const degrees = (value: number | null) => (value === null ? "–" : number(value, 0));

export function WeatherWidget({ body }: { body: BodyOf<"weather"> }) {
  if (!body.connected) {
    return (
      <>
        <p className="note">{t("weatherConnect")}</p>
        <p className="w-foot">
          <a href={body.href}>{t("weatherConnectLink")}</a>
        </p>
      </>
    );
  }
  if (body.days.length === 0) return <p className="note">{t("weatherWaiting")}</p>;
  return (
    <>
      <ul className="w-list w-weather">
        {body.days.map((day) => (
          <li key={day.day} className="w-weather-day">
            <Icon name={day.icon} className="w-weather-icon" />
            <span className="w-weather-main">
              <strong>{dayName(day.day)}</strong> {day.sky},{" "}
              {t("highLow", { high: degrees(day.high), low: degrees(day.low) })}
              {extras(day, body.show).map((line) => (
                <span key={line} className="w-weather-extra">
                  {line}
                </span>
              ))}
            </span>
          </li>
        ))}
      </ul>
      <p className="w-foot muted small">{t("weatherSource")}</p>
    </>
  );
}

export function CalendarWidget({ body }: { body: BodyOf<"calendar"> }) {
  if (body.view === "timeline") return <CalendarTimeline body={body} />;
  return (
    <>
      {body.days.map((day) => (
        <section key={day.day} className="w-calendar-day" aria-label={dayName(day.day, true)}>
          <p className="w-sub">{dayName(day.day, true)}</p>
          {day.items.length === 0 ? (
            <p className="note">{t("nothingPlanned")}</p>
          ) : (
            <ul className="w-list w-calendar">
              {day.items.map((item) => (
                <li
                  key={`${item.time}-${item.title}-${item.source}`}
                  className={`w-calendar-item ${colour(item.color, body.colours)}${item.past ? " is-past" : ""}`}
                >
                  <span className="w-calendar-time">
                    {item.time ? (item.end ? `${item.time}–${item.end}` : item.time) : t("allDay")}
                  </span>{" "}
                  <span>
                    {item.title}
                    {item.suggested && <span className="muted small"> · {t("suggested")}</span>}
                    {(item.place || item.source) && (
                      <span className="muted small"> · {[item.place, item.source].filter(Boolean).join(" · ")}</span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
      <p className="w-foot">
        <a href={body.href}>{t("toCalendar")}</a>
      </p>
    </>
  );
}

export const brand = () => ({ brand: boot().brand });

/** The newest open tasks of a chosen space or project (ADR-0177): what is due first on top. */
export function TasksWidget({ body }: { body: BodyOf<"tasks"> }) {
  if (body.state === "choose") return <p className="note">{t("tasksChoose")}</p>;
  if (body.state === "none") return <p className="note">{t("tasksNone")}</p>;
  if (body.state === "waiting") return <p className="note">{t("tasksWaiting")}</p>;
  if (body.state === "empty") return <p className="note">{t("tasksEmpty")}</p>;
  return (
    <>
      <p className="w-meta">
        {body.name} · {t("tasksMore", { n: body.open })}
      </p>
      <ul className="w-list w-tasks">
        {body.items.map((task) => (
          <li key={task.href} className={task.overdue ? "is-overdue" : undefined}>
            <a href={task.href} target="_blank" rel="noopener noreferrer">
              {task.title}
            </a>
            {task.due && (
              <span className="muted small">
                {" · "}
                {t(task.overdue ? "tasksOverdue" : "tasksDue", { day: dayName(task.due) })}
              </span>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
