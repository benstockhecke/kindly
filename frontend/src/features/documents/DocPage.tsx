// One document (ADR-0044): what it is, the file (a picture is shown, a PDF only downloaded: the server serves
// both in a sandbox), the values of a laboratory report to take over, and changing or deleting it.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { refusal } from "../../ui/Refused";
import { type Outcome, Said } from "../../ui/Said";
import { changeDoc, DOCS_KEY, type Doc, type DocIn, deleteDoc, docQuery, readAgain, takeValues } from "./api";
import { FoundValues } from "./FoundValues";
import { messages } from "./messages";

const t = translator(messages);
const EXACT = { exact: true, includeSearch: false }; // a way back is not "the current page"

function Change({
  doc,
  busy,
  onSave,
  onDelete,
}: {
  doc: Doc;
  busy: boolean;
  onSave: (body: DocIn) => void;
  onDelete: () => void;
}) {
  const [fields, setFields] = useState<DocIn>({
    title: doc.title,
    category: doc.category,
    issued_on: doc.issued_on ?? "",
    contact: doc.contact === null ? "" : String(doc.contact),
    note: doc.note,
  });
  const set = (key: keyof DocIn, value: string) => setFields((before) => ({ ...before, [key]: value }));
  return (
    <details className="diary-more">
      <summary>{t("change")}</summary>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onSave(fields);
        }}
      >
        <div className="entry-grid">
          <p>
            <label>
              {t("docTitle")}{" "}
              <input
                type="text"
                maxLength={200}
                value={fields.title}
                onChange={(event) => set("title", event.target.value)}
              />
            </label>
          </p>
          <p>
            <label>
              {t("kind")}{" "}
              <select value={fields.category} onChange={(event) => set("category", event.target.value)}>
                {doc.categories.map((category) => (
                  <option key={category.key} value={category.key}>
                    {category.label}
                  </option>
                ))}
              </select>
            </label>
          </p>
          <p>
            <label>
              {t("date")}{" "}
              <input type="date" value={fields.issued_on} onChange={(event) => set("issued_on", event.target.value)} />
            </label>
          </p>
          <p>
            <label>
              {t("from")}{" "}
              <select value={fields.contact} onChange={(event) => set("contact", event.target.value)}>
                <option value="">–</option>
                {doc.contacts.map((contact) => (
                  <option key={contact.id} value={contact.id}>
                    {contact.name}
                  </option>
                ))}
              </select>
            </label>
          </p>
        </div>
        <p>
          <label>
            {t("note")}{" "}
            <input
              type="text"
              maxLength={2000}
              value={fields.note}
              onChange={(event) => set("note", event.target.value)}
            />
          </label>
        </p>
        <div className="contact-actions">
          <button type="submit" disabled={busy}>
            {t("save")}
          </button>
          <button type="button" className="link-button" disabled={busy} onClick={onDelete}>
            {t("delete")}
          </button>
        </div>
      </form>
    </details>
  );
}

export function DocPage({ uid }: { uid: string }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery(docQuery(uid));
  const doc = query.data;
  usePage(doc?.title ?? t("title"));
  const [version, setVersion] = useState(0); // the forms start anew from what is stored, once a save was accepted
  const run = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: DOCS_KEY });
      if (outcome.saved) setVersion((n) => n + 1); // refused: what was typed stays (request, 2026-12-13
    },
  });
  const busy = run.isPending;
  const brand = { brand: boot().brand };
  return (
    <>
      <p className="back-link">
        <Link to="/documents/" search={{}} activeOptions={EXACT}>
          ← {t("title")}
        </Link>
      </p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!doc && query.isPending && <p className="muted">{t("loading")}</p>}
      {doc && (
        <>
          <h1>{doc.title}</h1>
          <p className="muted">{doc.meta}</p>
          <Said outcome={run.data} />
          {run.isError && (
            <p className="note" role="alert">
              {t("notSaved")}
            </p>
          )}
          <div className="document-view">
            <div className="document-preview">
              {doc.image ? <img src={doc.file} alt={doc.title} /> : <p className="document-pdf">PDF</p>}
              <p>
                <a className="button-secondary button-small" href={`${doc.file}?download=1`}>
                  {doc.image ? t("download") : t("open")}
                </a>
              </p>
            </div>
            <div>
              {doc.status === "pending" && (
                <div className="callout" role="status">
                  <p>{t("reading", brand)}</p>
                </div>
              )}
              {(doc.status === "found" || doc.status === "taken") && (
                <FoundValues
                  key={`${version}-${doc.status}`}
                  doc={doc}
                  busy={busy}
                  refused={refusal(run.data)}
                  onTake={(sampled, rows) => run.mutate(() => takeValues(uid, sampled, rows))}
                  onRead={() => run.mutate(() => readAgain(uid))}
                />
              )}
              {(doc.status === "none" || doc.status === "failed") && (
                <div className="callout" role="status">
                  <p>
                    {doc.status === "none" ? t("noValues", brand) : t("unreadable", brand)} {t("enterByHand")}{" "}
                    <a href="/values/lab/">{t("labValues")}</a>
                  </p>
                  <button
                    type="button"
                    className="button-secondary button-small"
                    disabled={busy}
                    onClick={() => run.mutate(() => readAgain(uid))}
                  >
                    {t("readOnceMore")}
                  </button>
                </div>
              )}
              <Change
                key={version}
                doc={doc}
                busy={busy}
                onSave={(body) => run.mutate(() => changeDoc(uid, body))}
                onDelete={() =>
                  run.mutate(async () => {
                    const outcome = await deleteDoc(uid);
                    await navigate({ to: "/documents/", search: {} });
                    return outcome;
                  })
                }
              />
              {doc.note && <p className="muted">{doc.note}</p>}
            </div>
          </div>
        </>
      )}
    </>
  );
}
