// The address book (ADR-0043): the people who accompany the person. Professionals with a kindly account keep
// their details up to date themselves; when they changed something, the page says what, until the person has
// seen it.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { AddContact } from "./AddContact";
import { CONTACTS_KEY, type Contact, changeContact, contactsQuery, editContact } from "./api";
import { type CardActions, ContactCard } from "./ContactCard";
import { messages } from "./messages";

const t = translator(messages);
const FIELD = {
  phone: "phone",
  email: "email",
  address: "address",
  organisation: "organisation",
  name: "name",
} as const;

export function ContactsPage() {
  const client = useQueryClient();
  const query = useQuery(contactsQuery());
  usePage(t("title"));
  const act = useMutation({
    mutationFn: (run: () => Promise<Outcome>) => run(),
    onSuccess: () => client.invalidateQueries({ queryKey: CONTACTS_KEY }),
  });
  const actions: CardActions = {
    busy: act.isPending,
    edit: (id, body) => act.mutate(() => editContact(id, body)),
    change: (id, action) => act.mutate(() => changeContact(id, action)),
  };
  const book = query.data;
  const list = (items: Contact[]) =>
    items.length > 0 ? (
      <ul className="contact-cards">
        {items.map((contact) => (
          // a card starts anew from what is stored after every change
          <ContactCard
            key={`${contact.id}-${JSON.stringify(contact)}`}
            contact={contact}
            roles={book?.roles ?? []}
            actions={actions}
          />
        ))}
      </ul>
    ) : (
      <p className="muted">{t("none")}</p>
    );
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead", { brand: boot().brand })}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!book && query.isPending && <p className="muted">{t("loading")}</p>}
      {book && (
        <>
          {book.professional
            .filter((contact) => contact.changes.length > 0)
            .map((contact) => (
              <div key={contact.id} className="callout">
                <p>
                  <strong>{t("changed", { name: contact.name })}</strong>
                </p>
                <ul>
                  {contact.changes.map((change) => (
                    <li key={change.field}>
                      {t(FIELD[change.field])}: {change.before && <s>{change.before}</s>}
                      {change.before && " → "}
                      {change.after || "–"}
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  className="button-small"
                  disabled={act.isPending}
                  onClick={() => act.mutate(() => changeContact(contact.id, "seen"))}
                >
                  {t("gotIt")}
                </button>
              </div>
            ))}
          <Said outcome={act.data} />
          {act.isError && (
            <p className="note" role="alert">
              {t("notSaved")}
            </p>
          )}
          <AddContact book={book} open={book.professional.length + book.private.length === 0} />
          <section>
            <h2>{t("professionals")}</h2>
            {list(book.professional)}
          </section>
          <section>
            <h2>{t("trusted")}</h2>
            {list(book.private)}
          </section>
        </>
      )}
    </>
  );
}
