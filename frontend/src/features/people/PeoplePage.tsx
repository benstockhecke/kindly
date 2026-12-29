// "People" (ADR-0059): a short overview of what happened lately. Who looked at shared data, the active shares,
// the contacts changed last, who shares with the person, and the notes for the next session.
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { numericDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Icon } from "../../ui/Icon";
import { type People, peopleQuery } from "./api";
import { messages } from "./messages";
import { Notes } from "./Notes";

const t = translator(messages);

function Card({ icon, title, children }: { icon: string; title: string; children: ReactNode }) {
  return (
    <section className="people-card">
      <h2>
        <Icon name={icon} /> {title}
      </h2>
      {children}
    </section>
  );
}

function Overview({ people }: { people: People }) {
  return (
    <div className="people-overview">
      <Card icon="eye" title={t("whoLooked")}>
        {people.accesses.length > 0 ? (
          <ul className="plain-list">
            {people.accesses.map((access) => (
              <li key={`${access.who}-${access.ago}`}>
                <strong>{access.who}</strong> <span className="muted">· {access.ago}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">{t("nobodyLooked")}</p>
        )}
      </Card>
      <Card icon="share-2" title={t("myShares")}>
        {people.shares.length > 0 ? (
          <ul className="plain-list">
            {people.shares.map((share) => (
              <li key={`${share.who}-${share.role}-${share.areas.join()}`}>
                <strong>{share.who}</strong>{" "}
                <span className="muted">
                  · {share.role}
                  {share.until && ` · ${t("until", { day: numericDay(share.until) })}`}
                </span>
                <br />
                <small className="muted">{share.areas.join(", ")}</small>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">{t("noShares")}</p>
        )}
        <p>
          <a href={people.sharing}>
            {people.shares_more > 0 &&
              `${t(people.shares_more === 1 ? "oneMore" : "more", { n: people.shares_more })} · `}
            {t("manageShares")}
          </a>
        </p>
      </Card>
      <Card icon="contact" title={t("addressBook")}>
        {people.contacts.length > 0 ? (
          <ul className="plain-list">
            {people.contacts.map((contact) => (
              <li key={`${contact.name}-${contact.organisation}`}>
                <strong>{contact.name}</strong>
                {contact.organisation && <span className="muted"> · {contact.organisation}</span>}
                <br />
                <small className="muted">
                  {contact.role}
                  {contact.in_crisis_plan && ` · ${t("inCrisisPlan")}`}
                </small>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">{t("noContacts")}</p>
        )}
        <p>
          <a href={people.address_book}>
            {people.contacts_total > 0
              ? t(people.contacts_total === 1 ? "allContactsOne" : "allContacts", { n: people.contacts_total })
              : t("addContact")}
          </a>
        </p>
      </Card>
      {people.received > 0 && (
        <Card icon="user-check" title={t("sharedWithMe")}>
          <p>
            {t(people.received === 1 ? "sharesOne" : "sharesMany", { n: people.received })}
            {people.proxy && ` ${t("mayAct")}`}
          </p>
          <p>
            <a href={people.shared_with_me}>{t("open")}</a>
          </p>
        </Card>
      )}
    </div>
  );
}

export function PeoplePage() {
  const query = useQuery(peopleQuery());
  usePage(t("title"));
  const people = query.data;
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
      {!people && query.isPending && <p className="muted">{t("loading")}</p>}
      {people && <Overview people={people} />}
      {people && people.note_targets.length > 0 && <Notes people={people} />}
    </>
  );
}
