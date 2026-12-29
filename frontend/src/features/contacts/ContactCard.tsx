// One contact as a card: who it is and how to reach them, whether a professional keeps the details up to date
// themselves, and "Change": role, note, the crisis plan, and for an own contact its details.
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { AddressBook, Contact, ContactIn } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export interface CardActions {
  busy: boolean;
  edit: (id: number, body: Partial<ContactIn>) => void;
  change: (id: number, action: "unlink" | "delete") => void;
}

export function ContactCard({
  contact,
  roles,
  actions,
}: {
  contact: Contact;
  roles: AddressBook["roles"];
  actions: CardActions;
}) {
  const id = useId();
  const [values, setValues] = useState({
    name: contact.name,
    organisation: contact.organisation,
    phone: contact.phone,
    email: contact.email,
    address: contact.address,
    role: contact.role,
    note: contact.note,
    in_crisis_plan: contact.in_crisis_plan,
  });
  const set = (key: keyof typeof values, value: string | boolean) =>
    setValues((before) => ({ ...before, [key]: value }));
  const text = (
    key: "name" | "organisation" | "phone" | "email" | "address" | "note",
    label: string,
    type = "text",
    max?: number,
  ) => (
    <p>
      <label htmlFor={`${id}-${key}`}>{label}</label>{" "}
      <input
        type={type}
        id={`${id}-${key}`}
        maxLength={max}
        value={values[key]}
        onChange={(event) => set(key, event.target.value)}
      />
    </p>
  );
  return (
    <li className="contact-card">
      <div className="contact-head">
        <h3>{contact.name}</h3>
        {contact.linked && !contact.gone && (
          <span className="tag tag--ok" title={t("keepsCurrent")}>
            {t("account", { brand: boot().brand })}
          </span>
        )}
        {contact.gone && <span className="tag">{t("gone")}</span>}
      </div>
      <p className="muted">
        {contact.profession || contact.role_name}
        {contact.organisation && ` · ${contact.organisation}`}
      </p>
      <p>
        {contact.phone && <a href={`tel:${contact.phone.replace(/ /g, "")}`}>{contact.phone}</a>}
        {contact.phone && contact.email && " · "}
        {contact.email && <a href={`mailto:${contact.email}`}>{contact.email}</a>}
      </p>
      {contact.address && <p className="muted">{contact.address}</p>}
      {contact.note && <p className="muted">{contact.note}</p>}
      {contact.in_crisis_plan && <p className="topic-state">✓ {t("inCrisisPlan")}</p>}
      <details className="diary-more">
        <summary>{t("change")}</summary>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            actions.edit(contact.id, values);
          }}
        >
          {/* a linked contact's details come from the professional's account */}
          {!contact.linked && (
            <div className="entry-grid">
              {text("name", t("name"), "text", 120)}
              {text("organisation", t("practice"), "text", 120)}
              {text("phone", t("phone"), "tel", 40)}
              {text("email", t("email"), "email")}
              {text("address", t("address"), "text", 200)}
            </div>
          )}
          <div className="entry-grid">
            <p>
              <label htmlFor={`${id}-role`}>{t("role")}</label>{" "}
              <select id={`${id}-role`} value={values.role} onChange={(event) => set("role", event.target.value)}>
                {roles.map((choice) => (
                  <option key={choice.key} value={choice.key}>
                    {choice.label}
                  </option>
                ))}
              </select>
            </p>
            {text("note", t("note"), "text", 500)}
          </div>
          <p>
            <input
              type="checkbox"
              id={`${id}-crisis`}
              checked={values.in_crisis_plan}
              onChange={(event) => set("in_crisis_plan", event.target.checked)}
            />{" "}
            <label htmlFor={`${id}-crisis`} className="inline-label">
              {t("showInCrisisPlan")}
            </label>
          </p>
          <div className="contact-actions">
            <button type="submit" disabled={actions.busy}>
              {t("save")}
            </button>
            {contact.linked && (
              <button
                type="button"
                className="button-secondary"
                disabled={actions.busy}
                onClick={() => actions.change(contact.id, "unlink")}
              >
                {t("unlink")}
              </button>
            )}
            <button
              type="button"
              className="link-button"
              disabled={actions.busy}
              onClick={() => actions.change(contact.id, "delete")}
            >
              {t("delete")}
            </button>
          </div>
        </form>
      </details>
      {(contact.email || contact.linked) && (
        <p>
          <a href={`/sharing/new/?contact=${contact.id}`}>{t("share")}</a>
        </p>
      )}
    </li>
  );
}
