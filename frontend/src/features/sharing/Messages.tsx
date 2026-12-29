// The person's messages with the professionals they share with (ADR-0149): the conversations, and one of them.
// A conversation is possible while the sharing lasts; the person can close it. Not a way for emergencies: the
// line that says so, with the numbers, is the server's own and stands above every conversation.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { type FormEvent, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { SHARING_KEY, sendMessage, switchMessages, type Talk, talkQuery, talksQuery } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const MESSAGES = "/sharing/messages/";

/** Not for emergencies, and where help is day and night: the server's words and numbers. */
function NotUrgent({ html }: { html: string }) {
  // biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own template (sharing/_not_urgent.html), no person's text
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}

export function TalksPage() {
  const query = useQuery(talksQuery());
  usePage(t("messagesTitle"));
  const page = query.data;
  const closed = (state: string) => (state === "ended" ? t("endedReadOnly") : state === "off" ? t("messagesOff") : "");
  return (
    <>
      <h1>{t("messagesTitle")}</h1>
      <p className="lead-muted">{t("messagesLead")}</p>
      {query.isPending && <p className="muted">{t("loading")}</p>}
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {page && (
        <>
          <NotUrgent html={page.help} />
          {page.talks.length === 0 ? (
            <p>
              {t("noTalk")} <a href="/sharing/">{t("noTalkLink")}</a>.
            </p>
          ) : (
            <ul className="plain-list talk-list">
              {page.talks.map((talk) => (
                <li key={talk.id}>
                  <Link
                    className={talk.unread ? "talk-row is-unread" : "talk-row"}
                    to="/sharing/messages/$pk/"
                    params={{ pk: String(talk.id) }}
                  >
                    <span className="avatar avatar--person" aria-hidden="true">
                      {talk.initials}
                    </span>
                    <span className="talk-main">
                      <span className="person-name">
                        {talk.name}
                        {talk.unread > 0 && (
                          <>
                            {" "}
                            <span className="due-dot" title={t("unread")}>
                              {talk.unread}
                            </span>
                            <span className="visually-hidden"> {t("unread")}</span>
                          </>
                        )}
                      </span>
                      <span className="person-meta">{talk.last || t("noMessages")}</span>
                      {talk.state !== "open" && <span className="person-meta">{closed(talk.state)}</span>}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}

function Conversation({ talk, pk }: { talk: Talk; pk: number }) {
  const client = useQueryClient();
  const [text, setText] = useState("");
  const again = () => client.invalidateQueries({ queryKey: [...SHARING_KEY, "messages"] });
  const send = useMutation({
    mutationFn: () => sendMessage(pk, text),
    onSuccess: async (outcome) => {
      if (outcome.saved) setText("");
      await again();
    },
  });
  const turn = useMutation({ mutationFn: (off: boolean) => switchMessages(pk, off), onSuccess: again });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    send.mutate();
  };
  return (
    <>
      <ol className="thread" aria-label={t("conversation")}>
        {talk.items.length === 0 && <li className="muted">{t("noMessages")}</li>}
        {talk.items.map((item) => (
          <li key={item.id} className={item.mine ? "bubble bubble--mine" : "bubble"}>
            <p className="bubble-meta">
              {item.mine ? t("you") : talk.name} · {item.at}
              {item.read && ` · ${t("read")}`}
            </p>
            <p style={{ whiteSpace: "pre-line" }}>{item.text}</p>
          </li>
        ))}
      </ol>
      <Said outcome={send.data?.saved ? undefined : send.data} />
      <Said outcome={turn.data} />
      {(send.isError || turn.isError) && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      {talk.state === "open" && (
        <form className="message-form" onSubmit={submit}>
          <p>
            <label htmlFor="id_text">{t("message")}</label>
            <textarea
              id="id_text"
              rows={4}
              required
              maxLength={talk.most}
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
          </p>
          <button type="submit" disabled={send.isPending}>
            {t("send")}
          </button>
        </form>
      )}
      {talk.state === "ended" && <p className="muted">{t("talkEnded")}</p>}
      {talk.state === "off" && <p className="muted">{t("youSwitchedOff")}</p>}
      {talk.state !== "ended" && (
        <p className="secondary-link">
          <button
            type="button"
            className="link-button"
            disabled={turn.isPending}
            onClick={() => turn.mutate(talk.state === "open")}
          >
            {talk.state === "off" ? t("allowAgain") : t("switchOff")}
          </button>
        </p>
      )}
    </>
  );
}

export function TalkPage({ pk }: { pk: number }) {
  const query = useQuery(talkQuery(pk));
  const talk = query.data;
  usePage(talk ? `${t("messagesTitle")} · ${talk.name}` : t("messagesTitle"));
  return (
    <>
      <p className="small">
        <Link to={MESSAGES}>{t("messagesBack")}</Link>
      </p>
      <h1>{talk?.name ?? t("messagesTitle")}</h1>
      {query.isPending && <p className="muted">{t("loading")}</p>}
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}
        </p>
      )}
      {talk && (
        <>
          {talk.who_note && <p className="lead-muted">{talk.who_note}</p>}
          <NotUrgent html={talk.help} />
          <Conversation talk={talk} pk={pk} />
        </>
      )}
    </>
  );
}
