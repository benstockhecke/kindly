// The meals of a day from the food diary (ADR-0056), and the nutrients estimated from food tables for what the
// diary does not record (ADR-0089: estimates, not measurements). The arrows change the day without loading a page.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { fixed, longDay, today } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type MealsDay, mealsQuery, type Nutrients } from "./api";
import { messages } from "./messages";
import { State } from "./State";

const t = translator(messages);
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const shown = (value: number | null | undefined, digits: number) => (value == null ? "" : fixed(value, digits));
const MACROS = ["kcal", "fat", "carbs", "protein"] as const;

function Table({ day }: { day: MealsDay }) {
  return (
    // biome-ignore lint/a11y/noNoninteractiveTabindex: a wide table scrolls by keyboard
    <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
      <table className="meals">
        <thead>
          <tr>
            <th scope="col">{t("meal")}</th>
            <th scope="col" className="num">
              kcal
            </th>
            <th scope="col" className="num">
              {t("fat")} g
            </th>
            <th scope="col" className="num">
              {t("carbs")} g
            </th>
            <th scope="col" className="num">
              {t("protein")} g
            </th>
          </tr>
        </thead>
        <tbody>
          {day.meals.flatMap((meal) => [
            <tr key={`meal-${meal.name}`} className="meal-row">
              <th scope="row">{meal.name || t("withoutMeal")}</th>
              {MACROS.map((key) => (
                <td key={key} className="num">
                  {shown(meal[key], 0)}
                </td>
              ))}
            </tr>,
            ...meal.entries.map((entry, n) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: the same food can be entered twice in a meal
              <tr key={`entry-${meal.name}-${n}`} className="muted small">
                <td>
                  {entry.time && `${entry.time} `}
                  {entry.amount} {entry.name}
                </td>
                {MACROS.map((key) => (
                  <td key={key} className="num">
                    {shown(entry[key], key === "kcal" ? 0 : 1)}
                  </td>
                ))}
              </tr>
            )),
          ])}
          {day.totals && (
            <tr className="meal-total">
              <th scope="row">{t("wholeDay")}</th>
              {MACROS.map((key) => (
                <td key={key} className="num">
                  {shown(day.totals?.[key], 0)}
                </td>
              ))}
            </tr>
          )}
        </tbody>
      </table>
    </section>
  );
}

function Estimated({ nutrients }: { nutrients: Nutrients }) {
  return (
    <section className="diary-card nutrients" aria-labelledby="nutrients-title">
      <h2 id="nutrients-title">{t("nutrients")}</h2>
      {nutrients.groups.length > 0 ? (
        <>
          <p className="muted small">{t("nutrientsLead", { share: nutrients.coverage })}</p>
          {nutrients.groups.map((group) => (
            <details key={group.group} className="nutrient-group" open={group.open}>
              <summary>
                {group.group} <span className="muted small">({group.rows.length})</span>
              </summary>
              <table className="nutrient-table">
                <tbody>
                  {group.rows.map((row) => (
                    <tr key={row.name}>
                      <th scope="row">{row.name}</th>
                      <td className="num">
                        {row.shown} {row.unit}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          ))}
          <details className="nutrient-group">
            <summary>{t("howCounted")}</summary>
            <ul className="small">
              {nutrients.matched.map((match, n) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: the same food can be entered twice on a day
                <li key={`${match.entry}-${n}`}>
                  {match.entry} → {match.food}{" "}
                  <span className="muted">
                    ({match.grams} g{match.ciqual && ", Ciqual"})
                  </span>
                </li>
              ))}
            </ul>
            {nutrients.matched.length < nutrients.entries && <p className="muted small">{t("laterAgain")}</p>}
          </details>
        </>
      ) : (
        <p className="muted">{t("nonePlaced", { brand: boot().brand })}</p>
      )}
      <p className="muted small">{t("nutrientSources")}</p>
    </section>
  );
}

/** The day a link asks for (?d=2026-12-09, as the page's addresses were), else today. */
function firstDay(): string {
  const asked = new URLSearchParams(window.location.search).get("d") ?? "";
  return DAY.test(asked) ? asked : today();
}

export function MealsPage() {
  const [day, setDay] = useState(firstDay);
  const query = useQuery({ ...mealsQuery(day), placeholderData: (previous) => previous });
  usePage(t("meals"));
  const found = query.data;
  return (
    <>
      <h1>{t("meals")}</h1>
      <State query={query} />
      {found && (
        <>
          <div className="month-bar">
            <h2 className="month-title">{longDay(found.day)}</h2>
            <nav className="month-nav">
              <button
                type="button"
                className="button-secondary button-small"
                aria-label={t("previousDay")}
                onClick={() => setDay(found.previous)}
              >
                <span aria-hidden="true">←</span>
              </button>
              {found.next && (
                <button
                  type="button"
                  className="button-secondary button-small"
                  aria-label={t("nextDay")}
                  onClick={() => found.next && setDay(found.next)}
                >
                  <span aria-hidden="true">→</span>
                </button>
              )}
            </nav>
          </div>
          {found.totals ? (
            <>
              <Table day={found} />
              {found.nutrients && <Estimated nutrients={found.nutrients} />}
            </>
          ) : (
            <p className="muted">{t("noMeals")}</p>
          )}
        </>
      )}
    </>
  );
}
