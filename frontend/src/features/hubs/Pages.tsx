// The hub pages (ADR-0059, ADR-0067): "+ Enter" with everything the person can note, and "My topics" when there
// is more than one (one topic alone: the server leads straight to its page). Which tiles there are depends on
// what the person switched on; the server decides that.
import { type UseQueryResult, useQuery } from "@tanstack/react-query";
import { dayAndMonth } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type StatusTile, Tiles } from "../../ui/Tiles";
import { type Entry, entryQuery, topicsQuery } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function State({ query }: { query: UseQueryResult<unknown> }) {
  if (query.isError)
    return (
      <p className="callout callout--problem" role="alert">
        {t("failed")}{" "}
        <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
          {t("retry")}
        </button>
      </p>
    );
  return query.isPending ? <p className="muted">{t("loading")}</p> : null;
}

type EntryTile = Entry["groups"][number]["tiles"][number];

/** What a tile says about today (E3): "today ✓ 07:40", "2 of 3" for the medications, "last 3 Dec" for an upload. */
function withStatus(tile: EntryTile): StatusTile {
  if (tile.due != null && tile.done != null && tile.done < tile.due) {
    const status = t("doneOf", { done: tile.done, due: tile.due });
    return { ...tile, status, said: t("doneOfSaid", { done: tile.done, due: tile.due }) };
  }
  if (tile.today)
    return { ...tile, status: t("todayAt", { at: tile.today }), said: t("todayAtSaid", { at: tile.today }) };
  if (tile.last) {
    const day = dayAndMonth(tile.last);
    return { ...tile, status: t("lastImport", { day }), said: t("lastImportSaid", { day }) };
  }
  return tile;
}

export function EntryPage() {
  const query = useQuery(entryQuery());
  usePage(t("enter"));
  const hub = query.data;
  return (
    <>
      <h1>{t("whatToNote")}</h1>
      <State query={query} />
      {hub && hub.recent.length > 0 && (
        <section className="hub-group" aria-labelledby="entry-recent">
          <h2 className="hub-subtitle" id="entry-recent">
            {t("recent")}
          </h2>
          <Tiles compact tiles={hub.recent.map(withStatus)} />
        </section>
      )}
      {hub?.grouped &&
        hub.groups.map((group) => (
          <section key={group.key} className="hub-group" aria-labelledby={`entry-${group.key}`}>
            <h2 className="hub-subtitle" id={`entry-${group.key}`}>
              {group.title}
            </h2>
            {group.key === "upload" && <p className="muted small">{t("uploadNote")}</p>}
            <Tiles compact tiles={group.tiles.map(withStatus)} />
          </section>
        ))}
      {hub && !hub.grouped && <Tiles compact tiles={hub.groups.flatMap((group) => group.tiles).map(withStatus)} />}
      {hub && (
        <p className="muted small">
          {t("missing")} <a href={hub.modules}>{t("modules")}</a>
        </p>
      )}
    </>
  );
}

export function TopicsPage() {
  const query = useQuery(topicsQuery());
  usePage(t("topics"));
  const hub = query.data;
  return (
    <>
      <h1>{t("topics")}</h1>
      <State query={query} />
      {hub && hub.tiles.length > 0 && (
        <>
          <Tiles tiles={hub.tiles} />
          <p className="muted small">
            <a href={hub.modules}>{t("changeTopics")}</a>
          </p>
        </>
      )}
      {hub && hub.tiles.length === 0 && (
        <>
          <p>{t("noTopic")}</p>
          <p>
            <a className="button" href={hub.modules}>
              {t("chooseTopics")}
            </a>
          </p>
        </>
      )}
    </>
  );
}
