// The data sources: the overview (which are connected, their status, which others there are), one source (its
// state in the server's words, what to fetch, where tasks go), and the questions asked before a source is
// connected, removed or its data deleted (AskPage.tsx). Uploading files is a page of the server.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { type FormEvent, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { useInFrame } from "../../app/links";
import { usePage } from "../../app/page";
import { Html } from "../../ui/Html";
import { Icon } from "../../ui/Icon";
import { Said } from "../../ui/Said";
import {
  SOURCES_KEY,
  type Source,
  type SourceCard,
  saveDataTypes,
  sourceQuery,
  sourcesQuery,
  switchSource,
  syncNow,
  takeSaid,
} from "./api";
import { messages } from "./messages";
import { Loading } from "./parts";
import { WriteSettings } from "./WriteSettings";

const t = translator(messages);
const SOURCES = "/sources/";
const brand = () => ({ brand: boot().brand });
const MARK: Record<string, string> = { ok: "✓", pending: "…", available: "+", failing: "✕", paused: "‖" };
type Outcome = Parameters<typeof Said>[0]["outcome"];

function Logo({ logo, icon }: { logo: string; icon: string }) {
  return (
    <span className="module-logo" aria-hidden="true">
      {logo ? <img src={logo} alt="" /> : <Icon name={icon} />}
    </span>
  );
}

function Status({ status, text }: { status: string; text: string }) {
  return (
    <span className={`module-status module-status--${status}`}>
      <span aria-hidden="true">{MARK[status] ?? "!"}</span> {text}
    </span>
  );
}

/** What was said on the page before (connected, removed, deleted): shown once. */
function useSaid() {
  return useState<Outcome>(() => {
    const said = takeSaid();
    return said.length ? { saved: true, said } : undefined;
  });
}

/** A source of files: on or off for "+ Enter" right on its tile (request, 2026-12-13; off keeps its data. */
function Switch({ card }: { card: SourceCard }) {
  const client = useQueryClient();
  const change = useMutation({
    mutationFn: () => switchSource(card.source, card.switch !== "on"),
    onSuccess: () => void client.invalidateQueries({ queryKey: SOURCES_KEY }),
  });
  return (
    <button
      type="button"
      className={card.switch === "on" ? "button-secondary button-small" : "button-small"}
      disabled={change.isPending}
      aria-label={t(card.switch === "on" ? "switchOffNamed" : "switchOnNamed", { name: card.name })}
      onClick={() => change.mutate()}
    >
      {t(card.switch === "on" ? "switchOff" : "switchOn")}
    </button>
  );
}

function Module({ card }: { card: SourceCard }) {
  if (!card.switch) return <Tile card={card} />;
  return (
    <div className="module-with-switch">
      <Tile card={card} />
      <Switch card={card} />
    </div>
  );
}

function Tile({ card }: { card: SourceCard }) {
  return (
    <Link className={`module module--${card.status}`} to="/sources/$source/" params={{ source: card.source }}>
      <Logo logo={card.logo} icon={card.icon} />
      <span className="module-body">
        <span className="module-name">{card.name}</span>
        {card.status === "available" ? (
          <span className="module-summary">{card.summary}</span>
        ) : (
          <Status status={card.status} text={card.status_text} />
        )}
        <span className="module-meta">
          {card.lines.map((line, n) => (
            <span key={line}>
              {n > 0 && <br />}
              {line}
            </span>
          ))}
        </span>
      </span>
    </Link>
  );
}

