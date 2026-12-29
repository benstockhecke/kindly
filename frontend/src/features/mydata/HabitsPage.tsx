// Habits from Habitify over the last seven days (ADR-0092): kept, missed, skipped or open per day. No streaks
// and no percentages (ADR-0110); how often a habit was kept stands as a plain count under its name.
import { useQuery } from "@tanstack/react-query";
import { weekdayAndDay, weekdayAndNumber } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Habits, habitsQuery } from "./api";
import { messages } from "./messages";
import { State } from "./State";

const t = translator(messages);
type Status = Habits["habits"][number]["days"][number]["status"];
const SIGNS: Record<Status, [string, "completed" | "skipped" | "failedDay" | "inprogress" | "notDue"]> = {
  completed: ["✓", "completed"],
  skipped: ["–", "skipped"],
  failed: ["✗", "failedDay"],
  inprogress: ["○", "inprogress"],
  "": ["", "notDue"],
};

function Table({ found }: { found: Habits }) {
  return (
    <>
      <p className="muted">{t("habitsLead")}</p>
      {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a wide table scrolls by keyboard */}
      <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
        <table className="habit-table">
          <caption className="visually-hidden">{t("habitsCaption")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("habit")}</th>
              {found.days.map((day) => {
                const [weekday, number] = weekdayAndNumber(day);
                return (
                  <th key={day} scope="col" className="habit-day">
                    <abbr title={weekdayAndDay(day)}>
                      {weekday}
                      <br />
                      {number}
                    </abbr>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {found.habits.map((habit) => (
              <tr key={habit.name}>
                <th scope="row">
                  {habit.name}
                  {habit.bad && <span className="muted"> ({t("toBreak")})</span>}
                  {habit.meta.length > 0 && <small className="habit-meta">{habit.meta.join(" · ")}</small>}
                </th>
                {habit.days.map((cell) => {
                  const [sign, name] = SIGNS[cell.status];
                  return (
                    <td key={cell.day} className={`habit-cell habit-cell--${cell.status || "none"}`}>
                      {sign && <span aria-hidden="true">{sign}</span>}
                      <span className="visually-hidden">{t(name)}</span>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <p className="calendar-legend">
        <span>✓ {t("completed")}</span> <span>✗ {t("failedDay")}</span> <span>– {t("skipped")}</span>{" "}
        <span>○ {t("inprogress")}</span>
      </p>
    </>
  );
}

export function HabitsPage() {
  const query = useQuery(habitsQuery());
  usePage(t("habits"));
  const found = query.data;
  return (
    <>
      <h1>{t("habits")}</h1>
      <State query={query} />
      {found && found.habits.length > 0 && <Table found={found} />}
      {found && found.habits.length === 0 && found.connected && <p className="muted">{t("habitsWaiting")}</p>}
      {found && found.habits.length === 0 && !found.connected && (
        <p className="muted">
          {t("habitsConnect")} <a href={found.connect}>{t("connectHabitify")}</a>
        </p>
      )}
    </>
  );
}
