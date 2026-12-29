// The values the worker read in a laboratory report (ADR-0044): each with the line it was read from, to compare
// with the document before taking it over. Ticked rows become laboratory values, changed ones replace theirs,
// unticked ones are removed again; comparison values a report prints for earlier days can be taken along.
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { type Refusal, useRefused } from "../../ui/Refused";
import type { Doc, TakeRow } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function FoundValues({
  doc,
  busy,
  refused = null,
  onTake,
  onRead,
}: {
  doc: Doc;
  busy: boolean;
  refused?: Refusal | null;
  onTake: (sampled: string, rows: TakeRow[]) => void;
  onRead: () => void;
}) {
  const [sampled, setSampled] = useState(doc.sampled);
  const { mark, reason } = useRefused(refused, "x", (field) => (field === "sampled" ? "date" : field));
  const [rows, setRows] = useState<TakeRow[]>(() =>
    doc.found.map((found) => ({
      index: found.index,
      take: found.checked,
      value: found.value,
      unit: found.unit || (found.units[0]?.key ?? ""),
      low: found.low,
      high: found.high,
      earlier: found.earlier.map((earlier) => earlier.choosable), // offered ticked, as before
    })),
  );
  const set = (n: number, change: Partial<TakeRow>) =>
    setRows((before) => before.map((row, at) => (at === n ? { ...row, ...change } : row)));
  const taken = doc.status === "taken";
  const brand = { brand: boot().brand };
  return (
    <section className="diary-card">
      <h2>{t("valuesIn")}</h2>
      {doc.skipped && (
        <p className="callout small">
          {doc.skipped} <a href="/values/lab/new/">{t("byHand")}</a>
        </p>
      )}
      {taken ? (
        <>
          <p className="topic-state">
            ✓ {doc.taken} <a href="/values/lab/">{t("labValues")}</a>
          </p>
          <p className="hint">{t("adjust", brand)}</p>
        </>
      ) : (
        <p className="hint">{doc.scanned ? t("fromScan") : t("fromText")}</p>
      )}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onTake(sampled, rows);
        }}
      >
        <p className="own-when">
          <label htmlFor="x-date">{t("sampled")}</label>{" "}
          <input
            type="date"
            id="x-date"
            required
            value={sampled}
            onChange={(event) => setSampled(event.target.value)}
            {...mark("sampled")}
          />
          {reason("sampled")}
        </p>
        {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
        <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
          <table className="lab-found">
            <thead>
              <tr>
                <th scope="col">{t("takenHead")}</th>
                <th scope="col">{t("value")}</th>
                <th scope="col" />
                <th scope="col">{t("unit")}</th>
                <th scope="col">{t("reference")}</th>
              </tr>
            </thead>
            <tbody>
              {doc.found.map((found, n) => {
                const row = rows[n];
                if (!row) return null;
                return (
                  <tr key={found.index} className={found.taken ? "is-taken" : undefined}>
                    <td>
                      <input
                        type="checkbox"
                        aria-label={found.name}
                        checked={row.take}
                        onChange={(event) => set(n, { take: event.target.checked })}
                      />
                    </td>
                    <th scope="row">
                      {found.name}
                      {taken && <span className="lab-state"> {found.taken ? `✓ ${t("taken")}` : t("notTaken")}</span>}
                      <br />
                      <span className="muted line-source">{found.line}</span>
                      {found.earlier.map((earlier, at) => (
                        <span key={earlier.text}>
                          <br />
                          {earlier.choosable ? (
                            <label className={`lab-earlier lab-earlier--${earlier.state}`}>
                              <input
                                type="checkbox"
                                checked={row.earlier[at] ?? false}
                                onChange={(event) =>
                                  set(n, {
                                    earlier: row.earlier.map((old, i) => (i === at ? event.target.checked : old)),
                                  })
                                }
                              />{" "}
                              {earlier.text}
                            </label>
                          ) : (
                            <span className={`lab-earlier lab-earlier--${earlier.state}`}>{earlier.text}</span>
                          )}
                        </span>
                      ))}
                    </th>
                    <td>
                      <input
                        type="text"
                        inputMode="decimal"
                        aria-label={`${t("value")}: ${found.name}`}
                        value={row.value}
                        onChange={(event) => set(n, { value: event.target.value })}
                      />
                    </td>
                    <td>
                      <select
                        aria-label={`${t("unit")}: ${found.name}`}
                        value={row.unit}
                        onChange={(event) => set(n, { unit: event.target.value })}
                      >
                        {found.units.map((unit) => (
                          <option key={unit.key} value={unit.key}>
                            {unit.label}
                          </option>
                        ))}
                      </select>
                      {!found.unit_ok && (
                        <>
                          <br />
                          <span className="muted">{t("unitUnknown")}</span>
                        </>
                      )}
                    </td>
                    <td className="nowrap">
                      <input
                        type="text"
                        inputMode="decimal"
                        aria-label={`${t("low")}: ${found.name}`}
                        value={row.low}
                        onChange={(event) => set(n, { low: event.target.value })}
                      />{" "}
                      –{" "}
                      <input
                        type="text"
                        inputMode="decimal"
                        aria-label={`${t("high")}: ${found.name}`}
                        value={row.high}
                        onChange={(event) => set(n, { high: event.target.value })}
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
        <button type="submit" disabled={busy}>
          {taken ? t("saveChanges") : t("takeChosen")}
        </button>
      </form>
      <p className="lab-reread">
        <button type="button" className="link-button" disabled={busy} onClick={onRead}>
          {t("readAgain")}
        </button>{" "}
        <span className="muted small">{t("takenStay")}</span>
      </p>
    </section>
  );
}
