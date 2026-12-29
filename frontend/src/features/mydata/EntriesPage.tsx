// All own entries in one list (request, 2026-12-05: everything the person entered themselves, newest first, two
// weeks at a time; a tap leads to where the entry can be changed (a page of the server: an ordinary link).
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { dayAndMonthLong, weekdayAndDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Icon } from "../../ui/Icon";
import { entriesQuery, type Journal } from "./api";
import { messages } from "./messages";
import { State } from "./State";

const t = translator(messages);
type Row = Journal["days"][number]["rows"][number];

function Entry({ row }: { row: Row }) {
  const inside = (
    <>
      <span className="journal-icon">
        <Icon name={row.icon} />
      </span>
      <span className="journal-body">
        <span className="muted small">
          {row.time && `${row.time} · `}
          {row.label}
        </span>
        <span>{row.text}</span>
      </span>
    </>
  );
  return <li>{row.href ? <a href={row.href}>{inside}</a> : inside}</li>;
}

export function EntriesPage() {
  const asked = new URLSearchParams(window.location.search);
  const [kind, setKind] = useState<string | null>(asked.get("kind"));
  const [until, setUntil] = useState<string | null>(asked.get("until"));
  const query = useQuery({ ...entriesQuery(until, kind), placeholderData: (previous) => previous });
  usePage(t("entries"));
  const found = query.data;
  const chip = (key: string | null, label: string) => (
    <button
      key={key ?? "all"}
      type="button"
      className="chip"
      aria-pressed={(found?.kind ?? null) === key}
      onClick={() => setKind(key)}
    >
      {label}
    </button>
  );
  return (
    <>
      <h1>{t("entries")}</h1>
      <p className="lead-muted">{t("entriesLead")}</p>
      <State query={query} />
      {found && found.kinds.length > 0 && (
        <nav className="chip-row" aria-label={t("kindOfEntry")}>
          {chip(null, t("all"))}
          {found.kinds.map((k) => chip(k.key, k.label))}
        </nav>
      )}
      {found?.days.map((day) => (
        <section key={day.day} className="journal-day">
          <h2 className="h3-like">{day.day === found.today ? t("today") : weekdayAndDay(day.day)}</h2>
          <ul className="journal">
            {day.rows.map((row, n) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: entries of a day have no id of their own here
              <Entry key={`${row.kind}-${row.time}-${n}`} row={row} />
            ))}
          </ul>
        </section>
      ))}
      {found && found.days.length === 0 && (
        <p className="muted">
          {t("noEntries", { start: dayAndMonthLong(found.start), end: dayAndMonthLong(found.end) })}
        </p>
      )}
      {found && (
        <p>
          <button type="button" className="button-secondary button-small" onClick={() => setUntil(found.older)}>
            {t("older")} →
          </button>
        </p>
      )}
    </>
  );
}
