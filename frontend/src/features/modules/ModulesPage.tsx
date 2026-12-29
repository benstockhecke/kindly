// "Modules and packages" (ADR-0058): kindly shows only what the person uses. Packages as a start (with a guided
// question what occupies the person), single modules to switch on or off, what the connected sources fill, and a
// module another page needs. After every change the page is loaded again: menu and tabs follow the modules.
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { type FormEvent, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Icon } from "../../ui/Icon";
import { type Asked, type Modules, modulesQuery, act as send } from "./api";
import { messages } from "./messages";
import { type Act, Fed, PackageCard } from "./PackageCard";

const t = translator(messages);
const HERE = "/settings/modules/";
const brand = () => ({ brand: boot().brand });
type Shared = { page: Modules; act: Act; busy: boolean };

function Missing({ page, act, busy }: Shared) {
  const [consent, setConsent] = useState(false);
  const missing = page.missing;
  if (!missing) return null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    act({ action: "on", module: missing.key, consent });
  };
  return (
    <form className="callout" onSubmit={submit}>
      <Icon name={missing.icon} /> {t("isOff", { name: missing.name })}{" "}
      <span className="muted">{missing.description}</span>
      {missing.consent && (
        <>
          <br />
          <label className="inline-label">
            <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />{" "}
            {page.consent_text}
          </label>
          <br />
        </>
      )}{" "}
      <button type="submit" className="button-small" disabled={busy}>
        {t("onNow")}
      </button>
    </form>
  );
}

function Recommendation({ item, act, busy }: { item: Modules["recommended"][number]; act: Act; busy: boolean }) {
  const [consent, setConsent] = useState(false);
  return (
    <div className="callout recommend">
      <p>
        <Icon name={item.icon} /> {t("recommends", { who: item.by, name: item.name })}{" "}
        <span className="muted">{item.description}</span>
      </p>
      <div className="inline-form">
        {item.consent && (
          <label className="inline-label">
            <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />{" "}
            {t("readNote")}
          </label>
        )}{" "}
        <button
          type="button"
          className="button-small"
          disabled={busy}
          onClick={() => act({ action: "package", package: item.key, consent })}
        >
          {t("addPackage")}
        </button>{" "}
        <button
          type="button"
          className="link-button"
          disabled={busy}
          onClick={() => act({ action: "decline", uid: item.uid })}
        >
          {t("notNow")}
        </button>
      </div>
    </div>
  );
}

function FromSources({ page, act, busy }: Shared) {
  if (page.sources.length === 0)
    return (
      <p className="muted small">
        <Icon name="plug" /> {t("noSource")} <a href={page.connect}>{t("connect")}</a>
      </p>
    );
  return (
    <section className="callout from-sources" aria-labelledby="from-sources-title">
      <p id="from-sources-title">
        <Icon name="plug" /> <strong>{t("withSources", { names: page.sources.join(", ") })}</strong>
      </p>
      {page.from_sources.length > 0 ? (
        <>
          <p className="small">{t("theseShow")}</p>
          <div className="chips-line">
            {page.from_sources.map((chip) =>
              chip.on ? (
                <span key={chip.key} className="chip-toggle chip-fixed is-on" title={chip.sources.join(", ")}>
                  <Icon name="check" />
                  {chip.name}
                  <Fed sources={chip.sources} />
                </span>
              ) : (
                <button
                  key={chip.key}
                  type="button"
                  className="chip-toggle"
                  title={`${t("tapOn")} · ${chip.sources.join(", ")}`}
                  disabled={busy}
                  onClick={() =>
                    act({ action: "on", module: chip.key, next: window.location.pathname + window.location.search })
                  }
                >
                  <Icon name="plus" />
                  {chip.name}
                  <Fed sources={chip.sources} />
                </button>
              ),
            )}
          </div>
          <p className="muted small">
            <span className="fed-mark" aria-hidden="true">
              <Icon name="plug" />
            </span>{" "}
            {t("marks")}
          </p>
        </>
      ) : (
        <p className="small muted">{t("nothingShown")}</p>
      )}
    </section>
  );
}

