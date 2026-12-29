// The assistant on the start page (ADR-0176): a chat, and the widget the assistant fills itself (``set_board``).
// Its questions (``ask_person``) are answered with a tap on an answer or in a short field; the answer goes as the
// person's next message, and the assistant answers in the chat.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { dayAndClock } from "../../app/format";
import { translator } from "../../app/i18n";
import { keepEnterSends, readEnterSends } from "../../app/storage";
import { Chart } from "../../ui/Chart";
import { Removed, RemoveFromCalendar } from "./AdviceWidget";
import { type BodyOf, CHAT_KEY, type ChatMessage, chatQuery, START_KEY, sendChat, stopChat } from "./api";
import { assistantMessages } from "./assistantMessages";
import { ChatText } from "./ChatText";
import { QuickEntryWidget } from "./QuickEntryWidget";
import { ValueWidget } from "./ValueWidget";

const t = translator(assistantMessages);

type Ask = NonNullable<ChatMessage["ask"]>;

/** A question of the assistant: its answers as buttons, or a field for a text or a number. */
export function AskControls({
  ask,
  answered,
  busy,
  onAnswer,
}: {
  ask: Pick<Ask, "question" | "answer" | "options" | "unit">;
  answered: string;
  busy: boolean;
  onAnswer: (text: string) => void;
}) {
  const id = useId();
  const [value, setValue] = useState("");
  if (answered) return <p className="muted small">✓ {answered}</p>;
  if (ask.answer === "choice") {
    return (
      <p className="ask-choices">
        {ask.options.map((option) => (
          <button
            key={option}
            type="button"
            className="button-small button-secondary"
            disabled={busy}
            onClick={() => onAnswer(option)}
          >
            {option}
          </button>
        ))}
      </p>
    );
  }
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const text = value.trim();
    if (text) onAnswer(ask.unit ? `${text} ${ask.unit}` : text);
  };
  return (
    <form className="ask-form" onSubmit={submit}>
      <label htmlFor={id} className="visually-hidden">
        {ask.question}
      </label>
      <input
        id={id}
        type={ask.answer === "number" ? "number" : "text"}
        inputMode={ask.answer === "number" ? "decimal" : undefined}
        step={ask.answer === "number" ? "any" : undefined}
        maxLength={200}
        required
        value={value}
        onChange={(event) => setValue(event.target.value)}
      />
      {ask.unit && <span> {ask.unit}</span>}{" "}
      <button type="submit" className="button-small" disabled={busy}>
        {t("answer")}
      </button>
    </form>
  );
}

function useSend() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ text, replyTo }: { text: string; replyTo?: string }) => sendChat(text, replyTo),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CHAT_KEY });
      void client.invalidateQueries({ queryKey: START_KEY });
    },
  });
}

function NotReady({ href }: { href: string }) {
  return (
    <>
      <p className="note">{t("notReady")}</p>
      <p className="w-foot">
        <a href={href}>{t("settings")}</a>
      </p>
    </>
  );
}

/** A mouse or touchpad: only there does Enter send; on a touch screen it stays a new line. */
function finePointer(): boolean {
  return typeof window.matchMedia === "function" && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
}

