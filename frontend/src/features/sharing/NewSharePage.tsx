// A new share: first with whom (the relation suggests what to share), then the form. Nothing is ticked in
// advance unless the person asks for the usual choice (Art. 25 (2) GDPR). An invitation goes to an account; a link
// with its access code is shown exactly once, on the next page.
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { type FormEvent, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Icon } from "../../ui/Icon";
import { Field, type FormValues, startValues } from "../../ui/ServerForm";
import { createShare, type NewQuery, type NewShare, newShareQuery, relationsQuery, tellNext } from "./api";
import { messages } from "./messages";
import { AccountOnly, FormErrors, Named, ScopeChoice, scopeValues } from "./ShareFields";

const t = translator(messages);
const SHARING = "/sharing/";
const NEW = "/sharing/new/";
const brand = () => ({ brand: boot().brand });

function Loading({ pending, failed, retry }: { pending: boolean; failed: boolean; retry: () => void }) {
  if (failed)
    return (
      <p className="callout callout--problem" role="alert">
        {t("failed")}{" "}
        <button type="button" className="button-secondary button-small" onClick={retry}>
          {t("retry")}
        </button>
      </p>
    );
  return pending ? <p className="muted">{t("loading")}</p> : null;
}

function Choose({ contact }: { contact: string }) {
  const query = useQuery(relationsQuery());
  usePage(t("newShare"));
  const group = (key: string) => (
    <div className="relation-grid">
      {query.data
        ?.filter((relation) => relation.group === key)
        .map((relation) => (
          <Link
            key={relation.key}
            className="relation"
            to={NEW}
            search={{ role: relation.key, ...(contact ? { contact: Number(contact) } : {}) }}
          >
            <span className="relation-name">{relation.name}</span>
          </Link>
        ))}
    </div>
  );
  return (
    <>
      <p className="back-link">
        <Link to={SHARING}>{t("back")}</Link>
      </p>
      <h1>{t("withWhom")}</h1>
      <p className="lead-muted">{t("withWhomLead")}</p>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      <h2>{t("professionals")}</h2>
      <h3>{t("medical")}</h3>
      {group("medical")}
      <h3>{t("counselling")}</h3>
      {group("counselling")}
      <h2>{t("relatives")}</h2>
      <p className="small muted">{t("relativesNote")}</p>
      {group("relative")}
      <h2>{t("close")}</h2>
      <p className="small muted">{t("closeNote")}</p>
      {group("private")}
    </>
  );
}

function ShareForm({ first, asked }: { first: NewShare; asked: NewQuery }) {
  const navigate = useNavigate();
  const [page, setPage] = useState(first);
  const [values, setValues] = useState<FormValues>(() => ({
    ...startValues(first.form.fields),
    ...scopeValues(first.scope),
  }));
  const change = (name: string, value: FormValues[string]) => setValues((before) => ({ ...before, [name]: value }));
  const fields = new Map(page.form.fields.map((field) => [field.name, field]));
  const send = useMutation({
    mutationFn: () => createShare(asked, { ...values, role: page.role }),
    onSuccess: async (answer) => {
      setPage(answer.page);
      if (answer.made === "link") await navigate({ to: "/sharing/new/link/" });
      else if (answer.made) {
        tellNext(answer.said);
        await navigate({ to: SHARING });
      }
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    send.mutate();
  };
  const kind = fields.get("kind");
  const account = values.kind === "account";
  const consent = fields.get("consent");
  const shared = { fields, values, change };
  return (
    <form className="share-form" onSubmit={submit}>
      <FormErrors errors={page.form.errors} />
      {send.isError && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      {kind && (
        <fieldset className="share-kind">
          <legend>{kind.label}</legend>
          <FormErrors errors={kind.errors} />
          {kind.choices.map((choice) => (
            <label key={choice.value} className="choice-card">
              <input
                type="radio"
                name="kind"
                checked={values.kind === choice.value}
                onChange={() => change("kind", choice.value)}
              />{" "}
              <span>
                <strong>{choice.label}</strong>{" "}
                <small>{choice.value === "account" ? t("byAccount", brand()) : t("byLink")}</small>
              </span>
            </label>
          ))}
        </fieldset>
      )}
      <Named {...shared} name="official_name" />
      <Named {...shared} name="label" />
      {account && (
        <>
          {page.linked && (
            <p className="callout small">
              <Icon name="check" /> {t("straight", { name: page.linked, ...brand() })}
            </p>
          )}
          <Named {...shared} name="email" />
        </>
      )}
      {!page.usual_on && page.usual.length > 0 && (
        <p className="small muted">
          {t("oftenChosen", { role: page.role_name, areas: page.usual.join(", ") })}{" "}
          <Link
            to={NEW}
            search={{ role: asked.role, usual: 1, ...(asked.contact ? { contact: Number(asked.contact) } : {}) }}
          >
            {t("tickThese")}
          </Link>
        </p>
      )}
      <Named {...shared} name="domains" />
      <ScopeChoice scope={page.scope} values={values} change={change} />
      <Named {...shared} name="items" />
      {account && <AccountOnly {...shared} />}
      {account && <Named {...shared} name="duration" />}
      {!account && (
        <>
          <Named {...shared} name="link_duration" />
          <Named {...shared} name="link_until" />
        </>
      )}
      {consent && <Field field={consent} value={values.consent} onChange={(value) => change("consent", value)} />}
      <button type="submit" disabled={send.isPending}>
        {t("share")}
      </button>{" "}
      <Link to={SHARING}>{t("cancel")}</Link>
    </form>
  );
}

export function NewSharePage({ asked }: { asked: NewQuery }) {
  const query = useQuery({ ...newShareQuery(asked), enabled: Boolean(asked.role) });
  const page = query.data;
  usePage(t("newShare"));
  if (!asked.role) return <Choose contact={asked.contact} />;
  return (
    <>
      <p className="back-link">
        <Link to={NEW}>{t("otherRelation")}</Link>
      </p>
      <h1>{page ? t("shareWith", { name: page.role_name }) : t("newShare")}</h1>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {page && <ShareForm key={`${asked.role}-${asked.usual}-${asked.contact}`} first={page} asked={asked} />}
    </>
  );
}
