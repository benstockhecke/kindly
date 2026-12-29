// The calendar as a grid (ADR-0045, ADR-0046): hours as rows, every entry as a block as long as it lasts,
// overlapping ones side by side (the lanes come from the server), entries without a time in a row at the top,
// and a line at the current time. A click on a free time starts a new entry there; a click on one of the
// person's entries opens it; with a mouse it can be dragged to another time or day, snapped to a quarter hour.
import { Link } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { translator } from "../../app/i18n";
import { clock, type Day, type Item, type Week } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const DAY = 24 * 60;

interface Dragging {
  uid: string;
  day: string; // the column it is over
  start: number;
}

export interface GridActions {
  edit: (item: Item) => void;
  startAt: (day: string, start: string, end: string) => void;
  move: (uid: string, fromDay: string, day: string, start: string) => void;
}

function kindClass(item: Item): string {
  const suggested = item.status === "suggested" ? " is-suggested" : "";
  const done = item.status === "done" || item.status === "skipped" ? " is-done" : "";
  return `cal-kind--${item.kind}${suggested}${done}`;
}

export function WeekGrid({ week, days, actions }: { week: Week; days: Day[]; actions: GridActions }) {
  const grid = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLElement>(null);
  const columns = useRef(new Map<string, HTMLDivElement>());
  const [hour, setHour] = useState(48); // the height of an hour comes from the stylesheet
  const [dragging, setDragging] = useState<Dragging | null>(null);
  const timed = days.flatMap((day) => day.items.filter((item) => item.begin !== null));
  const first = Math.min(week.first, ...timed.map((item) => Math.floor((item.begin ?? 0) / 60) * 60));
  const last = Math.max(week.last, ...timed.map((item) => Math.min(DAY, Math.ceil((item.finish ?? 0) / 60) * 60)));
  const px = (minutes: number) => ((minutes - first) / 60) * hour;
  const now = week.now !== null && week.now >= first && week.now <= last ? week.now : null;
  const single = days.length === 1;

  useEffect(() => {
    const read = grid.current ? Number.parseFloat(getComputedStyle(grid.current).getPropertyValue("--cal-hour")) : 0;
    if (read > 0) setHour(read);
  }, []);
  // the grid opens two hours above the current time
  const opened = useRef(false);
  useEffect(() => {
    if (opened.current || now === null || !body.current) return;
    opened.current = true;
    body.current.scrollTop = Math.max(0, ((now - first) / 60 - 2) * hour);
  }, [now, first, hour]);

  const minutesAt = (column: HTMLElement, clientY: number) =>
    first + ((clientY - column.getBoundingClientRect().top) / hour) * 60;

  function grab(down: React.PointerEvent, item: Item, home: string) {
    const uid = item.uid;
    const column = columns.current.get(home);
    if (
      down.pointerType !== "mouse" ||
      down.button !== 0 ||
      !uid ||
      !column ||
      item.begin === null ||
      item.finish === null
    )
      return;
    const from = item.begin;
    const length = item.finish - from;
    const offset = minutesAt(column, down.clientY) - from;
    let target = home;
    let start = from;
    let moved = false;
    const onMove = (event: PointerEvent) => {
      if (!moved && Math.abs(event.clientY - down.clientY) + Math.abs(event.clientX - down.clientX) < 6) return;
      moved = true;
      for (const [day, element] of columns.current) {
        const box = element.getBoundingClientRect();
        if (event.clientX >= box.left && event.clientX < box.right) target = day;
      }
      const over = columns.current.get(target) ?? column;
      start = Math.round((minutesAt(over, event.clientY) - offset) / 15) * 15;
      start = Math.max(0, Math.min(DAY - Math.max(15, length), start));
      setDragging({ uid, day: target, start });
    };
    const onUp = () => {
      document.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerup", onUp);
      setDragging(null);
      if (!moved) return; // a click: the entry opens
      suppressClick.current = true;
      if (target !== home || start !== from) actions.move(uid, home, target, clock(start));
    };
    document.addEventListener("pointermove", onMove);
    document.addEventListener("pointerup", onUp);
    down.preventDefault();
  }
  const suppressClick = useRef(false); // the click that ends a drag opens nothing

  function event(item: Item, day: string) {
    const begin = item.begin ?? 0;
    const length = (item.finish ?? begin) - begin;
    const dragged = dragging && dragging.uid === item.uid ? dragging : null;
    const from = dragged ? dragged.start : begin;
    const style: React.CSSProperties = {
      top: px(from),
      height: Math.max(px(from + length) - px(from) - 2, 18),
      left: dragged ? 0 : `${(item.lane / item.lanes) * 100}%`,
      width: dragged ? "calc(100% - 3px)" : `calc(${100 / item.lanes}% - 3px)`,
    };
    const className = `cal-event ${kindClass(item)}${length < 45 ? " is-short" : ""}${dragged ? " is-dragging" : ""}`;
    const time = dragged ? `${clock(from)}–${clock(from + length)}` : item.time;
    const inside = (
      <>
        <span className="cal-event-title">{item.title}</span>
        <span className="cal-event-time">
          {time}
          {item.status === "suggested" && ` · ${t("suggested")}`}
        </span>
      </>
    );
    if (!item.editable)
      return (
        <div
          key={`${item.uid ?? item.title}-${begin}`}
          className={className}
          style={style}
          title={`${item.time} ${item.title}`}
        >
          {inside}
        </div>
      );
    return (
      // biome-ignore lint/a11y/useValidAnchor: a link to the form on this page, which it also fills
      <a
        key={item.uid}
        href="#plan-form"
        className={className}
        style={style}
        title={`${item.time} ${item.title}`}
        aria-label={t("changeNamed", { title: `${item.time} ${item.title}` })}
        onPointerDown={(down) => grab(down, item, day)}
        onClick={(click) => {
          click.preventDefault();
          if (suppressClick.current) suppressClick.current = false;
          else actions.edit(item);
        }}
      >
        {inside}
      </a>
    );
  }

  // an entry dragged to another day is drawn in the column it is over
  const shownIn = (day: Day) =>
    day.items.filter(
      (item) => item.begin !== null && !(dragging && dragging.uid === item.uid && dragging.day !== day.day),
    );
  const visiting = (day: Day) =>
    dragging && !day.items.some((item) => item.uid === dragging.uid) && dragging.day === day.day
      ? days.flatMap((other) => other.items).filter((item) => item.uid === dragging.uid)
      : [];
  const hours = Array.from({ length: (last - first) / 60 }, (_, n) => first / 60 + n);
  return (
    <div ref={grid} className={single ? "cal-grid cal-grid--day" : "cal-grid"}>
      {!single && (
        <div className="cal-head">
          <span />
          {days.map((day) => (
            <Link
              key={day.day}
              to="/calendar/"
              search={{ view: "day", d: day.day }}
              className={day.today ? "is-today" : undefined}
            >
              {day.short} <strong>{day.number}</strong>
            </Link>
          ))}
        </div>
      )}
      {days.some((day) => day.items.some((item) => item.begin === null)) && (
        <div className="cal-allday">
          <span className="cal-label">{t("allDay")}</span>
          {days.map((day) => (
            <div key={day.day} className="cal-allday-cell">
              {day.items
                .filter((item) => item.begin === null)
                .map((item) =>
                  item.editable ? (
                    // biome-ignore lint/a11y/useValidAnchor: a link to the form on this page, which it also fills
                    <a
                      key={item.uid}
                      href="#plan-form"
                      className={`cal-chip ${kindClass(item)}`}
                      onClick={(click) => {
                        click.preventDefault();
                        actions.edit(item);
                      }}
                    >
                      {item.title}
                    </a>
                  ) : (
                    <span key={`${item.uid ?? ""}${item.title}`} className={`cal-chip ${kindClass(item)}`}>
                      {item.title}
                    </span>
                  ),
                )}
            </div>
          ))}
        </div>
      )}
      {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
      <section ref={body} className="cal-body" tabIndex={0} aria-label={t("scrollable")}>
        <div className="cal-hours">
          {hours.map((h) => (
            <span key={h} className="cal-hour">
              {clock(h * 60)}
            </span>
          ))}
        </div>
        {days.map((day) => (
          // biome-ignore lint/a11y/noStaticElementInteractions: a shortcut for the mouse; the form above does the same
          // biome-ignore lint/a11y/useKeyWithClickEvents: a shortcut for the mouse; the form above does the same
          <div
            key={day.day}
            ref={(element) => {
              if (element) columns.current.set(day.day, element);
              else columns.current.delete(day.day);
            }}
            className={day.today ? "cal-col is-today" : "cal-col"}
            style={{ height: px(last) }}
            onClick={(click) => {
              if (click.target !== click.currentTarget) return;
              const start = Math.max(
                0,
                Math.min(23 * 60 + 30, Math.floor(minutesAt(click.currentTarget, click.clientY) / 30) * 30),
              );
              actions.startAt(day.day, clock(start), clock(Math.min(start + 60, DAY - 1)));
            }}
          >
            {shownIn(day).map((item) => event(item, day.day))}
            {visiting(day).map((item) => event(item, day.day))}
            {day.today && now !== null && <div className="cal-now" style={{ top: px(now) }} />}
          </div>
        ))}
      </section>
    </div>
  );
}
