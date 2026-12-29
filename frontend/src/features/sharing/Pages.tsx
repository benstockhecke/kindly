// The smaller pages of sharing: the link and its access code, shown exactly once; changing a share (with the
// agreed focus, which can be taken back); and deciding on a professional's request for a focus.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { type FormValues, startValues } from "../../ui/ServerForm";
import {
  type Asked,
  changeShare,
  decide,
  type EditShare,
  editQuery,
  newLink,
  requestQuery,
  resetFocus,
  SHARING_KEY,
  tellNext,
} from "./api";
import { messages } from "./messages";
import { AccountOnly, FormErrors, Named, ScopeChoice, scopeValues } from "./ShareFields";

const t = translator(messages);
const SHARING = "/sharing/";
const SHOWN = 2500; // ms a button says "Copied"

function Back() {
  return (
    <p className="back-link">
      <Link to={SHARING}>{t("back")}</Link>
    </p>
  );
}

function Copy({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard?.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), SHOWN);
  };
  return (
    <button type="button" className="button-secondary button-small" onClick={() => void copy()}>
      <span aria-live="polite">{copied ? t("copied") : label}</span>
    </button>
  );
}

export function LinkPage() {
  const navigate = useNavigate();
  // asked for once: the server hands the link out a single time, and a second call finds nothing
  const asked = useRef<ReturnType<typeof newLink> | null>(null);
  const [link, setLink] = useState<Awaited<ReturnType<typeof newLink>> | null>(null);
  usePage(t("yourLink"));
  useEffect(() => {
    asked.current ??= newLink();
    let current = true;
    asked.current.then(
      (found) => current && setLink(found),
      () => current && void navigate({ to: SHARING }),
    );
    return () => {
      current = false;
    };
  }, [navigate]);
  if (!link) return <p className="muted">{t("loading")}</p>;
  return (
    <>
      <h1>{t("linkReady")}</h1>
      <p>{t("linkPass")}</p>
      <div className="link-box">
        <label htmlFor="id_link">{t("link")}</label>
        <input id="id_link" type="text" readOnly value={link.url} />
        <p>
          <Copy text={link.url} label={t("copyLink")} />
        </p>
        <p className="link-code-label">{t("accessCode")}</p>
        <p className="link-code">{link.code}</p>
        <p>
          <Copy text={link.code} label={t("copyCode")} />
        </p>
      </div>
      {link.until && <p className="muted">{t("worksUntil", { date: link.until })}</p>}
      <p>
        <Link className="button" to={SHARING}>
          {t("done")}
        </Link>
      </p>
    </>
  );
}

function EditForm({ first, pk }: { first: EditShare; pk: number }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const [page, setPage] = useState(first);
  const [values, setValues] = useState<FormValues>(() => ({
    ...startValues(first.form.fields),
    ...scopeValues(first.scope),
  }));
  const change = (name: string, value: FormValues[string]) => setValues((before) => ({ ...before, [name]: value }));
  const fields = new Map(page.form.fields.map((field) => [field.name, field]));
  const send = useMutation({
    mutationFn: () => changeShare(pk, values),
    onSuccess: async (answer) => {
      setPage(answer.page);
      if (!answer.saved) return;
      tellNext(answer.said);
      await client.invalidateQueries({ queryKey: SHARING_KEY });
      await navigate({ to: SHARING });
    },
  });
  const takeBack = useMutation({
    mutationFn: () => resetFocus(pk),
    onSuccess: () => setPage((before) => ({ ...before, focus: [] })),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    send.mutate();
  };
  const shared = { fields, values, change };
  return (
    <>
      <form className="share-form" onSubmit={submit}>
        <Named {...shared} name="label" />
        <Named {...shared} name="role" />
        <FormErrors errors={page.form.errors} />
        {send.isError && (
          <p className="note" role="alert">
            {t("notDone")}
          </p>
        )}
        <Named {...shared} name="domains" />
        <ScopeChoice scope={page.scope} values={values} change={change} />
        <Named {...shared} name="items" />
        {page.account && <AccountOnly {...shared} />}
        <button type="submit" disabled={send.isPending}>
          {t("save")}
        </button>{" "}
        <Link to={SHARING}>{t("cancel")}</Link>
      </form>
      <Said outcome={takeBack.data} />
      {page.focus.length > 0 && (
        <section className="source">
          <h2>{t("agreedFocus")}</h2>
          <p className="muted small">{t("agreedFocusNote")}</p>
          <ol>
            {page.focus.map((row) => (
              <li key={row.name}>
                <strong>{row.name}</strong>
                {row.reason && ` – ${row.reason}`}
              </li>
            ))}
          </ol>
          <button
            type="button"
            className="button-secondary button-small"
            disabled={takeBack.isPending}
            onClick={() => takeBack.mutate()}
          >
            {t("takeBack")}
          </button>
        </section>
      )}
    </>
  );
}

export function EditPage({ pk }: { pk: number }) {
  const query = useQuery(editQuery(pk));
  const page = query.data;
  usePage(t("changeShare"));
  return (
    <>
      <Back />
      <h1>{page ? t("changeFor", { name: page.label }) : t("changeShare")}</h1>
      {query.isPending && <p className="muted">{t("loading")}</p>}
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}
        </p>
      )}
      {page && <EditForm key={pk} first={page} pk={pk} />}
    </>
  );
}

