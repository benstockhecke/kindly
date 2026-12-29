// The laboratory values the person entered from their reports, as entered, with the report's own reference range
// and a neutral mark below or above it (no assessment). Entering and changing are pages of the server.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { boot } from "../../app/boot";
import { numericDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { deleteLab, LAB_KEY, labQuery, takeTold } from "./api";
import { messages } from "./messages";
import { NotSaved, State } from "./Shared";

const t = translator(messages);

export function LabPage() {
  const client = useQueryClient();
  const query = useQuery(labQuery());
  usePage(t("lab"));
  const remove = useMutation({
    mutationFn: deleteLab,
    onSuccess: () => client.invalidateQueries({ queryKey: LAB_KEY }),
  });
  const [told] = useState(takeTold); // what the form said after saving, once
  const list = query.data;
  return (
    <>
      <h1>{t("lab")}</h1>
      <p>{t("labLead", { brand: boot().brand })}</p>
      <State query={query} />
      {list && (
        <>
          <p>
            <Link to="/values/lab/new/">{t("enterValue")}</Link>
          </p>
          <Said outcome={remove.data ?? told} />
          <NotSaved failed={remove.isError} />
          {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a wide table scrolls by keyboard */}
          <section className="table-scroll" tabIndex={0} aria-label={t("lab")}>
            <table>
              <thead>
                <tr>
                  <th scope="col">{t("date")}</th>
                  <th scope="col">{t("quantity")}</th>
                  <th scope="col">{t("entered")}</th>
                  <th scope="col">{t("reference")}</th>
                  <th scope="col">
                    <span className="visually-hidden">{t("actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {list.rows.map((row) => (
                  <tr key={row.id}>
                    <td>{numericDay(row.day)}</td>
                    <td>
                      {row.history ? <a href={row.history}>{row.name}</a> : row.name}
                      {row.note && (
                        <>
                          <br />
                          <small className="muted lab-note">{row.note}</small>
                        </>
                      )}
                    </td>
                    <td>
                      {row.entered}
                      {row.flag && <span className="badge"> {t(row.flag)}</span>}
                    </td>
                    <td>{row.reference || "–"}</td>
                    <td className="action-row">
                      <Link to="/values/lab/$pk/" params={{ pk: String(row.id) }}>
                        {t("change")}
                      </Link>
                      <button
                        type="button"
                        className="link-button danger"
                        aria-label={t("deleteNamed", { name: row.name, day: numericDay(row.day) })}
                        disabled={remove.isPending}
                        onClick={() => remove.mutate(row.id)}
                      >
                        {t("delete")}
                      </button>
                    </td>
                  </tr>
                ))}
                {list.rows.length === 0 && (
                  <tr>
                    <td colSpan={5}>{t("noLab")}</td>
                  </tr>
                )}
              </tbody>
            </table>
          </section>
        </>
      )}
    </>
  );
}
