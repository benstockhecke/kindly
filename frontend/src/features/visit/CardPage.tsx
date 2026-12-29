// The emergency card (ADR-0052): what helpers need to know when the person cannot speak for themselves, printed
// in the size of a bank card. The medications come from the medication plan, whom to call from the address
// book. It does not replace the emergency data on the health card or a living will, which the page says.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { CARD_KEY, type CardData, type CardIn, cardQuery, saveCard } from "./api";
import { messages } from "./messages";

const t = translator(messages);
type TextField = "allergies" | "conditions" | "implants" | "donor" | "other";

function CardForm({ card, busy, onSave }: { card: CardData; busy: boolean; onSave: (body: CardIn) => void }) {
  const id = useId();
  const [values, setValues] = useState<CardIn>({
    blood_group: card.blood_group,
    allergies: card.allergies,
    conditions: card.conditions,
    implants: card.implants,
    donor: card.donor,
    other: card.other,
    contacts: card.contacts.filter((contact) => contact.chosen).map((contact) => contact.id),
  });
  const set = <K extends keyof CardIn>(key: K, value: CardIn[K]) =>
    setValues((before) => ({ ...before, [key]: value }));
  const text = (key: TextField, label: string, hint: string, max = 1000) => (
    <p>
      <label htmlFor={`${id}-${key}`}>{label}</label>
      <input
        type="text"
        id={`${id}-${key}`}
        maxLength={max}
        placeholder={hint}
        value={values[key]}
        onChange={(event) => set(key, event.target.value)}
      />
    </p>
  );
  return (
    <form
      className="plan-add no-print diary-card"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      <p>
        <label htmlFor={`${id}-blood`}>{t("bloodGroup")}</label>
        <select
          id={`${id}-blood`}
          value={values.blood_group}
          onChange={(event) => set("blood_group", event.target.value)}
        >
          <option value="">{t("unknown")}</option>
          {card.blood_groups.map((group) => (
            <option key={group} value={group}>
              {group}
            </option>
          ))}
        </select>
      </p>
      {text("allergies", t("allergies"), t("allergiesHint"))}
      {text("conditions", t("conditions"), t("conditionsHint"))}
      {text("implants", t("implants"), t("implantsHint"))}
      {text("donor", t("donor"), t("donorHint"), 200)}
      {text("other", t("other"), t("otherHint"))}
      <fieldset>
        <legend>{t("whomToCall")}</legend>
        {card.contacts.map((contact) => (
          <span key={contact.id}>
            <label className="inline-label">
              <input
                type="checkbox"
                checked={values.contacts.includes(contact.id)}
                onChange={(event) =>
                  set(
                    "contacts",
                    event.target.checked
                      ? [...values.contacts, contact.id]
                      : values.contacts.filter((pk) => pk !== contact.id),
                  )
                }
              />{" "}
              {contact.name}
              {contact.phone && ` (${contact.phone})`}
            </label>
            <br />
          </span>
        ))}
        {card.contacts.length === 0 && (
          <p className="muted">
            {t("bookEmpty")} <a href="/contacts/">{t("addressBook")}</a>
          </p>
        )}
      </fieldset>
      <p className="muted small">{t("medsFromPlan")}</p>
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function CardPage() {
  const client = useQueryClient();
  const query = useQuery(cardQuery());
  usePage(t("card"));
  const [changing, setChanging] = useState(false);
  const save = useMutation({
    mutationFn: (body: CardIn) => saveCard(body),
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: CARD_KEY });
      if (outcome.saved) setChanging(false);
    },
  });
  const card = query.data;
  const calls = card?.contacts.filter((contact) => contact.chosen) ?? [];
  const entry = (label: string, value: string) =>
    value && (
      <>
        <dt>{label}</dt>
        <dd>{value}</dd>
      </>
    );
  return (
    <>
      <div className="no-print">
        <h1>{t("card")}</h1>
        <p className="lead-muted">{t("cardLead")}</p>
        {query.isError && (
          <p className="callout callout--problem" role="alert">
            {t("failed")}{" "}
            <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
              {t("retry")}
            </button>
          </p>
        )}
        {!card && query.isPending && <p className="muted">{t("loading")}</p>}
        <Said outcome={save.data} />
        {save.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
      </div>
      {card?.has_card && (
        <>
          {/* printed in the size of a bank card with a cutting line (DR-25) */}
          <article className="emergency-card">
            <h2>{t("emergencyInfo")}</h2>
            <p>
              <strong>{card.who}</strong>
            </p>
            <dl>
              {entry(t("bloodGroup"), card.blood_group)}
              {entry(t("allergies"), card.allergies)}
              {entry(t("conditions"), card.conditions)}
              {entry(t("implants"), card.implants)}
              {(card.medications || card.supplements) && (
                <>
                  <dt>{t("medsAndSupplements")}</dt>
                  <dd>
                    {card.medications}
                    {card.medications && card.supplements && <br />}
                    {card.supplements && (
                      <>
                        <span className="muted">{t("supplements")}:</span> {card.supplements}
                      </>
                    )}
                  </dd>
                </>
              )}
              {entry(t("donor"), card.donor)}
              {entry(t("other"), card.other)}
              {calls.length > 0 && (
                <>
                  <dt>{t("pleaseCall")}</dt>
                  <dd>
                    {calls.map((contact, n) => (
                      <span key={contact.id}>
                        {n > 0 && "; "}
                        {contact.name}
                        {contact.phone && (
                          <>
                            {" "}
                            <a href={`tel:${contact.phone.replace(/ /g, "")}`}>{contact.phone}</a>
                          </>
                        )}
                      </span>
                    ))}
                  </dd>
                </>
              )}
            </dl>
            <p className="print-only emergency-source">{card.source}</p>
          </article>
          <p className="print-only print-cut">{t("cut")}</p>
          <p className="no-print">
            <button type="button" onClick={() => window.print()}>
              {t("print")}
            </button>{" "}
            {!changing && (
              <button type="button" className="button-secondary" onClick={() => setChanging(true)}>
                {t("change")}
              </button>
            )}
          </p>
        </>
      )}
      {card && (changing || !card.has_card) && <CardForm card={card} busy={save.isPending} onSave={save.mutate} />}
    </>
  );
}