function Decision({ asked, pk }: { asked: Asked; pk: number }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  // a value that opens a new area is not ticked in advance, and then only itself (FA-02, Art. 25 (2) GDPR)
  const [keep, setKeep] = useState(() => asked.rows.filter((row) => !row.opens).map((row) => row.code));
  const [only, setOnly] = useState(() => asked.rows.filter((row) => row.opens).map((row) => row.code));
  const toggle = (list: string[], code: string, on: boolean) =>
    on ? [...list, code] : list.filter((other) => other !== code);
  const send = useMutation({
    mutationFn: (approve: boolean) => decide(pk, { approve, keep, only: only.filter((code) => keep.includes(code)) }),
    onSuccess: async (outcome) => {
      if (!outcome.saved) return;
      tellNext(outcome.said);
      await client.invalidateQueries({ queryKey: SHARING_KEY });
      await navigate({ to: SHARING });
    },
  });
  return (
    <>
      {asked.opens.length > 0 && (
        <div className="callout">
          <p>
            <strong>{t("sharesMore")}</strong> {t("opensAreas", { areas: asked.opens.join(", ") })} {t("onlyValueNote")}
          </p>
        </div>
      )}
      <Said outcome={send.data} />
      {send.isError && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      <section className="table-scroll" aria-label={t("scrollTable")}>
        <table>
          <thead>
            <tr>
              <th scope="col">{t("shareQ")}</th>
              <th scope="col">{t("value")}</th>
              <th scope="col">{t("reason")}</th>
              <th scope="col">{t("area")}</th>
            </tr>
          </thead>
          <tbody>
            {asked.rows.map((row) => (
              <tr key={row.code}>
                <td>
                  <input
                    id={`keep_${row.code}`}
                    type="checkbox"
                    checked={keep.includes(row.code)}
                    onChange={(event) => setKeep(toggle(keep, row.code, event.target.checked))}
                  />
                </td>
                <td>
                  <label htmlFor={`keep_${row.code}`}>{row.name}</label>
                </td>
                <td>{row.reason || "–"}</td>
                <td>
                  {row.area}
                  {row.opens && (
                    <>
                      {" "}
                      · <strong>{t("wouldOpen")}</strong>{" "}
                      <label className="check small">
                        <input
                          type="checkbox"
                          checked={only.includes(row.code)}
                          onChange={(event) => setOnly(toggle(only, row.code, event.target.checked))}
                        />{" "}
                        {t("onlyThis")}
                      </label>
                    </>
                  )}
                  {!row.opens && row.adds && ` · ${t("addedToChosen")}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <div className="actions">
        <button type="button" disabled={send.isPending} onClick={() => send.mutate(true)}>
          {t("approve")}
        </button>
        <button type="button" className="button-secondary" disabled={send.isPending} onClick={() => send.mutate(false)}>
          {t("decline")}
        </button>
      </div>
    </>
  );
}

export function RequestPage({ pk }: { pk: number }) {
  const navigate = useNavigate();
  const query = useQuery(requestQuery(pk));
  const asked = query.data;
  usePage(t("requestTitle"));
  // nothing is asked (any more): back to the shares
  useEffect(() => {
    if (query.isError) void navigate({ to: SHARING });
  }, [query.isError, navigate]);
  return (
    <>
      <Back />
      <h1>{asked ? t("asks", { name: asked.name }) : t("requestTitle")}</h1>
      {query.isPending && <p className="muted">{t("loading")}</p>}
      {asked && (
        <>
          <p className="lead-muted">{t("asksLead", { name: asked.name })}</p>
          {asked.who_note && (
            <p className="muted small">
              {asked.who_note} ({t("ownStatement")})
            </p>
          )}
          <Decision key={pk} asked={asked} pk={pk} />
        </>
      )}
    </>
  );
}
