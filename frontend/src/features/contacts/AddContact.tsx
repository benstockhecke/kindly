// A new contact (ADR-0043): while the person types a name, kindly looks for professionals with a kindly account.
// Choosing one links the contact (its details then come from that account); typing on keeps it the person's own.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { Said } from "../../ui/Said";
import { type AddressBook, addContact, CONTACTS_KEY, type DirectoryEntry, searchDirectory } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const OWN = { organisation: "", phone: "", email: "", address: "" };
const about = (entry: DirectoryEntry) =>
  [entry.profession, entry.organisation, entry.address].filter(Boolean).join(" · ");

export function AddContact({ book, open }: { book: AddressBook; open: boolean }) {
  const client = useQueryClient();
  const id = useId();
  const [name, setName] = useState("");
  const [own, setOwn] = useState(OWN);
  const [role, setRole] = useState("other");
  const [note, setNote] = useState("");
  const [chosen, setChosen] = useState<DirectoryEntry | null>(null);
  const [results, setResults] = useState<DirectoryEntry[] | null>(null); // null: nothing asked yet
  const [limited, setLimited] = useState(false);
  const brand = { brand: boot().brand };

  // the directory is asked a quarter of a second after the last letter, and only the latest answer counts
  useEffect(() => {
    const query = name.trim();
    if (chosen || query.length < book.min_query) {
      setResults(null);
      return;
    }
    let latest = true;
    const timer = window.setTimeout(() => {
      searchDirectory(query)
        .then((found) => {
          if (!latest) return;
          setLimited(found.limited);
          setResults(found.results);
        })
        .catch(() => latest && setResults([]));
    }, 250);
    return () => {
      latest = false;
      window.clearTimeout(timer);
    };
  }, [name, chosen, book.min_query]);

  const save = useMutation({
    mutationFn: () => addContact(chosen ? { professional: chosen.token, role, note } : { name, ...own, role, note }),
    onSuccess: (outcome) => {
      if (!outcome.saved) return;
      setName("");
      setOwn(OWN);
      setNote("");
      setChosen(null);
      return client.invalidateQueries({ queryKey: CONTACTS_KEY });
    },
  });
  const status =
    results === null
      ? ""
      : results.length === 0
        ? t("noneFound")
        : results.length === 1
          ? t("oneFound")
          : t("manyFound", { n: results.length });
  const field = (key: keyof typeof OWN, label: string, type: string, max?: number) => (
    <p>
      <label htmlFor={`${id}-${key}`}>{label}</label>
      <input
        type={type}
        id={`${id}-${key}`}
        maxLength={max}
        value={own[key]}
        onChange={(event) => setOwn((before) => ({ ...before, [key]: event.target.value }))}
      />
    </p>
  );
  return (
    <details className="diary-card" open={open || undefined}>
      <summary>
        <span className="h2-like">{t("addContact")}</span>
      </summary>
      <form
        className="contact-add"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <p>
          <label htmlFor={`${id}-name`}>{t("name")}</label>
          <input
            type="text"
            id={`${id}-name`}
            maxLength={120}
            autoComplete="off"
            placeholder={t("namePlaceholder")}
            value={name}
            onChange={(event) => {
              setChosen(null);
              setName(event.target.value);
            }}
          />
          <span className="hint">{t("searchHint", brand)}</span>
        </p>
        {results && results.length > 0 && (
          <ul className="contact-results">
            {results.map((entry) => (
              <li key={entry.token}>
                <button
                  type="button"
                  className="contact-result"
                  onClick={() => {
                    setChosen(entry);
                    setName(entry.name);
                    setResults(null);
                  }}
                >
                  {entry.name}
                  <span className="muted">{about(entry)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {/* found professionals are announced (B09; WCAG 4.1.3) */}
        <p className="visually-hidden" role="status" aria-live="polite">
          {status}
        </p>
        {limited && (
          <p className="muted small contact-limited" role="status">
            {t("limited")}
          </p>
        )}
        {chosen ? (
          <p className="contact-chosen">
            <strong>✓ {chosen.name}</strong> <span className="muted">{about(chosen)}</span>{" "}
            <button type="button" className="link-button" aria-label={t("undo")} onClick={() => setChosen(null)}>
              ×
            </button>
          </p>
        ) : (
          <div className="contact-own">
            <div className="entry-grid">
              {field("organisation", t("practice"), "text", 120)}
              {field("phone", t("phone"), "tel", 40)}
              {field("email", t("email"), "email")}
              {field("address", t("address"), "text", 200)}
            </div>
          </div>
        )}
        <div className="entry-grid">
          <p>
            <label htmlFor={`${id}-role`}>{t("role")}</label>
            <select id={`${id}-role`} value={role} onChange={(event) => setRole(event.target.value)}>
              {book.roles.map((choice) => (
                <option key={choice.key} value={choice.key}>
                  {choice.label}
                </option>
              ))}
            </select>
          </p>
          <p>
            <label htmlFor={`${id}-note`}>{t("note")}</label>
            <input
              type="text"
              id={`${id}-note`}
              maxLength={500}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </p>
        </div>
        <Said outcome={save.data} />
        {save.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <button type="submit" disabled={save.isPending}>
          {t("add")}
        </button>
      </form>
    </details>
  );
}
