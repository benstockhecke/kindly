// The plan of one day to tick off (ADR-0049): today, or one of the last 30 days (request, 2026-12-14: "auch für
// vergangene Tage eintragen, bzw. Einträge entfernen"). Every answer can be taken back; what was taken when needed
// is noted for the day shown and can be removed. The server keeps the limits (meds/views.py: act).
import { longDay, shiftDay } from "../../app/format";
import { translator } from "../../app/i18n";
import type { Act, MedsData } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function DayIntake({
  page,
  act,
  busy,
  onDay,
}: {
  page: MedsData;
  act: Act;
  busy: boolean;
  onDay: (day: string) => void;
}) {
  const day = page.day;
  const isToday = day === page.today;
  // today the cards offer "Taken now"; for a past day the plan offers it
  const offered = isToday ? [] : page.as_needed;
  if (page.plan.length === 0 && page.taken_as_needed.length === 0 && isToday) {
    return null;
  }
  return (
    <section id="today">
      <h2>{isToday ? t("today") : longDay(day)}</h2>
      <p className="day-switch">
        <button
          type="button"
          className="button-secondary button-small"
          disabled={busy || day <= page.first_day}
          onClick={() => onDay(shiftDay(day, -1))}
        >
          {t("dayBefore")}
        </button>{" "}
        <label className="visually-hidden" htmlFor="meds-day">
          {t("chooseDay")}
        </label>
        <input
          type="date"
          id="meds-day"
          min={page.first_day}
          max={page.today}
          value={day}
          onChange={(event) => event.target.value && onDay(event.target.value)}
        />{" "}
        <button
          type="button"
          className="button-secondary button-small"
          disabled={busy || isToday}
          onClick={() => onDay(shiftDay(day, 1))}
        >
          {t("dayAfter")}
        </button>
        {!isToday && (
          <>
            {" "}
            <button type="button" className="link-button" onClick={() => onDay(page.today)}>
              {t("backToToday")}
            </button>
          </>
        )}
      </p>
      {page.plan.length > 0 && (
        <ul className="plan-suggest-list">
          {page.plan.map((intake) => {
            const what = `${intake.slot} ${intake.label}`;
            const record = (action: "taken" | "skipped" | "open") =>
              act(intake.uid, action, { slot: intake.slot, day });
            return (
              <li key={`${intake.uid}-${intake.slot}`}>
                <span className="plan-time">{intake.slot}</span>
                <strong>{intake.label}</strong>
                {intake.dose && <span className="muted">{intake.dose}</span>}
                {intake.state === "taken" && (
                  <span className="badge badge--ok">{intake.assumed ? t("assumed") : t("taken")}</span>
                )}
                {intake.state === "skipped" && <span className="badge">{t("notTaken")}</span>}
                <form onSubmit={(event) => event.preventDefault()}>
                  {intake.assumed && (
                    <button
                      type="button"
                      className="button-small button-secondary"
                      aria-label={t("forgotNamed", { what })}
                      disabled={busy}
                      onClick={() => record("skipped")}
                    >
                      {t("forgot")}
                    </button>
                  )}
                  {!intake.assumed && intake.state !== "taken" && (
                    <button
                      type="button"
                      className="button-small"
                      aria-label={t("tookNamed", { what })}
                      disabled={busy}
                      onClick={() => record("taken")}
                    >
                      {t("tookIt")}
                    </button>
                  )}
                  {!intake.assumed && intake.state !== "skipped" && (
                    <button
                      type="button"
                      className="button-small button-secondary"
                      aria-label={t("didNotTakeNamed", { what })}
                      disabled={busy}
                      onClick={() => record("skipped")}
                    >
                      {t("didNotTake")}
                    </button>
                  )}
                  {!intake.assumed && intake.state !== "open" && (
                    <button
                      type="button"
                      className="link-button"
                      aria-label={t("undoNamed", { what })}
                      disabled={busy}
                      onClick={() => record("open")}
                    >
                      {t("undo")}
                    </button>
                  )}
                </form>
              </li>
            );
          })}
        </ul>
      )}
      {(offered.length > 0 || page.taken_as_needed.length > 0) && (
        <>
          <h3>{t("whenNeeded")}</h3>
          {page.taken_as_needed.length > 0 && (
            <ul className="plan-suggest-list">
              {page.taken_as_needed.map((entry) => (
                <li key={entry.id}>
                  {entry.time && <span className="plan-time">{entry.time}</span>}
                  <strong>{entry.label}</strong>
                  <span className="badge badge--ok">{t("taken")}</span>
                  <form onSubmit={(event) => event.preventDefault()}>
                    <button
                      type="button"
                      className="link-button"
                      aria-label={t("removeNamed", { what: entry.label })}
                      disabled={busy}
                      onClick={() => act(entry.uid, "remove_needed", { entry: entry.id, day })}
                    >
                      {t("remove")}
                    </button>
                  </form>
                </li>
              ))}
            </ul>
          )}
          {offered.length > 0 && (
            <p className="today-actions">
              {offered.map((med) => (
                <button
                  key={med.uid}
                  type="button"
                  className="button-small button-secondary"
                  disabled={busy}
                  onClick={() => act(med.uid, "needed", { day })}
                >
                  {t("takenThatDayNamed", { what: med.label })}
                </button>
              ))}
            </p>
          )}
        </>
      )}
    </section>
  );
}
