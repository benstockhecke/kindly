// The documents (ADR-0044): upload one, and the list by kind. The file is stored encrypted; its name is never
// sent (it may name the person): the title is typed or made from kind and date.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { DOCS_KEY, type DocIn, type DocsData, docsQuery, uploadDoc } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function Upload({ page }: { page: DocsData }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const [fields, setFields] = useState<DocIn>({
    title: "",
    category: page.categories[0]?.key ?? "other",
    issued_on: "",
    contact: "",
    note: "",
  });
  const set = (key: keyof DocIn, value: string) => setFields((before) => ({ ...before, [key]: value }));
  const send = useMutation({
    mutationFn: () => uploadDoc(file as File, fields),
    onSuccess: async (saved) => {
      if (!saved.saved || !saved.uid) return;
      await client.invalidateQueries({ queryKey: DOCS_KEY });
      await navigate({ to: "/documents/$uid/", params: { uid: saved.uid } });
    },
  });
  return (
    <details className="diary-card" open={page.documents.length === 0 || undefined}>
      <summary>
        <span className="h2-like">{t("uploadDoc")}</span> <span className="muted">{t("uploadHint")}</span>
      </summary>
      <form
        className="document-upload"
        onSubmit={(event) => {
          event.preventDefault();
          if (file) send.mutate();
        }}
      >
        <p>
          <label htmlFor={`${id}-file`}>{t("file")}</label>
          <input
            type="file"
            id={`${id}-file`}
            accept="application/pdf,image/jpeg,image/png"
            required
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </p>
        <div className="entry-grid">
          <p>
            <label htmlFor={`${id}-category`}>{t("kind")}</label>
            <select
              id={`${id}-category`}
              value={fields.category}
              onChange={(event) => set("category", event.target.value)}
            >
              {page.categories.map((category) => (
                <option key={category.key} value={category.key}>
                  {category.label}
                </option>
              ))}
            </select>
          </p>
          <p>
            <label htmlFor={`${id}-title`}>{t("titleOptional")}</label>
            <input
              type="text"
              id={`${id}-title`}
              maxLength={200}
              placeholder={t("titleExample")}
              value={fields.title}
              onChange={(event) => set("title", event.target.value)}
            />
          </p>
          <p>
            <label htmlFor={`${id}-date`}>{t("date")}</label>
            <input
              type="date"
              id={`${id}-date`}
              max={page.today}
              value={fields.issued_on}
              onChange={(event) => set("issued_on", event.target.value)}
            />
          </p>
          <p>
            <label htmlFor={`${id}-contact`}>{t("sender")}</label>
            <select
              id={`${id}-contact`}
              value={fields.contact}
              onChange={(event) => set("contact", event.target.value)}
            >
              <option value="">–</option>
              {page.contacts.map((contact) => (
                <option key={contact.id} value={contact.id}>
                  {contact.name}
                </option>
              ))}
            </select>
          </p>
        </div>
        <p>
          <label htmlFor={`${id}-note`}>{t("note")}</label>
          <input
            type="text"
            id={`${id}-note`}
            maxLength={2000}
            value={fields.note}
            onChange={(event) => set("note", event.target.value)}
          />
        </p>
        <p className="hint">{t("photoHint", { brand: boot().brand })}</p>
        <Said outcome={send.data} />
        {send.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <button type="submit" disabled={send.isPending}>
          {t("upload")}
        </button>
      </form>
    </details>
  );
}

export function ListPage({ category }: { category: string }) {
  const query = useQuery(docsQuery(category));
  usePage(t("title"));
  const page = query.data;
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
      {!page && query.isPending && <p className="muted">{t("loading")}</p>}
      {page && (
        <>
          <Upload page={page} />
          <nav className="filter-row" aria-label={t("kinds")}>
            <Link to="/documents/" search={{}} aria-current={page.chosen ? undefined : "page"}>
              {t("all")}
            </Link>
            {page.categories
              .filter((kind) => kind.count > 0)
              .map((kind) => (
                <Link
                  key={kind.key}
                  to="/documents/"
                  search={{ category: kind.key }}
                  aria-current={page.chosen === kind.key ? "page" : undefined}
                >
                  {kind.label} <span className="muted">{kind.count}</span>
                </Link>
              ))}
          </nav>
          {page.documents.length > 0 ? (
            <table className="document-list">
              <thead>
                <tr>
                  <th scope="col">{t("dated")}</th>
                  <th scope="col">{t("document")}</th>
                  <th scope="col">{t("kind")}</th>
                  <th scope="col">{t("sender")}</th>
                </tr>
              </thead>
              <tbody>
                {page.documents.map((doc) => (
                  <tr key={doc.uid}>
                    <td>{doc.dated || <span className="muted small">{t("uploaded", { day: doc.uploaded })}</span>}</td>
                    <td>
                      <Link to="/documents/$uid/" params={{ uid: doc.uid }}>
                        {doc.title}
                      </Link>
                      {doc.values_found && <span className="tag tag--ok"> {t("valuesFound")}</span>}
                    </td>
                    <td>{doc.category}</td>
                    <td>{doc.sender || "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="muted">{t("none")}</p>
          )}
        </>
      )}
    </>
  );
}