export function AssistantChatWidget({ body }: { body: BodyOf<"assistant_chat"> }) {
  const query = useQuery({ ...chatQuery(), enabled: body.ready });
  const send = useSend();
  const [text, setText] = useState("");
  const [enterSends, setEnterSends] = useState(readEnterSends);
  const log = useRef<HTMLDivElement>(null);
  const id = useId();
  const messages = query.data?.messages ?? [];
  const waiting = messages.some((m) => m.status === "pending" || m.status === "running");
  const last = messages.at(-1)?.id;
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new last message is the reason to scroll
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [last, messages.length]);
  if (!body.ready) return <NotReady href={body.settings} />;
  const busy = waiting || send.isPending;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!text.trim() || busy) return;
    send.mutate({ text: text.trim() }, { onSuccess: (sent) => !sent.error && setText("") });
  };
  return (
    <div className="chat-widget">
      <div className="chat-log" ref={log}>
        {messages.length === 0 && <p className="note">{t("empty")}</p>}
        {messages.map((m) => (
          <div key={m.id} className={`chat-msg chat-msg--${m.role}`}>
            <span className="visually-hidden">{m.role === "user" ? t("you") : t("assistant")}: </span>
            {m.status === "pending" || (m.status === "running" && !m.text) ? (
              <p className="muted">{t("thinking")}</p>
            ) : m.status === "error" ? (
              <p className="field-error">{m.error || t("failed")}</p>
            ) : (
              <ChatText text={m.text} />
            )}
            {m.charts.map((c) => (
              // computed by kindly at the assistant's wish, drawn like the analyses (request, 2026-12-15
              <div key={c.title} className="chat-chart">
                <p className="chat-chart-title">{c.title}</p>
                <Chart chart={c.chart} periods={c.periods} label={c.title} />
              </div>
            ))}
            {m.actions.length > 0 && (
              // what it did in the calendar itself, with full rights (request, 2026-12-17
              <div className="muted small">
                <p>{t("doneCalendar")}</p>
                <ul>
                  {m.actions.map((a) => (
                    <li key={a}>✓ {a}</li>
                  ))}
                </ul>
              </div>
            )}
            {m.stopped && <p className="muted small">{t("stopped")}</p>}
            {m.proposal && <p className="muted small">{t("proposal")}</p>}
            {m.ask && (
              <AskControls
                ask={m.ask}
                answered={m.ask.answered}
                busy={busy}
                onAnswer={(answer) => send.mutate({ text: answer, replyTo: m.id })}
              />
            )}
          </div>
        ))}
      </div>
      {send.data?.error && <p className="field-error">{send.data.error}</p>}
      <form className="chat-input" onSubmit={submit}>
        <label htmlFor={id} className="visually-hidden">
          {t("placeholder")}
        </label>
        <textarea
          id={id}
          rows={2}
          maxLength={4000}
          enterKeyHint="enter"
          placeholder={t("placeholder")}
          value={text}
          onChange={(event) => setText(event.target.value)}
          // Enter makes a new line, on every device; only the button sends (request, 2026-12-15. On a desktop the
          // person can choose to send with Enter, the same choice as in the chat window (request, 2026-12-16
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
            if (!enterSends || !finePointer()) return;
            event.preventDefault();
            event.currentTarget.form?.requestSubmit();
          }}
        />{" "}
        {waiting ? (
          // while an answer is written the person can stop it (request, 2026-12-17
          <button type="button" className="button-small button-secondary" onClick={() => void stopChat()}>
            {t("stop")}
          </button>
        ) : (
          <button type="submit" className="button-small" disabled={busy || !text.trim()}>
            {t("send")}
          </button>
        )}
      </form>
      <label className="assistant-enter">
        <input
          type="checkbox"
          checked={enterSends}
          onChange={(event) => {
            setEnterSends(event.target.checked);
            keepEnterSends(event.target.checked);
          }}
        />{" "}
        {t("enterSends")}
      </label>
    </div>
  );
}

type Block = BodyOf<"assistant_board">["blocks"][number];

/** One block of the assistant's widget (ADR-0176): what it combined, each shown like its own widget would. */
function BoardBlock({ block, board, send }: { block: Block; board: string; send: ReturnType<typeof useSend> }) {
  switch (block.type) {
    case "card":
      return (
        <div
          className={
            block.removed.length > 0 && block.cancel.length === 0 ? "advice-item advice-item--done" : "advice-item"
          }
        >
          <strong className="advice-title">{block.title}</strong>
          {block.text && <span className="advice-why">{block.text}</span>}
          {block.removed.length > 0 && <Removed entries={block.removed} />}
          {block.cancel.length > 0 && <RemoveFromCalendar entries={block.cancel} />}
        </div>
      );
    case "text":
      return <p>{block.text}</p>;
    case "ask":
      return (
        <div className="board-ask">
          <p>
            <strong>{block.question}</strong>
          </p>
          <AskControls
            ask={block}
            answered={block.answered}
            busy={send.isPending}
            onAnswer={(answer) => send.mutate({ text: answer, replyTo: `${board}:${block.index}` })}
          />
        </div>
      );
    case "entry":
      return (
        <div className="board-entry">
          {block.title && <p className="w-sub">{block.title}</p>}
          <QuickEntryWidget body={block.body} once={block.once} board={`${board}:${block.index}`} />
        </div>
      );
    case "value":
      return block.body.kind === "value" ? (
        <div className="board-value">
          <p className="w-sub">{block.body.name}</p>
          <ValueWidget body={block.body} />
        </div>
      ) : null;
    case "link":
      return (
        <p>
          <a href={block.href}>{block.label}</a>
        </p>
      );
    default:
      return null;
  }
}

export function AssistantBoardWidget({ body }: { body: BodyOf<"assistant_board"> }) {
  const send = useSend();
  if (!body.ready) return <NotReady href={body.settings} />;
  if (body.blocks.length === 0) {
    return (
      <>
        <p className="note">{t("boardEmpty")}</p>
        <p className="muted small">{t("boardHow")}</p>
      </>
    );
  }
  return (
    <>
      <div className="board-blocks">
        {body.blocks.map((block, n) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: the blocks are their places, set anew as a whole
          <BoardBlock key={n} block={block} board={body.id} send={send} />
        ))}
      </div>
      {send.data?.error && <p className="field-error">{send.data.error}</p>}
      {body.at && <p className="w-foot muted small">{t("boardAt", { when: dayAndClock(body.at) })}</p>}
    </>
  );
}
