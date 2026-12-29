// Manual entries (ADR-0040): every value a source delivers can be entered by hand, one section per area; own
// entries count first on their day. Below, the last entries with what kindly calculated from them.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { dayAndClock } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { deleteOwn, OWN_KEY, type OwnEntries, ownQuery } from "./api";
import { messages } from "./messages";
import { Section } from "./Section";

const t = translator(messages);

function Last({ found }: { found: OwnEntries }) {
  const client = useQueryClient();
  const remove = useMutation({
    mutationFn: deleteOwn,
    onSuccess: () => client.invalidateQueries({ queryKey: OWN_KEY }),
  });
  return (
    <details className="entry-area">
      <summary>
        <strong>{t("lastEntries")}</strong>
      </summary>
      <Said outcome={remove.data} />
      {remove.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      <table>
        <thead>
          <tr>
            <th scope="col">{t("date")}</th>
            <th scope="col">{t("values")}</th>
            <th scope="col">
              <span className="visually-hidden">{t("actions")}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {found.rows.map((row) => {
            const at = row.at ? dayAndClock(row.at) : "–";
            return (
              <tr key={row.id}>
                <td>{at}</td>
                <td>{row.items.join(" · ")}</td>
                <td className="action-row">
                  <button
                    type="button"
                    className="link-button danger"
                    aria-label={t("deleteOf", { at })}
                    disabled={remove.isPending}
                    onClick={() => remove.mutate(row.id)}
                  >
                    {t("delete")}
                  </button>
                </td>
              </tr>
            );
          })}
          {found.rows.length === 0 && (
            <tr>
              <td colSpan={3}>{t("none")}</td>
            </tr>
          )}
        </tbody>
      </table>
    </details>
  );
}

export function OwnPage() {
  const query = useQuery(ownQuery());
  usePage(t("title"));
  const found = query.data;
  // a link can open one area: ?open=vitals (as the tiles of "+ Enter" do)
  const opened = new URLSearchParams(window.location.search).get("open");
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!found && query.isPending && <p className="muted">{t("loading")}</p>}
      {found && (
        <>
          {found.sections.map((section) => (
            <Section
              key={section.area}
              section={section}
              today={found.today}
              profile={found.profile}
              open={section.area === opened}
            />
          ))}
          <details className="entry-area">
            <summary>
              <strong>{t("lab")}</strong> <span className="muted">{t("labWith")}</span>
            </summary>
            <p>
              <a href={found.lab}>{t("toLab")}</a>
            </p>
          </details>
          <Last found={found} />
        </>
      )}
    </>
  );
}
