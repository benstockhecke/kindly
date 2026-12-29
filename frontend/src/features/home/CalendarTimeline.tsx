// The calendar widget as hours (request, 2026-12-13, with a picture of Outlook's day): each day a column, the
// appointments as blocks at their time, one colour per calendar, the all-day ones above, a line at the time now.
import type { CSSProperties } from "react";
import { clock, minuteOfDay, today } from "../../app/format";
import { translator } from "../../app/i18n";
import type { BodyOf } from "./api";
import { dayName } from "./GlanceWidgets";
import { glanceMessages } from "./glanceMessages";

const t = translator(glanceMessages);
const HOUR = 34; // px
const FIRST = 7; // the hours always shown, wider when appointments lie outside
const LAST = 21;
const SHORTEST = 20; // minutes: shorter blocks are drawn this tall, to stay readable
const COLOURS = 8;

type Day = BodyOf<"calendar">["days"][number];
type Item = Day["items"][number];

const minutes = (time: string) => {
  const [h, m] = time.split(":").map(Number);
  return (h ?? 0) * 60 + (m ?? 0);
};

/** The same colour for every entry of one calendar: the one the person chose (request, 2026-12-18, else kindly's own in
 * the site's colour and every other calendar one of its own. */
export function colour(key: string, chosen: Readonly<Record<string, string>> = {}): string {
  const picked = chosen[key];
  if (picked) return picked === "own" ? "cal-own" : `cal-${picked}`;
  if (key === "own") return "cal-own";
  let hash = 0;
  for (const c of key) hash = (hash * 31 + c.charCodeAt(0)) >>> 0;
  return `cal-c${hash % COLOURS}`;
}

interface Placed {
  item: Item;
  from: number;
  to: number;
  lane: number;
  lanes: number;
}

/** Overlapping appointments side by side. */
function placed(items: readonly Item[]): Placed[] {
  const timed = items
    .filter((i) => i.time)
    .map((item) => {
      const from = minutes(item.time);
      const end = item.end ? minutes(item.end) : from + 30;
      return { item, from, to: Math.max(end, from + SHORTEST), lane: 0, lanes: 1 };
    })
    .sort((a, b) => a.from - b.from);
  let group: Placed[] = [];
  let groupEnd = -1;
  const close = () => {
    for (const p of group) p.lanes = Math.max(...group.map((g) => g.lane)) + 1;
  };
  for (const p of timed) {
    if (p.from >= groupEnd) {
      close();
      group = [];
    }
    const busy = new Set(group.filter((g) => g.to > p.from).map((g) => g.lane));
    while (busy.has(p.lane)) p.lane += 1;
    group.push(p);
    groupEnd = Math.max(groupEnd, p.to);
  }
  close();
  return timed;
}

export function CalendarTimeline({ body }: { body: BodyOf<"calendar"> }) {
  const all = body.days.flatMap((d) => placed(d.items));
  const first = Math.min(FIRST, ...all.map((p) => Math.floor(p.from / 60)));
  const last = Math.max(LAST, ...all.map((p) => Math.ceil(p.to / 60)));
  const hours = Array.from({ length: last - first }, (_, n) => first + n);
  const now = minuteOfDay(new Date());
  const height = (last - first) * HOUR;
  const at = (minute: number) => ((minute - first * 60) / 60) * HOUR;
  return (
    <div className="cal-timeline" style={{ "--cal-days": body.days.length } as CSSProperties}>
      <div className="cal-head">
        <span />
        {body.days.map((day) => (
          <div key={day.day} className="cal-day-head">
            <strong>{dayName(day.day)}</strong>
            {day.items
              .filter((i) => !i.time)
              .map((i) => (
                <span key={`${i.title}-${i.source}`} className={`cal-allday ${colour(i.color, body.colours)}`}>
                  {i.title}
                </span>
              ))}
          </div>
        ))}
      </div>
      <div className="cal-body" style={{ height }}>
        <div className="cal-hours">
          {hours.map((h) => (
            <span key={h} style={{ top: at(h * 60) }}>
              {String(h).padStart(2, "0")}
            </span>
          ))}
        </div>
        {body.days.map((day) => (
          <div key={day.day} className="cal-column">
            {hours.map((h) => (
              <span key={h} className="cal-line" style={{ top: at(h * 60) }} />
            ))}
            {placed(day.items).map((p) => (
              <div
                key={`${p.item.time}-${p.item.title}-${p.item.source}`}
                className={`cal-block ${colour(p.item.color, body.colours)}${p.item.past ? " is-past" : ""}`}
                style={{
                  top: at(p.from),
                  height: Math.max(((p.to - p.from) / 60) * HOUR - 2, 14),
                  left: `${(p.lane / p.lanes) * 100}%`,
                  width: `${100 / p.lanes}%`,
                }}
                title={`${p.item.time}${p.item.end ? `–${p.item.end}` : ""} ${p.item.title}`}
              >
                <strong>{p.item.title}</strong>
                {p.to - p.from >= 45 && (p.item.place || p.item.source) && (
                  <span>{[p.item.place, p.item.source].filter(Boolean).join(" · ")}</span>
                )}
              </div>
            ))}
            {day.day === today() && now >= first * 60 && now <= last * 60 && (
              <span className="cal-now" style={{ top: at(now) }} title={t("now", { time: clock(new Date()) })} />
            )}
          </div>
        ))}
      </div>
      <p className="w-foot">
        <a href={body.href}>{t("toCalendar")}</a>
      </p>
    </div>
  );
}