function Guided({ page, act, busy, asked }: Shared & { asked: Asked }) {
  const [concern, setConcern] = useState(page.chosen);
  const [age, setAge] = useState(page.age);
  const toggle = (key: string, on: boolean) =>
    setConcern(on ? [...concern, key] : concern.filter((other) => other !== key));
  return (
    <details className="diary-card guided" open={page.first_time || page.asked || undefined}>
      <summary>
        <span className="h2-like">{t("whatOccupies")}</span>{" "}
        <span className="muted small">{t("suggests", brand())}</span>
      </summary>
      <div>
        <fieldset className="trigger-pick">
          <legend>{t("chooseAll")}</legend>
          <div className="tag-choices">
            {page.concerns.map((choice) => (
              <label key={choice.key} className="tag-choice">
                <input
                  type="checkbox"
                  checked={concern.includes(choice.key)}
                  onChange={(event) => toggle(choice.key, event.target.checked)}
                />{" "}
                {choice.label}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="segmented">
          <legend>{t("yourAge")}</legend>
          {page.ages.map((choice) => (
            <label key={choice.key}>
              <input type="radio" name="age" checked={age === choice.key} onChange={() => setAge(choice.key)} />
              <span>{choice.label}</span>
            </label>
          ))}
        </fieldset>
        <Link
          className="button button-small"
          to={HERE}
          search={{ ...(asked.package ? { package: asked.package } : {}), concern, age }}
          hash="suggested"
        >
          {t("suggest")}
        </Link>
      </div>
      {page.asked && (
        <div id="suggested">
          {page.suggested.length > 0 ? (
            <>
              <p>
                <strong>{t("ourSuggestion")}</strong>
              </p>
              <div className="package-grid">
                {page.suggested.map((card) => (
                  <PackageCard key={card.key} card={card} highlight={false} act={act} busy={busy} />
                ))}
              </div>
            </>
          ) : (
            <p className="muted">{t("chooseOne")}</p>
          )}
        </div>
      )}
    </details>
  );
}

function Count({ on }: { on: number }) {
  if (!on) return null;
  return (
    <span className="chip-static is-on">
      <Icon name="check" />
      {t("nOn", { n: on })}
    </span>
  );
}

function Packages(props: Shared & { asked: Asked }) {
  const { page, act, busy } = props;
  const cards = (list: Modules["loose"]) =>
    list.map((card) => (
      <PackageCard key={card.key} card={card} highlight={page.highlight === card.key} act={act} busy={busy} />
    ));
  return (
    <>
      <Guided {...props} />
      <div className="package-grid">{cards(page.loose)}</div>
      {page.groups.map((group) => (
        <details key={group.name} className="package-group" name="package-groups" open={group.open || undefined}>
          <summary>
            <Icon name={group.icon} /> <span className="h2-like">{group.name}</span>{" "}
            <span className="muted small">{group.packages.map((card) => card.name).join(" · ")}</span>{" "}
            <Count on={group.on} />
          </summary>
          <div className="package-grid">{cards(group.packages)}</div>
        </details>
      ))}
      <p className="muted small">
        <Link to={HERE} search={{ tab: "modules" }}>
          {t("switchSingle")} →
        </Link>
      </p>
    </>
  );
}

function Single({ page, act, busy }: Shared) {
  const [on, setOn] = useState(() =>
    page.areas.flatMap((area) => area.modules.filter((row) => row.on).map((row) => row.key)),
  );
  const [consent, setConsent] = useState(false);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    act({ action: "save", module: on, consent });
  };
  return (
    <form onSubmit={submit}>
      {page.areas.map((area) => (
        <details key={area.name} className="package-group" name="module-groups">
          <summary>
            <Icon name={area.icon} /> <span className="h2-like">{area.name}</span>{" "}
            <span className="muted small">{area.modules.map((row) => row.name).join(" · ")}</span>{" "}
            <Count on={area.on} />
          </summary>
          <fieldset className="module-group">
            <legend className="visually-hidden">{area.name}</legend>
            {area.modules.map((row) => (
              <label key={row.key} className="module-row">
                <input
                  type="checkbox"
                  checked={on.includes(row.key)}
                  onChange={(event) =>
                    setOn(event.target.checked ? [...on, row.key] : on.filter((key) => key !== row.key))
                  }
                />
                <span className="module-icon">
                  <Icon name={row.icon} />
                </span>
                <span>
                  <strong>{row.name}</strong>
                  <Fed sources={row.sources} />
                  {row.advanced && <span className="badge"> {t("advanced")}</span>}
                  <br />
                  <span className="muted small">{row.description}</span>
                  {row.packages && (
                    <>
                      <br />
                      <span className="muted small">
                        {t("inPackages")}: {row.packages}
                      </span>
                    </>
                  )}
                </span>
              </label>
            ))}
          </fieldset>
        </details>
      ))}
      {page.consent_needed && (
        <p id="consent" className="small">
          <label className="inline-label">
            <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />{" "}
            {t("skills")} {page.consent_text}
          </label>
        </p>
      )}
      <p className="muted small">{t("always")}</p>
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function ModulesPage({ asked }: { asked: Asked }) {
  const query = useQuery(modulesQuery(asked));
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  usePage(t("title"));
  const page = query.data;
  const act: Act = (values) => {
    setBusy(true);
    setFailed(false);
    send(values).catch(() => {
      setBusy(false);
      setFailed(true);
    });
  };
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead", brand())}</p>
      {query.isPending && <p className="muted">{t("loading")}</p>}
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {failed && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      {page && (
        <>
          <Missing page={page} act={act} busy={busy} />
          {page.recommended.map((item) => (
            <Recommendation key={item.uid} item={item} act={act} busy={busy} />
          ))}
          <FromSources page={page} act={act} busy={busy} />
          <nav className="sub-tabs" aria-label={t("sections")}>
            <Link
              to={HERE}
              search={{}}
              aria-current={page.tab === "packages" ? "page" : undefined}
              activeOptions={{ exact: true, includeSearch: true }}
            >
              {t("packages")}
            </Link>
            <Link
              to={HERE}
              search={{ tab: "modules" }}
              aria-current={page.tab === "modules" ? "page" : undefined}
              activeOptions={{ exact: true, includeSearch: true }}
            >
              {t("single")}
            </Link>
          </nav>
          {page.tab === "packages" ? (
            <Packages key={`${page.chosen.join(",")}-${page.age}`} page={page} act={act} busy={busy} asked={asked} />
          ) : (
            <Single page={page} act={act} busy={busy} />
          )}
        </>
      )}
    </>
  );
}
