// A question before a source is connected, removed or its data deleted: the server's explanation, the form as
// the server describes it, and where to go afterwards. A key or password typed here is sent once and kept nowhere.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { type FormEvent, useEffect, useState } from "react";
import { translator } from "../../app/i18n";
import { sameFrame } from "../../app/links";
import { usePage } from "../../app/page";
import { Html } from "../../ui/Html";
import { Field, type FormValues, startValues } from "../../ui/ServerForm";
import { type Ask, answer, askQuery, type Question, SOURCES_KEY, tellNext } from "./api";
import { messages } from "./messages";
import { Loading } from "./parts";

const t = translator(messages);

/** Goes where the server says: a page of this frame inside the app, anything else (the source's consent page, the
 * upload page) by loading it. */
function useGo() {
  const navigate = useNavigate();
  return (next: string) => {
    const local = next.startsWith("/") && sameFrame(next.split("?")[0] ?? "");
    if (local) void navigate({ to: next });
    else window.location.assign(next);
  };
}

function QuestionForm({ first, asked }: { first: Question; asked: Ask }) {
  const client = useQueryClient();
  const go = useGo();
  const [page, setPage] = useState(first);
  const [values, setValues] = useState<FormValues>(() => startValues(first.form.fields));
  const send = useMutation({
    mutationFn: () => answer(asked, values),
    onSuccess: async (found) => {
      if (found.page) setPage(found.page);
      if (!found.next) return;
      tellNext(found.said);
      await client.invalidateQueries({ queryKey: SOURCES_KEY });
      go(found.next);
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    send.mutate();
  };
  return (
    <>
      <h1>{page.title}</h1>
      <Html html={page.intro} />
      <form onSubmit={submit}>
        {page.form.errors.length > 0 && (
          <ul className="errorlist" role="alert">
            {page.form.errors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        )}
        {send.isError && (
          <p className="note" role="alert">
            {t("notDone")}
          </p>
        )}
        {page.form.fields.map((field) => (
          <Field
            key={field.name}
            field={field}
            value={values[field.name]}
            onChange={(value) => setValues((before) => ({ ...before, [field.name]: value }))}
          />
        ))}
        <button type="submit" disabled={send.isPending}>
          {page.submit}
        </button>{" "}
        <Link to="/sources/$source/" params={{ source: asked.source }}>
          {t("cancel")}
        </Link>
      </form>
    </>
  );
}

export function AskPage({ asked }: { asked: Ask }) {
  const query = useQuery(askQuery(asked));
  const go = useGo();
  const found = query.data;
  usePage(found?.page?.title ?? t("sources"));
  // nothing to ask here (not connected, or a file source): on to where the server says
  const elsewhere = found && !found.page ? found.next : "";
  // biome-ignore lint/correctness/useExhaustiveDependencies: once, when the server said where to go instead
  useEffect(() => {
    if (elsewhere) go(elsewhere);
  }, [elsewhere]);
  return (
    <>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {found?.page && (
        <QuestionForm key={`${asked.source}-${asked.what}-${asked.item}`} first={found.page} asked={asked} />
      )}
    </>
  );
}