export function SourcesPage() {
  const query = useQuery(sourcesQuery());
  const [said] = useSaid();
  usePage(t("sources"));
  const page = query.data;
  return (
    <>
      <h1>{t("sources")}</h1>
      <p className="lead-muted">
        {t("lead", brand())} {page && <a href={page.order}>{t("whichCounts")}</a>}
      </p>
      <Said outcome={said} />
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {page && (
        <>
          <h2>{t("yours")}</h2>
          {page.connected.length > 0 ? (
            <div className="modules">
              {page.connected.map((card) => (
                <Module key={card.source} card={card} />
              ))}
            </div>
          ) : (
            <p>{t("noneYet")}</p>
          )}
          {page.available.length > 0 && (
            <>
              <h2>{t("more")}</h2>
              <div className="modules">
                {page.available.map((card) => (
                  <Module key={card.source} card={card} />
                ))}
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}

function Tasks({ tasks }: { tasks: NonNullable<Source["tasks"]> }) {
  // where the tasks go is chosen with the other settings of the source (ADR-0170, WriteSettings)
  return (
    <section className="source" id="kindly-tasks">
      <h2>{t("tasksFrom", brand())}</h2>
      <Html html={tasks.intro} />
      {tasks.created && (
        <>
          <h3>{t("createdBy", brand())}</h3>
          <Html html={tasks.created} />
        </>
      )}
    </section>
  );
}

function DataTypes({ page, onDone }: { page: Source; onDone: (outcome: Outcome) => void }) {
  const [on, setOn] = useState(() => page.choices.filter((choice) => choice.on).map((choice) => choice.name));
  const save = useMutation({ mutationFn: () => saveDataTypes(page.source, on), onSuccess: onDone });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };
  return (
    <section className="source">
      <h2>{t("dataTypes")}</h2>
      <div className="data-types">
        <p className="muted">{t("dataTypesNote", brand())}</p>
        <form onSubmit={submit}>
          <ul className="data-type-list">
            {page.choices.map((choice) => (
              <li key={choice.name}>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={on.includes(choice.name)}
                    onChange={(event) =>
                      setOn(event.target.checked ? [...on, choice.name] : on.filter((name) => name !== choice.name))
                    }
                  />{" "}
                  <strong>{choice.label}</strong>
                </label>
                <span className="data-type-text">
                  {choice.description} {!choice.mapped && <em>{t("notMapped")}</em>} {choice.needs}{" "}
                  {choice.stored && (
                    <small className="muted">
                      {choice.stored}
                      {choice.delete && (
                        <>
                          {" "}
                          · <a href={choice.delete}>{t("deleteStored")}</a>
                        </>
                      )}
                    </small>
                  )}
                </span>
              </li>
            ))}
          </ul>
          <button type="submit" className="button-small" disabled={save.isPending}>
            {t("save")}
          </button>
        </form>
      </div>
    </section>
  );
}

function Shown({ page }: { page: Source }) {
  const client = useQueryClient();
  const [said, setSaid] = useSaid();
  const done = (outcome: Outcome) => {
    setSaid(outcome);
    void client.invalidateQueries({ queryKey: SOURCES_KEY });
  };
  const sync = useMutation({ mutationFn: () => syncNow(page.source), onSuccess: done });
  const section = (title: string, html: string) =>
    html && (
      <section className="source">
        <h2>{title}</h2>
        <Html html={html} />
      </section>
    );
  const actions = (
    <div className="actions">
      {page.actions.map((action) =>
        action.kind === "sync" ? (
          <button key={action.label} type="button" disabled={sync.isPending} onClick={() => sync.mutate()}>
            {action.label}
          </button>
        ) : (
          <a key={action.label} className={action.main ? "button" : undefined} href={action.href}>
            {action.label}
          </a>
        ),
      )}
    </div>
  );
  return (
    <>
      <header className="module-head">
        <Logo logo={page.logo} icon={page.icon} />
        <div>
          <h1>{page.name}</h1>
          <p className="muted">{page.summary}</p>
          <Status status={page.status} text={page.status_text} />
        </div>
      </header>
      <Said outcome={said} />
      {sync.isError && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      <Html html={page.problems} />
      {page.connected ? (
        <>
          <section className="source">
            <h2>{t("connection")}</h2>
            <Html html={page.connection} />
            {actions}
          </section>
          {page.written && <Html as="section" className="source" html={page.written} />}
          {page.write_settings.length > 0 && (
            <WriteSettings
              key={JSON.stringify(page.write_settings.map((s) => s.value))}
              settings={page.write_settings}
              source={page.source}
              onDone={done}
            />
          )}
          {page.tasks && <Tasks tasks={page.tasks} />}
          {section(t("latest"), page.latest)}
          {page.file_source && (
            <section className="source">
              <h2>{t("devices")}</h2>
              <Html html={page.devices} />
              <p>
                <a href={page.device_add}>{t("addDevice")}</a>
              </p>
              <Html html={page.counts} />
            </section>
          )}
          {section(t("perType"), page.states)}
          {page.choices.length > 0 && (
            <DataTypes
              key={page.choices.map((choice) => `${choice.name}:${choice.on}`).join(",")}
              page={page}
              onDone={done}
            />
          )}
          {section(t("runs"), page.runs)}
        </>
      ) : (
        <section className="source">
          <Html html={page.intro} />
          {page.kept_data && (
            <p>
              <small>
                {t("keptData")} <a href={page.kept_data}>{t("deleteKept")}</a>
              </small>
            </p>
          )}
          {actions}
        </section>
      )}
    </>
  );
}

export function SourcePage({ source }: { source: string }) {
  const query = useQuery(sourceQuery(source));
  const inFrame = useInFrame();
  const page = query.data;
  usePage(page ? `${page.name} · ${t("sources")}` : t("sources"));
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: only catches clicks on links inside, to follow them in the app
    // biome-ignore lint/a11y/useKeyWithClickEvents: links are followed by the keyboard as clicks
    <div onClick={inFrame}>
      <p className="back-link">
        <Link to={SOURCES}>{t("back")}</Link>
      </p>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {page && <Shown key={source} page={page} />}
    </div>
  );
}
